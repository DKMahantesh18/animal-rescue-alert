from math import isfinite
import re

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.config import settings
from app.models.report import Report
from app.models.rescue_team import RescueTeam
from app.models.sms_dispatch import SmsDispatch
from app.utils.geo import calculate_haversine_km

PENDING_STATUSES = ("pending", "pending_dispatch")
COMPLETED_STATUSES = {"rescued", "animal_rescued", "completed", "closed"}


def normalize_operational_zone(label: str | None) -> str | None:
    if label is None:
        return None
    return re.sub(r"\b(ballari|bellary|belagallu)\b", "Ballari", label.strip(), flags=re.IGNORECASE)


def registered_rescue_team(db: Session, user_id: int):
    return db.query(RescueTeam).filter(RescueTeam.leader_id == user_id).order_by(RescueTeam.id).first()


def _valid_position(lat, lng):
    return lat is not None and lng is not None and isfinite(lat) and isfinite(lng) and -90 <= lat <= 90 and -180 <= lng <= 180


def dispatch_position(team: RescueTeam):
    if _valid_position(team.current_latitude, team.current_longitude):
        return team.current_latitude, team.current_longitude
    if _valid_position(team.latitude, team.longitude):
        return team.latitude, team.longitude
    return None, None


def available_rescue_teams(db: Session):
    return db.query(RescueTeam).populate_existing().filter(
        func.lower(func.trim(RescueTeam.status)) == "active",
        RescueTeam.leader_id.is_not(None),
    ).all()


def ranked_rescue_teams(db: Session, report: Report, teams=None, declined_ids=None):
    if teams is None:
        teams = available_rescue_teams(db)
    if declined_ids is None:
        declined_ids = {team_id for (team_id,) in db.query(SmsDispatch.team_id).filter(
            SmsDispatch.report_id == report.id, SmsDispatch.response_status == "rejected",
        )}
    return rank_team_bases(teams, report.latitude, report.longitude, declined_ids)


def rank_team_bases(teams, latitude, longitude, declined_ids=()):
    ranked = []
    for team in teams:
        if team.id in declined_ids or not _valid_position(team.latitude, team.longitude):
            continue
        distance = calculate_haversine_km(team.latitude, team.longitude, latitude, longitude)
        if distance is not None and distance <= settings.RESCUE_DISPATCH_RADIUS_KM:
            ranked.append((team, distance))
    return sorted(ranked, key=lambda item: (item[1], item[0].id))


def claim_rescue(db: Session, report: Report, team_id: int, now):
    """Claim one report exclusively in the caller's transaction."""
    if report.assigned_team_id is not None or report.status not in PENDING_STATUSES:
        return "already_assigned"
    # Keep the unit active until the conditional report update commits.
    active_unit = db.query(RescueTeam).filter(
        RescueTeam.id == team_id, func.lower(func.trim(RescueTeam.status)) == "active",
    ).update(
        {RescueTeam.status: RescueTeam.status}, synchronize_session=False,
    )
    if not active_unit:
        return "team_unavailable"

    db.refresh(report)
    if report.assigned_team_id is not None or report.status not in PENDING_STATUSES:
        return "already_assigned"
    ranked = ranked_rescue_teams(db, report, declined_ids=())
    team = next((candidate for candidate, _ in ranked if candidate.id == team_id), None)
    if not team:
        return "team_unavailable"

    latitude, longitude = dispatch_position(team)
    count = db.query(Report).filter(
        Report.id == report.id,
        Report.assigned_team_id.is_(None),
        Report.status.in_(PENDING_STATUSES),
    ).update({
        Report.assigned_team_id: team_id,
        Report.status: "accepted",
        Report.accepted_at: now,
        Report.team_latitude: latitude,
        Report.team_longitude: longitude,
        Report.last_location_update: None,
        Report.team_accuracy: None,
        Report.location_is_demo: False,
        Report.rescue_route: None,
        Report.updated_at: now,
    }, synchronize_session=False)
    return "accepted" if count else "already_assigned"
