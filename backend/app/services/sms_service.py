import logging
import re
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import httpx
from sqlalchemy.orm import Session

from app.config import settings
from app.models.report import Report
from app.models.rescue_team import RescueTeam
from app.models.sms_dispatch import SmsDispatch
from app.services.websocket_manager import rescue_ws_manager
from app.services.rescue_dispatch import claim_rescue, ranked_rescue_teams

logger = logging.getLogger("sms_service")


def extract_digits(phone: Optional[str]) -> str:
    if not phone:
        return ""
    return re.sub(r"\D", "", str(phone))


def normalize_phone_e164(phone: Optional[str]) -> str:
    """Normalizes a team's registered mobile number into E.164 format where possible."""
    if not phone:
        return ""
    raw = str(phone).strip()
    digits = extract_digits(raw)
    if len(digits) < 7:
        return ""
    if raw.startswith("+"):
        return f"+{digits}"
    if len(digits) == 10:
        cc = settings.SMS_DEFAULT_COUNTRY_CODE or "+91"
        if not cc.startswith("+"):
            cc = f"+{cc}"
        return f"{cc}{digits}"
    return f"+{digits}"


def phones_match(phone_a: Optional[str], phone_b: Optional[str]) -> bool:
    """Compares two phone numbers reliably across formatting and country code differences."""
    da = extract_digits(phone_a)
    db_digits = extract_digits(phone_b)
    if len(da) < 7 or len(db_digits) < 7:
        return False
    if da == db_digits:
        return True
    # Match last 10 digits for local/country-code normalization
    if len(da) >= 10 and len(db_digits) >= 10:
        return da[-10:] == db_digits[-10:]
    return False


def build_google_maps_link(latitude: float, longitude: float) -> str:
    return f"https://www.google.com/maps?q={latitude:.6f},{longitude:.6f}"


def build_rescue_sms_body(report: Report, distance_km: Optional[float] = None) -> str:
    """Formats the emergency SMS with all required rescue details and ACCEPT/REJECT options."""
    rescue_code = f"REQ-{report.id}"
    maps_link = build_google_maps_link(report.latitude, report.longitude)
    loc_text = report.address or f"{report.latitude:.5f}, {report.longitude:.5f}"
    dist_line = f"Distance: {distance_km} km\n" if distance_km is not None else ""
    injury_desc = (report.description or "").strip()
    if len(injury_desc) > 220:
        injury_desc = injury_desc[:217] + "..."

    return (
        f"🚨 ANIMAL RESCUE ALERT [{rescue_code}]\n"
        f"Request ID: #{report.id} ({rescue_code})\n"
        f"Animal Type: {report.animal_type}\n"
        f"Priority: {(report.severity or 'medium').upper()}\n"
        f"Injury: {injury_desc}\n"
        f"Location: {loc_text} ({report.latitude:.5f}, {report.longitude:.5f})\n"
        f"{dist_line}"
        f"Map: {maps_link}\n"
        f"Reply ACCEPT {report.id} to claim or REJECT {report.id} to pass."
    )


async def send_sms_via_provider(to_phone: str, body: str) -> Tuple[str, Optional[str]]:
    """
    Sends an SMS through Twilio REST API if configured.
    Falls back cleanly to 'logged_not_configured' when gateway credentials are absent.
    """
    normalized_to = normalize_phone_e164(to_phone)
    if not normalized_to:
        return "failed", None

    if not settings.is_sms_configured:
        sim_sid = f"local-sms-{uuid.uuid4().hex[:12]}"
        logger.info(
            f"[SMS LOGGED - Gateway Not Configured] To: {normalized_to} | SID: {sim_sid}\n{body}"
        )
        return "logged_not_configured", sim_sid

    url = f"https://api.twilio.com/2010-04-01/Accounts/{settings.TWILIO_ACCOUNT_SID}/Messages.json"
    payload = {
        "To": normalized_to,
        "From": settings.TWILIO_FROM_NUMBER,
        "Body": body,
    }
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            resp = await client.post(
                url,
                data=payload,
                auth=(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN),
            )
        if 200 <= resp.status_code < 300:
            data = resp.json()
            sid = data.get("sid")
            logger.info(f"✅ SMS sent to {normalized_to} (Twilio SID: {sid})")
            return "sent", sid
        logger.error(f"❌ Twilio SMS error ({resp.status_code}) for {normalized_to}: {resp.text}")
        return "failed", None
    except Exception as e:
        logger.error(f"❌ Exception sending SMS to {normalized_to}: {e}")
        return "failed", None


async def dispatch_sms_to_team(
    db: Session,
    report: Report,
    team: RescueTeam,
    distance_km: Optional[float],
    rank_order: int,
) -> Optional[SmsDispatch]:
    """Creates and dispatches a single SmsDispatch record to a registered rescue team phone."""
    existing = (
        db.query(SmsDispatch)
        .filter(SmsDispatch.report_id == report.id, SmsDispatch.team_id == team.id)
        .first()
    )
    if existing:
        return existing

    phone = normalize_phone_e164(team.contact_phone)
    if not phone:
        return None

    body = build_rescue_sms_body(report, distance_km=distance_km)
    delivery_status, provider_sid = await send_sms_via_provider(phone, body)

    dispatch = SmsDispatch(
        report_id=report.id,
        rescue_request_code=f"REQ-{report.id}",
        team_id=team.id,
        phone_number=phone,
        distance_km=distance_km,
        rank_order=rank_order,
        message_body=body,
        delivery_status=delivery_status,
        provider_sid=provider_sid,
        response_status="pending",
    )
    db.add(dispatch)
    db.commit()
    db.refresh(dispatch)
    return dispatch


async def dispatch_nearest_two_sms(db: Session, report: Report) -> List[SmsDispatch]:
    """
    Identifies the 2 nearest active rescue teams based on incident GPS location
    and dispatches SMS notifications to their registered mobile numbers.
    """
    nearest_two = [(team, distance) for team, distance in ranked_rescue_teams(db, report) if normalize_phone_e164(team.contact_phone)][:2]
    dispatches: List[SmsDispatch] = []

    for idx, (team, dist) in enumerate(nearest_two, start=1):
        d = await dispatch_sms_to_team(db, report, team, dist, rank_order=idx)
        if d:
            dispatches.append(d)

    if dispatches:
        try:
            await rescue_ws_manager.broadcast_to_feed({
                "type": "sms_update",
                "report_id": report.id,
                "dispatched_count": len(dispatches),
            })
        except Exception:
            pass

    return dispatches


def parse_sms_reply(body: Optional[str]) -> Tuple[Optional[str], Optional[int]]:
    """
    Parses an inbound SMS reply body such as:
      'ACCEPT 93', 'ACCEPT #93', 'ACCEPT REQ-93', 'ACCEPT',
      'REJECT 93', 'REJECT REQ-93', 'REJECT'
    Returns (action: 'ACCEPT'|'REJECT'|None, report_id: int|None).
    """
    if not body:
        return None, None
    cleaned = body.strip().upper()
    action_match = re.search(r"\b(ACCEPT|REJECT)\b", cleaned)
    if not action_match:
        return None, None
    action = action_match.group(1)

    id_match = re.search(r"(?:REQ-|#|\b)(\d+)\b", cleaned[action_match.end():])
    if not id_match:
        id_match = re.search(r"(?:REQ-|#|\b)(\d+)\b", cleaned)
    report_id = int(id_match.group(1)) if id_match else None
    return action, report_id


def _find_matching_dispatch(
    db: Session,
    report_id: Optional[int],
    team_id: Optional[int],
    from_phone: Optional[str],
) -> Tuple[Optional[SmsDispatch], Optional[RescueTeam]]:
    """Resolves the SmsDispatch and RescueTeam matching an inbound SMS reply or API action."""
    if team_id is not None and report_id is not None:
        team = db.query(RescueTeam).filter(RescueTeam.id == team_id).first()
        dispatch = (
            db.query(SmsDispatch)
            .filter(SmsDispatch.report_id == report_id, SmsDispatch.team_id == team_id)
            .first()
        )
        return dispatch, team

    if from_phone:
        query = db.query(SmsDispatch)
        if report_id is not None:
            query = query.filter(SmsDispatch.report_id == report_id)
        candidates = query.order_by(SmsDispatch.created_at.desc()).all()

        # Prefer pending dispatches matching the sender phone number
        for d in candidates:
            if d.response_status == "pending" and phones_match(d.phone_number, from_phone):
                team = db.query(RescueTeam).filter(RescueTeam.id == d.team_id).first()
                return d, team
        for d in candidates:
            if phones_match(d.phone_number, from_phone):
                team = db.query(RescueTeam).filter(RescueTeam.id == d.team_id).first()
                return d, team

        # Fallback: match against RescueTeam.contact_phone when report_id was supplied
        if report_id is not None:
            teams = db.query(RescueTeam).all()
            for t in teams:
                if phones_match(t.contact_phone, from_phone):
                    return None, t

    return None, None


async def process_sms_response(
    db: Session,
    action: str,
    report_id: Optional[int] = None,
    team_id: Optional[int] = None,
    from_phone: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Processes a rescue team's ACCEPT or REJECT SMS response atomically,
    synchronizing DB state, next-nearest escalation, and real-time WebSockets.
    """
    norm_action = (action or "").strip().upper()
    if norm_action not in ("ACCEPT", "REJECT"):
        return {
            "ok": False,
            "status": "invalid_command",
            "reply_message": "Invalid command. Reply ACCEPT <id> or REJECT <id>.",
        }

    dispatch, team = _find_matching_dispatch(db, report_id=report_id, team_id=team_id, from_phone=from_phone)
    resolved_report_id = report_id or (dispatch.report_id if dispatch else None)

    if not team:
        return {
            "ok": False,
            "status": "unauthorized_phone",
            "reply_message": "This mobile number is not registered for any notified rescue unit.",
        }

    if not resolved_report_id:
        return {
            "ok": False,
            "status": "report_not_found",
            "reply_message": "No pending rescue request found for this number. Include the Request ID (e.g. ACCEPT 93).",
        }

    report = db.query(Report).filter(Report.id == resolved_report_id).first()
    if not report:
        return {
            "ok": False,
            "status": "report_not_found",
            "reply_message": f"Rescue Request #{resolved_report_id} not found.",
        }

    # Ensure dispatch exists only if this team was notified OR is a valid registered rescue team responding explicitly
    now = datetime.utcnow()

    if norm_action == "ACCEPT":
        outcome = claim_rescue(db, report, team.id, now)
        if outcome != "accepted":
            db.rollback()
            if outcome == "team_unavailable":
                return {
                    "ok": False,
                    "status": outcome,
                    "report_id": resolved_report_id,
                    "reply_message": "An active rescue unit within the dispatch radius can accept this request.",
                }
            latest = db.query(Report).filter(Report.id == resolved_report_id).first()
            if dispatch and dispatch.response_status == "pending":
                dispatch.response_status = "expired"
                dispatch.responded_at = now
                db.commit()

            if latest and latest.assigned_team_id == team.id:
                return {
                    "ok": True,
                    "status": "already_accepted_by_you",
                    "report_id": resolved_report_id,
                    "assigned_team_id": team.id,
                    "reply_message": f"Rescue Request #{resolved_report_id} is already assigned to {team.name}.",
                }
            return {
                "ok": False,
                "status": "already_assigned",
                "report_id": resolved_report_id,
                "assigned_team_id": latest.assigned_team_id if latest else None,
                "reply_message": f"Rescue Request #{resolved_report_id} has already been accepted by another team.",
            }

        # Mark accepting team's dispatch as accepted, and expire other pending dispatches for this report
        if dispatch:
            dispatch.response_status = "accepted"
            dispatch.responded_at = now

        (
            db.query(SmsDispatch)
            .filter(
                SmsDispatch.report_id == resolved_report_id,
                SmsDispatch.team_id != team.id,
                SmsDispatch.response_status == "pending",
            )
            .update(
                {
                    SmsDispatch.response_status: "expired",
                    SmsDispatch.responded_at: now,
                },
                synchronize_session=False,
            )
        )
        db.commit()

        # Record timeline event & citizen notification
        try:
            from app.services.timeline_service import record_timeline_event
            record_timeline_event(
                db=db,
                report_id=resolved_report_id,
                status="accepted",
                title="Rescue Unit Assigned (SMS)",
                description=f"Mission accepted via SMS by {team.name}. Unit preparing dispatch from base.",
                actor_name=team.name,
            )
        except Exception:
            pass

        try:
            from app.routes.notifications import create_in_app_notification
            create_in_app_notification(
                db=db,
                title=f"🚑 Rescue Team Dispatched: #{resolved_report_id}",
                message=f"Rescue unit '{team.name}' accepted via SMS and is heading to the location.",
                notif_type="rescue_accepted",
                user_id=report.reporter_id,
                report_id=resolved_report_id,
            )
        except Exception:
            pass

        # Broadcast real-time WebSocket updates to both User Dashboard & NGO Dashboard
        ts_iso = now.isoformat()
        try:
            await rescue_ws_manager.broadcast_status_update(
                report_id=resolved_report_id,
                status="accepted",
                rescue_team_id=team.id,
                rescue_team_name=team.name,
                rescue_team_phone=team.contact_phone,
                timestamp=ts_iso,
            )
            await rescue_ws_manager.broadcast_request_accepted(
                report_id=resolved_report_id,
                rescue_team_id=team.id,
                rescue_team_name=team.name,
                timestamp=ts_iso,
            )
            await rescue_ws_manager.broadcast_to_feed({
                "type": "sms_update",
                "report_id": resolved_report_id,
                "action": "ACCEPT",
                "team_id": team.id,
            })
        except Exception:
            pass

        return {
            "ok": True,
            "status": "accepted",
            "report_id": resolved_report_id,
            "assigned_team_id": team.id,
            "assigned_team_name": team.name,
            "reply_message": f"✅ Rescue Request #{resolved_report_id} assigned to {team.name}. Open RescueAlert dashboard to start live GPS tracking.",
        }

    # Handle REJECT action
    if report.assigned_team_id is not None or report.status not in ("pending", "pending_dispatch"):
        if dispatch and dispatch.response_status == "pending":
            dispatch.response_status = "expired"
            dispatch.responded_at = now
            db.commit()
        return {
            "ok": False,
            "status": "already_assigned",
            "report_id": resolved_report_id,
            "reply_message": f"Rescue Request #{resolved_report_id} has already been claimed or resolved.",
        }

    if dispatch:
        dispatch.response_status = "rejected"
        dispatch.responded_at = now
        db.commit()

    # Escalate to the next nearest available rescue team not yet notified
    existing_dispatches = db.query(SmsDispatch).filter(SmsDispatch.report_id == resolved_report_id).all()
    already_notified_ids = [d.team_id for d in existing_dispatches] + [team.id]
    next_rank = (max((d.rank_order for d in existing_dispatches), default=0)) + 1

    candidates = [
        (candidate, distance) for candidate, distance in ranked_rescue_teams(db, report)
        if candidate.id not in already_notified_ids and normalize_phone_e164(candidate.contact_phone)
    ]

    escalated_dispatch: Optional[SmsDispatch] = None
    escalated_team: Optional[RescueTeam] = None
    if candidates:
        next_team, next_dist = candidates[0]
        escalated_dispatch = await dispatch_sms_to_team(
            db, report, next_team, next_dist, rank_order=next_rank
        )
        escalated_team = next_team

    try:
        from app.services.timeline_service import record_timeline_event
        escalation_note = (
            f"Escalated via SMS to next nearest team: {escalated_team.name}."
            if escalated_team
            else "No additional active teams available for SMS escalation."
        )
        record_timeline_event(
            db=db,
            report_id=resolved_report_id,
            status="pending",
            title=f"SMS Declined by {team.name}",
            description=escalation_note,
            actor_name=team.name,
        )
    except Exception:
        pass

    try:
        await rescue_ws_manager.broadcast_to_feed({
            "type": "sms_update",
            "report_id": resolved_report_id,
            "action": "REJECT",
            "team_id": team.id,
            "escalated_team_id": escalated_team.id if escalated_team else None,
        })
    except Exception:
        pass

    return {
        "ok": True,
        "status": "rejected",
        "report_id": resolved_report_id,
        "rejected_by_team_id": team.id,
        "escalated_to_team_id": escalated_team.id if escalated_team else None,
        "escalated_to_team_name": escalated_team.name if escalated_team else None,
        "escalated_dispatch_id": escalated_dispatch.id if escalated_dispatch else None,
        "reply_message": (
            f"Rejected Rescue Request #{resolved_report_id}. Forwarded alert to next nearest unit: {escalated_team.name}."
            if escalated_team
            else f"Rejected Rescue Request #{resolved_report_id}. No more available teams to notify."
        ),
    }
