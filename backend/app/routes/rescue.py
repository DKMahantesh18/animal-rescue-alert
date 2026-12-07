import math
from datetime import datetime, timedelta, timezone
from fastapi import APIRouter, Depends, status, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Dict, Any, Optional
from uuid import uuid4

from app.database import get_db
from app.schemas.rescue_team import RescueTeamCreate, RescueTeamResponse, RescueTeamUpdate, NearbyTeamResponse
from app.schemas.report import (
    ReportResponse, ReportStatusUpdate, ReportWithEligibility, RescueLocationUpdate, RescueRoute, RescueRouteUpdate,
    RescueTrackingResponse,
)
from app.models.rescue_team import RescueTeam
from app.models.report import Report
from app.models.rescue_gps import RescueGPSLog
from app.models.user import User
from app.services.auth_service import get_current_user, get_current_active_rescue_user, get_current_user_optional, get_current_admin_user
from app.services.notification_service import notification_service
from app.services.rescue_dispatch import (
    COMPLETED_STATUSES, PENDING_STATUSES, available_rescue_teams, claim_rescue, normalize_operational_zone,
    rank_team_bases, ranked_rescue_teams, registered_rescue_team,
)
from app.models.sms_dispatch import SmsDispatch
from app.services.websocket_manager import rescue_ws_manager
from app.utils.geo import calculate_haversine_km, calculate_eta_minutes

router = APIRouter(prefix="/rescue", tags=["Rescue Operations"])
rescues_router = APIRouter(prefix="/rescues", tags=["Rescue Operations"])

STATUS_ALIASES = {
    "pending": "pending",
    "pending_dispatch": "pending",
    "accepted": "accepted",
    "assigned": "accepted",
    "on_the_way": "on_the_way",
    "ontheway": "on_the_way",
    "en_route": "on_the_way",
    "enroute": "on_the_way",
    "arrived": "arrived",
    "rescue_in_progress": "rescue_in_progress",
    "in_progress": "rescue_in_progress",
    "rescued": "rescued",
    "animal_rescued": "rescued",
    "completed": "completed",
    "closed": "completed",
}

STATUS_ORDER = {
    "pending": 0,
    "accepted": 1,
    "on_the_way": 2,
    "arrived": 3,
    "rescue_in_progress": 4,
    "rescued": 5,
    "completed": 6,
}

@router.get("/teams", response_model=List[RescueTeamResponse])
def get_rescue_teams(db: Session = Depends(get_db)):
    """Returns all registered rescue teams and NGOs with their geographical base coordinates."""
    return db.query(RescueTeam).order_by(RescueTeam.created_at.asc()).all()


@router.post("/teams", response_model=RescueTeamResponse, status_code=status.HTTP_201_CREATED)
def create_rescue_team(
    team_in: RescueTeamCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    """Registers or updates a rescue team/NGO with real location coordinates."""
    target_leader_id = team_in.leader_id or current_user.id
    team_in.address = normalize_operational_zone(team_in.address)
    team_in.district = normalize_operational_zone(team_in.district)
    team_in.taluk = normalize_operational_zone(team_in.taluk)
    team_in.area_of_operation = normalize_operational_zone(team_in.area_of_operation)
    team_in.status = team_in.status.strip().lower() if team_in.status else None
    if current_user.role != "admin" and target_leader_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You can only register your own rescue unit.")
    
    # Check if a team already exists for this leader, update it instead of creating duplicate entries
    existing_team = db.query(RescueTeam).filter(RescueTeam.leader_id == target_leader_id).first()
    if existing_team and (current_user.role != "admin" or team_in.leader_id == current_user.id):
        existing_team.name = team_in.name
        existing_team.contact_phone = team_in.contact_phone
        existing_team.address = team_in.address
        existing_team.district = team_in.district
        existing_team.taluk = team_in.taluk
        existing_team.latitude = team_in.latitude
        existing_team.longitude = team_in.longitude
        existing_team.current_latitude = team_in.latitude
        existing_team.current_longitude = team_in.longitude
        existing_team.area_of_operation = team_in.area_of_operation or existing_team.area_of_operation
        existing_team.status = team_in.status or existing_team.status
        db.commit()
        db.refresh(existing_team)
        return existing_team

    team = RescueTeam(
        name=team_in.name,
        contact_phone=team_in.contact_phone,
        address=team_in.address,
        district=team_in.district,
        taluk=team_in.taluk,
        latitude=team_in.latitude,
        longitude=team_in.longitude,
        current_latitude=team_in.latitude,
        current_longitude=team_in.longitude,
        area_of_operation=team_in.area_of_operation or "District Region",
        status=team_in.status or "active",
        leader_id=target_leader_id
    )
    db.add(team)
    db.commit()
    db.refresh(team)
    return team


@router.put("/teams/{team_id}", response_model=RescueTeamResponse)
@router.patch("/teams/{team_id}", response_model=RescueTeamResponse)
def update_rescue_team(
    team_id: int,
    team_in: RescueTeamUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    """Updates rescue team details, location coordinates, or active status."""
    team = db.query(RescueTeam).filter(RescueTeam.id == team_id).first()
    if not team:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rescue team not found.")

    if current_user.role != "admin" and team.leader_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Permission denied to update this rescue team.")

    update_data = team_in.model_dump(exclude_unset=True)
    for key in ("address", "district", "taluk", "area_of_operation"):
        if key in update_data:
            update_data[key] = normalize_operational_zone(update_data[key])
    if update_data.get("status"):
        update_data["status"] = update_data["status"].strip().lower()
    if current_user.role != "admin" and "leader_id" in update_data and update_data["leader_id"] != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only an administrator can change the unit leader.")
    if any(key in update_data and update_data[key] != getattr(team, key) for key in ("latitude", "longitude")):
        update_data.setdefault("current_latitude", None)
        update_data.setdefault("current_longitude", None)
    for field, val in update_data.items():
        setattr(team, field, val)

    db.commit()
    db.refresh(team)
    return team


@router.get("/requests", response_model=List[ReportWithEligibility])
def get_pending_rescue_requests(
    include_unavailable: bool = False,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    """List claimable requests, with optional visibility into the full pending queue."""
    team = registered_rescue_team(db, current_user.id)
    teams = available_rescue_teams(db) if team else []
    team_is_available = team is not None and any(candidate.id == team.id for candidate in teams)
    if not team_is_available and not include_unavailable:
        return []

    pending_query = db.query(Report).filter(
        Report.assigned_team_id.is_(None),
        Report.status.in_(PENDING_STATUSES),
    )
    pending_reports = pending_query.order_by(Report.created_at.desc()).all()

    eligible_reports = []
    other_reports = []
    for report in pending_reports:
        distance = None
        if team_is_available:
            ranked = ranked_rescue_teams(db, report, teams=teams, declined_ids=())
            distance = next((km for unit, km in ranked if unit.id == team.id), None)
        report.can_accept = distance is not None
        report.distance_km = distance
        report.eta_minutes = calculate_eta_minutes(distance)
        if report.can_accept:
            eligible_reports.append(report)
        elif include_unavailable:
            other_reports.append(report)

    return sorted(eligible_reports, key=lambda report: report.distance_km) + other_reports


@router.get("/my-requests", response_model=List[ReportResponse])
def get_my_rescue_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    """
    Returns all rescue requests assigned to the logged-in rescue team with live distance and ETA.
    """
    team = registered_rescue_team(db, current_user.id)
    if not team:
        return []
    t_base_lat = team.latitude
    t_base_lng = team.longitude

    my_reports = db.query(Report).filter(
        Report.assigned_team_id == team.id
    ).order_by(Report.updated_at.desc()).all()

    for report in my_reports:
        eff_team_lat = report.team_latitude if report.team_latitude is not None else t_base_lat
        eff_team_lng = report.team_longitude if report.team_longitude is not None else t_base_lng
        dist = calculate_haversine_km(eff_team_lat, eff_team_lng, report.latitude, report.longitude)
        eta = calculate_eta_minutes(dist)
        report.distance_km = dist
        report.eta_minutes = eta

    return my_reports


@router.get("/active", response_model=List[ReportResponse])
def get_active_rescue_requests(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    """Alias for /my-requests to fetch active rescue missions."""
    return get_my_rescue_requests(db=db, current_user=current_user)


@router.post("/requests/{report_id}/accept", response_model=ReportResponse)
@router.post("/{report_id}/accept", response_model=ReportResponse)
async def accept_rescue_request(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    """
    Atomically assigns a pending rescue request to the logged-in rescue team.
    Initializes tracking from the team's latest known location or its registered base.
    Returns HTTP 409 Conflict if another team has already accepted the request.
    Broadcasts real-time update via WebSocket.
    """
    team = registered_rescue_team(db, current_user.id)
    
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue report not found."
        )

    # CRITICAL ATOMIC CONCURRENCY CHECK: Validate request is pending and unassigned
    if report.assigned_team_id is not None:
        if not team or report.assigned_team_id != team.id:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Rescue request already assigned to another team."
            )
        else:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Rescue request has already been accepted by your team."
            )

    if report.status not in PENDING_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Rescue request is no longer pending."
        )

    if not team:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Register your rescue unit before accepting requests.")

    now = datetime.utcnow()
    outcome = claim_rescue(db, report, team.id, now)
    if outcome != "accepted":
        db.rollback()
        if outcome == "team_unavailable":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="An active rescue unit within the dispatch radius can accept this request.",
            )
        latest = db.get(Report, report_id, populate_existing=True)
        if latest and latest.assigned_team_id == team.id:
            detail = "Rescue request has already been accepted by your team."
        elif latest and latest.assigned_team_id is not None:
            detail = "Rescue request already assigned to another team."
        else:
            detail = "Rescue request is no longer pending."
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=detail)

    db.commit()
    db.expire_all()
    report = db.query(Report).filter(Report.id == report_id).first()

    base_lat, base_lng = report.team_latitude, report.team_longitude

    # Publish the committed assignment before notifications and timeline entries.
    try:
        ts_iso = now.isoformat()
        await rescue_ws_manager.broadcast_status_update(
            report_id=report.id,
            status="accepted",
            rescue_team_id=team.id,
            rescue_team_name=team.name,
            rescue_team_phone=team.contact_phone,
            timestamp=ts_iso,
        )
        await rescue_ws_manager.broadcast_request_accepted(
            report_id=report.id,
            rescue_team_id=team.id,
            rescue_team_name=team.name,
            timestamp=ts_iso,
        )
    except Exception:
        pass

    # Synchronize SMS dispatch state: mark accepting team's SMS accepted, expire others
    try:
        db.query(SmsDispatch).filter(
            SmsDispatch.report_id == report_id,
            SmsDispatch.team_id == team.id,
            SmsDispatch.response_status == "pending",
        ).update(
            {SmsDispatch.response_status: "accepted", SmsDispatch.responded_at: now},
            synchronize_session=False,
        )
        db.query(SmsDispatch).filter(
            SmsDispatch.report_id == report_id,
            SmsDispatch.team_id != team.id,
            SmsDispatch.response_status == "pending",
        ).update(
            {SmsDispatch.response_status: "expired", SmsDispatch.responded_at: now},
            synchronize_session=False,
        )
        db.commit()
    except Exception:
        pass

    # Calculate initial distance & ETA from base coordinates
    initial_dist = calculate_haversine_km(base_lat, base_lng, report.latitude, report.longitude)
    initial_eta = calculate_eta_minutes(initial_dist)
    report.distance_km = initial_dist
    report.eta_minutes = initial_eta

    # Record timeline event for rescue unit assignment
    try:
        from app.services.timeline_service import record_timeline_event
        record_timeline_event(
            db=db,
            report_id=report.id,
            status="accepted",
            title="Rescue Unit Assigned",
            description=f"Mission accepted by {team.name}. Unit preparing dispatch from base.",
            actor_name=team.name
        )
    except Exception:
        pass

    # Record in-app notification for the citizen reporter
    try:
        from app.routes.notifications import create_in_app_notification
        create_in_app_notification(
            db=db,
            title=f"🚑 Rescue Team Dispatched: #{report.id}",
            message=f"Rescue unit '{team.name}' has accepted your report and is heading to the location.",
            notif_type="rescue_accepted",
            user_id=report.reporter_id,
            report_id=report.id
        )
    except Exception:
        pass

    # Debug Logging
    print(f"\n========================================================")
    print(f"Report #{report.id} accepted by: {team.name} (Team ID: {team.id})")
    print(f"Animal Location: ({report.latitude}, {report.longitude})")
    print(f"Rescue Base Location: ({base_lat}, {base_lng})")
    print(f"Initial Distance: {initial_dist} km | ETA: {initial_eta} mins")
    print(f"========================================================\n")

    # Notify assignment & status update
    try:
        notification_service.notify_team_assignment(report.id, team.name)
        if report.reporter and report.reporter.email:
            notification_service.notify_status_change(
                report.id, "pending", "accepted", report.reporter.email
            )
    except Exception:
        pass

    return report


@router.post("/requests/{report_id}/location", response_model=ReportResponse)
@router.post("/{report_id}/location", response_model=ReportResponse)
async def update_rescue_location(
    report_id: int,
    loc_in: RescueLocationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    """
    Updates the live GPS coordinates of the assigned rescue team for an active rescue.
    Broadcasts real-time vehicle GPS telemetry via WebSocket to User & Rescue Dashboards.
    """
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue report not found."
        )

    team = report.assigned_team
    if not team or (current_user.role != "admin" and team.leader_id != current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only broadcast GPS coordinates for rescue requests assigned to your unit."
        )

    # Stop accepting location updates once mission is rescued/completed/closed
    if (report.status or "").lower().strip() in COMPLETED_STATUSES:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Live GPS tracking has stopped because this rescue is already completed."
        )

    # Validate finite GPS coordinates & accuracy bounds
    if not (math.isfinite(loc_in.latitude) and math.isfinite(loc_in.longitude)):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid GPS coordinates."
        )
    if loc_in.latitude == 0.0 and loc_in.longitude == 0.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid null-island (0, 0) GPS coordinates."
        )
    if loc_in.accuracy is not None and loc_in.accuracy > 2000.0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="GPS fix accuracy is too low (>2000m). Waiting for stronger signal."
        )

    now = datetime.utcnow()
    update_time = loc_in.timestamp or now
    if update_time.tzinfo is not None:
        update_time = update_time.astimezone(timezone.utc).replace(tzinfo=None)
    if update_time > now + timedelta(minutes=1):
        update_time = now

    # Reject out-of-order or stale location updates
    if report.last_location_update and update_time < report.last_location_update <= now + timedelta(minutes=1):
        return report

    # Avoid unnecessary DB writes on duplicate stationary GPS updates within 2 seconds
    if (
        report.team_latitude is not None
        and report.team_longitude is not None
        and report.last_location_update is not None
    ):
        moved_km = calculate_haversine_km(
            report.team_latitude, report.team_longitude, loc_in.latitude, loc_in.longitude
        )
        elapsed_sec = (update_time - report.last_location_update).total_seconds()
        if moved_km is not None and moved_km < 0.002 and 0 <= elapsed_sec < 2.0 and report.location_is_demo == loc_in.is_demo:
            return report

    report.team_latitude = loc_in.latitude
    report.team_longitude = loc_in.longitude
    report.team_accuracy = loc_in.accuracy
    report.location_is_demo = loc_in.is_demo
    report.last_location_update = update_time

    if not loc_in.is_demo:
        team.current_latitude = loc_in.latitude
        team.current_longitude = loc_in.longitude
        db.add(RescueGPSLog(
            rescue_id=report.id,
            team_id=team.id,
            latitude=loc_in.latitude,
            longitude=loc_in.longitude,
            accuracy=loc_in.accuracy,
            updated_at=update_time,
        ))

    db.commit()
    db.refresh(report)

    # Calculate live distance & ETA to fixed animal incident location
    distance = calculate_haversine_km(loc_in.latitude, loc_in.longitude, report.latitude, report.longitude)
    eta = calculate_eta_minutes(distance)
    report.distance_km = distance
    report.eta_minutes = eta

    # WebSocket Broadcast to User & Rescue Map (no sensitive user data)
    try:
        await rescue_ws_manager.broadcast_location_update(
            report_id=report.id,
            rescue_team_id=team.id,
            rescue_team_name=team.name,
            rescue_team_phone=team.contact_phone,
            latitude=loc_in.latitude,
            longitude=loc_in.longitude,
            accuracy=loc_in.accuracy,
            is_demo=loc_in.is_demo,
            distance_km=distance or 0.0,
            eta_minutes=eta or 1,
            status=report.status,
            timestamp=update_time.replace(tzinfo=timezone.utc).isoformat()
        )
    except Exception:
        pass

    return report


@router.patch("/requests/{report_id}/status", response_model=ReportResponse)
@router.patch("/{report_id}/status", response_model=ReportResponse)
async def update_rescue_request_status(
    report_id: int,
    status_in: ReportStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    """
    Updates the operational rescue status for a request assigned to the current team.
    Valid transitions: PENDING -> ACCEPTED -> ON_THE_WAY -> ARRIVED -> RESCUE_IN_PROGRESS -> RESCUED -> COMPLETED
    Broadcasts real-time status update via WebSocket.
    """
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue report not found."
        )

    team = report.assigned_team
    if not team or (current_user.role != "admin" and team.leader_id != current_user.id):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You can only update rescue requests assigned to your rescue unit."
        )

    old_status = report.status
    raw_new_status = status_in.status.lower().strip()
    canonical_new = STATUS_ALIASES.get(raw_new_status)
    if not canonical_new or canonical_new == "pending":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid rescue status transition target: '{status_in.status}'."
        )

    canonical_old = STATUS_ALIASES.get((old_status or "accepted").lower().strip(), "accepted")
    if STATUS_ORDER.get(canonical_new, 0) < STATUS_ORDER.get(canonical_old, 0):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid backward status transition from '{canonical_old}' to '{canonical_new}'."
        )

    report.status = canonical_new
    if canonical_new in ["rescued", "completed"] and report.completed_at is None:
        report.completed_at = datetime.utcnow()

    db.commit()
    db.refresh(report)

    # Record status transition in timeline
    try:
        from app.services.timeline_service import record_timeline_event
        readable_title = report.status.replace("_", " ").title()
        record_timeline_event(
            db=db,
            report_id=report.id,
            status=report.status,
            title=f"Status: {readable_title}",
            description=f"Rescue operation transitioned to {readable_title} by {team.name}.",
            actor_name=team.name
        )
    except Exception:
        pass

    # Record in-app notification for the citizen reporter (including arrival & completion alerts)
    try:
        from app.routes.notifications import create_in_app_notification
        readable_title = report.status.replace("_", " ").title()
        if report.status == "arrived":
            notif_title = f"📍 Rescue Team Arrived: Case #{report.id}"
            notif_msg = f"{team.name} has arrived at the incident location."
        elif report.status in ["rescued", "completed"]:
            notif_title = f"🐾 Animal Rescue {readable_title}: Case #{report.id}"
            notif_msg = f"{team.name} marked rescue #{report.id} as {readable_title}!"
        else:
            notif_title = f"📱 Status Update: Case #{report.id}"
            notif_msg = f"Rescue operation status updated to '{readable_title}'."

        create_in_app_notification(
            db=db,
            title=notif_title,
            message=notif_msg,
            notif_type="status_change",
            user_id=report.reporter_id,
            report_id=report.id
        )
    except Exception:
        pass

    # Broadcast WebSocket update
    try:
        await rescue_ws_manager.broadcast_status_update(
            report_id=report.id,
            status=report.status,
            rescue_team_id=team.id,
            rescue_team_name=team.name,
            rescue_team_phone=team.contact_phone,
            timestamp=datetime.utcnow().isoformat()
        )
    except Exception:
        pass

    try:
        if report.reporter and report.reporter.email:
            notification_service.notify_status_change(
                report.id, old_status, report.status, report.reporter.email
            )
    except Exception:
        pass

    return report


@router.get("/requests/{report_id}/tracking", response_model=RescueTrackingResponse)
@router.get("/{report_id}/tracking", response_model=RescueTrackingResponse)
def get_rescue_tracking(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Returns real-time delivery-style tracking data including animal coordinates, rescue team live GPS,
    distance in km, ETA in minutes, and mission status.
    Accessible by the reporter, assigned rescue team, and administrators.
    """
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Rescue report not found."
        )

    # RBAC Security Check
    is_admin = current_user.role == "admin"
    is_reporter = report.reporter_id == current_user.id
    is_assigned_team = False
    if current_user.role == "rescue_team":
        team = (
            db.query(RescueTeam)
            .filter(RescueTeam.leader_id == current_user.id, RescueTeam.id == report.assigned_team_id)
            .first()
        )
        if team:
            is_assigned_team = True

    if not (is_admin or is_reporter or is_assigned_team):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to view live tracking for this rescue request."
        )

    can_manage = report.assigned_team is not None and report.assigned_team.leader_id == current_user.id and (
        is_admin or is_assigned_team
    )

    # Determine effective team coordinates
    eff_team_lat = report.team_latitude
    eff_team_lng = report.team_longitude
    if (eff_team_lat is None or eff_team_lng is None) and report.assigned_team:
        eff_team_lat = report.assigned_team.latitude
        eff_team_lng = report.assigned_team.longitude

    distance = calculate_haversine_km(
        eff_team_lat, eff_team_lng,
        report.latitude, report.longitude
    )
    eta = calculate_eta_minutes(distance)

    return RescueTrackingResponse(
        report_id=report.id,
        title=report.title,
        description=report.description,
        animal_type=report.animal_type,
        status=report.status,
        severity=report.severity,
        animal_latitude=report.latitude,
        animal_longitude=report.longitude,
        animal_address=report.address,
        photo_url=report.photo_url,
        is_injured_ai=report.is_injured_ai,
        team_id=report.assigned_team_id,
        team_name=report.assigned_team.name if report.assigned_team else None,
        team_phone=report.assigned_team.contact_phone if report.assigned_team else None,
        team_base_latitude=report.assigned_team.latitude if can_manage else None,
        team_base_longitude=report.assigned_team.longitude if can_manage else None,
        reporter_phone=report.reporter.phone if can_manage and report.reporter else None,
        can_manage=can_manage,
        route=report.rescue_route,
        team_latitude=eff_team_lat,
        team_longitude=eff_team_lng,
        team_accuracy=report.team_accuracy,
        location_is_demo=report.location_is_demo,
        distance_km=distance,
        eta_minutes=eta,
        accepted_at=report.accepted_at,
        completed_at=report.completed_at,
        last_location_update=report.last_location_update,
        created_at=report.created_at,
        updated_at=report.updated_at
    )


@rescues_router.put("/{report_id}/route", response_model=RescueRoute)
async def update_rescue_route(
    report_id: int,
    route: RescueRouteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user),
):
    report = db.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Rescue report not found.")
    if not report.assigned_team or report.assigned_team.leader_id != current_user.id:
        raise HTTPException(status_code=403, detail="Only the assigned rescue unit can publish its route.")

    shared_route = RescueRoute(id=uuid4(), **route.model_dump())
    saved = db.query(Report).filter(
        Report.id == report_id,
        Report.assigned_team_id == report.assigned_team_id,
        Report.status.notin_(COMPLETED_STATUSES | set(PENDING_STATUSES)),
    ).update({Report.rescue_route: shared_route.model_dump(mode="json")}, synchronize_session=False)
    if not saved:
        raise HTTPException(status_code=409, detail="This rescue is no longer active.")
    db.commit()
    await rescue_ws_manager.broadcast_to_report(report_id, {"type": "route_update", "report_id": report_id})
    return shared_route


@router.get("/dashboard-stats")
def get_dashboard_stats(
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
) -> Dict[str, Any]:
    total_reports = db.query(Report).count()
    pending_emergencies = db.query(Report).filter(
        Report.assigned_team_id == None,
        Report.status.in_(["pending", "pending_dispatch"])
    ).count()

    my_active_rescues = 0
    my_rescued_count = 0
    if current_user and current_user.role in ["rescue_team", "admin"]:
        team = db.query(RescueTeam).filter(RescueTeam.leader_id == current_user.id).first()
        if team:
            my_active_rescues = db.query(Report).filter(
                Report.assigned_team_id == team.id,
                Report.status.in_(["accepted", "assigned", "on_the_way", "arrived", "rescue_in_progress", "in_progress"])
            ).count()
            my_rescued_count = db.query(Report).filter(
                Report.assigned_team_id == team.id,
                Report.status.in_(["rescued", "animal_rescued", "completed", "closed"])
            ).count()

    total_in_progress = db.query(Report).filter(
        Report.status.in_(["accepted", "assigned", "on_the_way", "arrived", "rescue_in_progress", "in_progress"])
    ).count()
    rescued_count = db.query(Report).filter(
        Report.status.in_(["rescued", "animal_rescued", "completed", "closed"])
    ).count()
    active_teams = db.query(RescueTeam).filter(RescueTeam.status == "active").count()
    critical_cases = db.query(Report).filter(
        Report.severity == "critical",
        ~Report.status.in_(["rescued", "animal_rescued", "completed", "closed"])
    ).count()

    # Real analytics from database
    total_users = db.query(User).count()
    total_teams = db.query(RescueTeam).count()

    # Species breakdown from actual reports
    from sqlalchemy import func
    species_rows = db.query(Report.animal_type, func.count(Report.id)).group_by(Report.animal_type).all()
    species_breakdown = {row[0]: row[1] for row in species_rows}

    # Severity breakdown
    severity_rows = db.query(Report.severity, func.count(Report.id)).group_by(Report.severity).all()
    severity_breakdown = {row[0]: row[1] for row in severity_rows}

    # Resolution rate
    resolution_rate = round((rescued_count / total_reports * 100), 1) if total_reports > 0 else 0.0

    return {
        "total_reports": total_reports,
        "pending_emergencies": pending_emergencies,
        "my_active_rescues": my_active_rescues,
        "my_rescued_count": my_rescued_count,
        "in_progress": total_in_progress,
        "rescued_count": rescued_count,
        "active_teams": active_teams,
        "total_teams": total_teams,
        "total_users": total_users,
        "critical_cases": critical_cases,
        "species_breakdown": species_breakdown,
        "severity_breakdown": severity_breakdown,
        "resolution_rate": resolution_rate
    }


@router.get("/requests/{report_id}/nearby-teams", response_model=List[NearbyTeamResponse])
def get_nearby_rescue_teams_for_report(
    report_id: int,
    db: Session = Depends(get_db)
):
    """
    Returns active units within range of the report, ordered by base distance.
    """
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Rescue report not found.")

    return _nearby_team_responses(ranked_rescue_teams(db, report, declined_ids=()))


@router.get("/nearby-teams", response_model=List[NearbyTeamResponse])
def get_nearby_rescue_teams_by_coords(
    latitude: float = Query(..., ge=-90, le=90),
    longitude: float = Query(..., ge=-180, le=180),
    db: Session = Depends(get_db)
):
    """Find registered active units within range of a location."""
    return _nearby_team_responses(rank_team_bases(available_rescue_teams(db), latitude, longitude))


def _nearby_team_responses(ranked):
    return [
        NearbyTeamResponse.model_validate(team).model_copy(update={
            "distance_km": distance,
            "eta_minutes": calculate_eta_minutes(distance),
        })
        for team, distance in ranked
    ]


@router.get("/{report_id}", response_model=RescueTrackingResponse)
def get_rescue_details(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Retrieve rescue details & latest tracking snapshot for an authorized user or assigned rescue unit."""
    return get_rescue_tracking(report_id=report_id, db=db, current_user=current_user)


# ============================================================================
# Canonical /api/rescues/{rescue_id}/* Endpoints (Step 8 API specification)
# ============================================================================

@rescues_router.post("/{rescue_id}/location", response_model=ReportResponse)
async def update_rescue_location_v2(
    rescue_id: int,
    loc_in: RescueLocationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    return await update_rescue_location(report_id=rescue_id, loc_in=loc_in, db=db, current_user=current_user)


@rescues_router.get("/{rescue_id}/tracking", response_model=RescueTrackingResponse)
def get_rescue_tracking_v2(
    rescue_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_rescue_tracking(report_id=rescue_id, db=db, current_user=current_user)


@rescues_router.patch("/{rescue_id}/status", response_model=ReportResponse)
async def update_rescue_status_v2(
    rescue_id: int,
    status_in: ReportStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    return await update_rescue_request_status(report_id=rescue_id, status_in=status_in, db=db, current_user=current_user)


@rescues_router.get("/{rescue_id}", response_model=RescueTrackingResponse)
def get_rescue_details_v2(
    rescue_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    return get_rescue_tracking(report_id=rescue_id, db=db, current_user=current_user)
