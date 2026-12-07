from typing import List, Optional
from xml.sax.saxutils import escape

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.models.rescue_team import RescueTeam
from app.models.sms_dispatch import SmsDispatch
from app.models.user import User
from app.schemas.sms import SmsActionRequest, SmsDispatchResponse
from app.services.auth_service import get_current_active_rescue_user
from app.services.sms_service import parse_sms_reply, process_sms_response

router = APIRouter(prefix="/sms", tags=["SMS Notifications"])


@router.get("/status")
def get_sms_gateway_status(
    current_user: User = Depends(get_current_active_rescue_user),
):
    """Reports whether the external SMS gateway (Twilio) is configured without exposing secrets."""
    return {
        "sms_configured": settings.is_sms_configured,
        "provider": settings.SMS_PROVIDER,
        "from_number_set": bool(settings.TWILIO_FROM_NUMBER),
        "default_country_code": settings.SMS_DEFAULT_COUNTRY_CODE,
    }


def _serialize_dispatch(d: SmsDispatch) -> SmsDispatchResponse:
    return SmsDispatchResponse(
        id=d.id,
        report_id=d.report_id,
        rescue_request_code=d.rescue_request_code,
        team_id=d.team_id,
        team_name=d.team.name if d.team else None,
        phone_number=d.phone_number,
        distance_km=d.distance_km,
        rank_order=d.rank_order,
        message_body=d.message_body,
        delivery_status=d.delivery_status,
        provider_sid=d.provider_sid,
        response_status=d.response_status,
        responded_at=d.responded_at,
        created_at=d.created_at,
    )


@router.get("/dispatches", response_model=List[SmsDispatchResponse])
def list_sms_dispatches(
    report_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user),
):
    """
    Lists SMS emergency dispatches for rescue teams and admins.
    Admins see all; rescue users see dispatches for their team(s) or filtered by report_id.
    """
    query = db.query(SmsDispatch)
    if report_id is not None:
        query = query.filter(SmsDispatch.report_id == report_id)
    if current_user.role != "admin":
        my_team_ids = [
            t.id for t in db.query(RescueTeam).filter(RescueTeam.leader_id == current_user.id).all()
        ]
        if my_team_ids:
            query = query.filter(SmsDispatch.team_id.in_(my_team_ids))
        else:
            return []

    rows = query.order_by(SmsDispatch.created_at.desc()).limit(100).all()
    return [_serialize_dispatch(r) for r in rows]


@router.get("/dispatches/{report_id}", response_model=List[SmsDispatchResponse])
def list_sms_dispatches_for_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user),
):
    """Returns all SMS dispatches sent for a specific rescue report."""
    rows = (
        db.query(SmsDispatch)
        .filter(SmsDispatch.report_id == report_id)
        .order_by(SmsDispatch.rank_order.asc(), SmsDispatch.created_at.asc())
        .all()
    )
    return [_serialize_dispatch(r) for r in rows]


@router.post("/respond")
async def respond_to_sms_alert(
    payload: SmsActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user),
):
    """
    Allows an authenticated rescue team (or admin) to reply ACCEPT or REJECT to an SMS alert
    from the dashboard/API while enforcing team ownership and atomic acceptance.
    """
    resolved_team_id = payload.team_id
    if resolved_team_id is not None and current_user.role != "admin":
        team = db.query(RescueTeam).filter(RescueTeam.id == resolved_team_id).first()
        if not team or team.leader_id != current_user.id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You can only respond on behalf of your own rescue unit.",
            )
    elif resolved_team_id is None:
        # Resolve the leader's dispatched team for this report, or their primary team
        leader_teams = db.query(RescueTeam).filter(RescueTeam.leader_id == current_user.id).all()
        leader_team_ids = [t.id for t in leader_teams]
        if leader_team_ids:
            matching_dispatch = (
                db.query(SmsDispatch)
                .filter(
                    SmsDispatch.report_id == payload.report_id,
                    SmsDispatch.team_id.in_(leader_team_ids),
                )
                .first()
            )
            resolved_team_id = matching_dispatch.team_id if matching_dispatch else leader_team_ids[0]

    if resolved_team_id is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Register your rescue unit before responding to alerts.")

    result = await process_sms_response(
        db=db,
        action=payload.action,
        report_id=payload.report_id,
        team_id=resolved_team_id,
        from_phone=payload.phone_number,
    )

    if not result.get("ok"):
        status_code = (
            status.HTTP_409_CONFLICT
            if result.get("status") in ("already_assigned", "team_unavailable")
            else status.HTTP_404_NOT_FOUND
            if result.get("status") in ("report_not_found", "unauthorized_phone")
            else status.HTTP_400_BAD_REQUEST
        )
        raise HTTPException(status_code=status_code, detail=result.get("reply_message"))

    return result


@router.post("/webhook")
async def inbound_sms_webhook(request: Request, db: Session = Depends(get_db)):
    """
    Receives inbound SMS replies ('ACCEPT <id>' or 'REJECT <id>') from Twilio (form-encoded)
    or JSON SMS gateway webhooks, processes ACCEPT/REJECT atomically, and updates dashboards.
    """
    content_type = (request.headers.get("content-type") or "").lower()
    is_twilio_form = False
    from_number: Optional[str] = None
    body_text: Optional[str] = None
    explicit_report_id: Optional[int] = None

    if "application/json" in content_type:
        data = await request.json()
        from_number = data.get("from_number") or data.get("From") or data.get("phone")
        body_text = data.get("body") or data.get("Body") or data.get("message")
        explicit_report_id = data.get("report_id")
    else:
        form = await request.form()
        is_twilio_form = "AccountSid" in form or "MessageSid" in form or "From" in form
        from_number = form.get("From") or form.get("from_number") or form.get("phone")
        body_text = form.get("Body") or form.get("body") or form.get("message")
        raw_rid = form.get("report_id")
        if raw_rid:
            try:
                explicit_report_id = int(raw_rid)
            except ValueError:
                explicit_report_id = None

    action, parsed_report_id = parse_sms_reply(body_text)
    report_id = explicit_report_id or parsed_report_id

    if not action:
        result = {
            "ok": False,
            "status": "invalid_command",
            "reply_message": "Unrecognized SMS reply. Please reply ACCEPT <id> or REJECT <id>.",
        }
    else:
        result = await process_sms_response(
            db=db,
            action=action,
            report_id=report_id,
            from_phone=from_number,
        )

    if is_twilio_form:
        msg_xml = escape(result.get("reply_message") or "Processed.")
        twiml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{msg_xml}</Message></Response>'
        return Response(content=twiml, media_type="application/xml")

    return result
