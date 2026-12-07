import os
import uuid
from typing import List, Optional
from sqlalchemy.orm import Session
from fastapi import HTTPException, status, UploadFile

from app.models.report import Report
from app.models.user import User
from app.models.rescue_team import RescueTeam
from app.schemas.report import ReportCreate, ReportUpdate, ReportStatusUpdate
from app.ml.injury_detector import animal_injury_detector, severity_from_detections
from app.ml.subject_gate import classify_animal_subject
from app.services.notification_service import notification_service
from app.config import settings
from app.utils.validators import validate_image_file, validate_coordinates
from app.services.rescue_dispatch import normalize_operational_zone, ranked_rescue_teams

def save_uploaded_file(filename: str, file_bytes: bytes) -> str:
    """
    Saves an uploaded image to the server uploads folder and returns its public URL path.
    """
    os.makedirs(settings.UPLOADS_DIR, exist_ok=True)
    file_ext = os.path.splitext(filename)[1].lower() or ".jpg"
    unique_filename = f"{uuid.uuid4().hex}{file_ext}"
    file_path = os.path.join(settings.UPLOADS_DIR, unique_filename)
    
    with open(file_path, "wb") as f:
        f.write(file_bytes)
        
    return f"/uploads/{unique_filename}"

async def create_report(
    db: Session,
    title: str,
    description: str,
    latitude: float,
    longitude: float,
    address: Optional[str],
    user_animal_type: Optional[str],
    reporter: User,
    file: Optional[UploadFile] = None
) -> Report:
    validate_coordinates(latitude, longitude)
    
    photo_url = None
    ai_result = {"animal_type": user_animal_type or "Dog", "severity": "medium", "is_ai_classified": False}
    is_injured_str = "unknown"
    
    if file:
        file_bytes = file.file.read()
        validate_image_file(file.filename, len(file_bytes))
        ai_result = classify_animal_subject(file_bytes, user_specified_type=user_animal_type)
        injury_res = animal_injury_detector.detect(file_bytes)
        ai_result["is_injured"] = injury_res["is_injured"]
        if injury_res["assessment_available"]:
            is_injured_str = "yes" if injury_res["is_injured"] else "no"
        ai_result["severity"] = severity_from_detections(injury_res["detections"])
        photo_url = save_uploaded_file(file.filename, file_bytes)

    final_animal_type = ai_result.get("animal_type") or user_animal_type or "Dog"
    final_severity = ai_result.get("severity") or "medium"
    
    report = Report(
        title=title,
        description=description,
        animal_type=final_animal_type,
        severity=final_severity,
        status="pending",
        photo_url=photo_url,
        latitude=latitude,
        longitude=longitude,
        address=normalize_operational_zone(address) or f"Coordinates: {latitude:.4f}, {longitude:.4f}",
        reporter_id=reporter.id,
        assigned_team_id=None,
        is_injured_ai=is_injured_str,
        notification_status="not_configured"
    )
    
    db.add(report)
    db.commit()
    db.refresh(report)

    # Record initial lifecycle timeline event
    try:
        from app.services.timeline_service import record_timeline_event
        record_timeline_event(
            db=db,
            report_id=report.id,
            status="reported",
            title="Incident Reported",
            description=f"Animal distress report ({report.animal_type}) submitted by citizen with GPS location.",
            actor_name=reporter.full_name or "Citizen Reporter"
        )
    except Exception:
        pass

    # Record system-wide in-app notification for rescue teams and admins
    try:
        from app.routes.notifications import create_in_app_notification
        create_in_app_notification(
            db=db,
            title=f"🚨 New Incident Alert: #{report.id}",
            message=f"{report.animal_type} in distress reported at {report.address}. Immediate response requested.",
            notif_type="new_report",
            report_id=report.id
        )
    except Exception:
        pass

    # Requirement 13: Debug logging
    print(f"\n========================================================")
    print(f"Report #{report.id} animal location:")
    print(f"latitude={report.latitude}")
    print(f"longitude={report.longitude}")
    print(f"\nEligible rescue teams:")
    for team, dist in ranked_rescue_teams(db, report):
        print(f"Team: {team.name}")
        print(f"Distance: {dist} km")
        print()
    print(f"========================================================\n")

    # Dispatch email alert to rescue team
    try:
        created_at_str = report.created_at.strftime("%Y-%m-%d %H:%M:%S UTC") if report.created_at else None
        notif_status = await notification_service.send_rescue_report_alert(
            report_id=report.id,
            title=report.title,
            animal_type=final_animal_type,
            severity=final_severity,
            description=description,
            latitude=latitude,
            longitude=longitude,
            status=report.status,
            address=report.address,
            photo_url=photo_url,
            created_at=created_at_str,
            ai_result=ai_result
        )
        report.notification_status = notif_status
        db.commit()
        db.refresh(report)
    except Exception:
        report.notification_status = "failed"
        db.commit()
        db.refresh(report)

    # Broadcast new pending emergency to NGO/Rescue Command live feed (without sensitive reporter PII)
    try:
        from app.services.websocket_manager import rescue_ws_manager
        await rescue_ws_manager.broadcast_new_report({
            "id": report.id,
            "title": report.title,
            "description": report.description,
            "animal_type": report.animal_type,
            "severity": report.severity,
            "status": report.status,
            "photo_url": report.photo_url,
            "latitude": report.latitude,
            "longitude": report.longitude,
            "address": report.address,
            "is_injured_ai": report.is_injured_ai,
            "created_at": report.created_at.isoformat() if report.created_at else None,
        })
    except Exception:
        pass

    # Dispatch SMS notifications to the 2 nearest active rescue teams' registered phone numbers
    try:
        from app.services.sms_service import dispatch_nearest_two_sms
        await dispatch_nearest_two_sms(db, report)
    except Exception:
        pass

    return report

def get_reports(
    db: Session,
    animal_type: Optional[str] = None,
    severity: Optional[str] = None,
    status_filter: Optional[str] = None,
    reporter_id: Optional[int] = None
) -> List[Report]:
    query = db.query(Report)
    
    if animal_type:
        query = query.filter(Report.animal_type == animal_type)
    if severity:
        query = query.filter(Report.severity == severity)
    if status_filter:
        query = query.filter(Report.status == status_filter)
    if reporter_id:
        query = query.filter(Report.reporter_id == reporter_id)

    return query.order_by(Report.created_at.desc()).all()

def get_report_by_id(db: Session, report_id: int) -> Report:
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Report not found.")
    return report

def update_report_status(db: Session, report_id: int, status_in: ReportStatusUpdate) -> Report:
    from datetime import datetime
    report = get_report_by_id(db, report_id)
    old_status = report.status

    report.status = status_in.status
    assigned_team_name = None
    if status_in.assigned_team_id:
        team = db.query(RescueTeam).filter(RescueTeam.id == status_in.assigned_team_id).first()
        if team:
            if report.assigned_team_id != team.id:
                report.team_latitude = team.latitude
                report.team_longitude = team.longitude
                report.team_accuracy = None
                report.location_is_demo = False
                report.last_location_update = None
            report.assigned_team_id = team.id
            assigned_team_name = team.name
            if report.accepted_at is None:
                report.accepted_at = datetime.utcnow()
            notification_service.notify_team_assignment(report.id, team.name)
    elif status_in.assigned_team_id is None and report.status in ["pending", "pending_dispatch"]:
        report.assigned_team_id = None
        report.team_latitude = None
        report.team_longitude = None
        report.team_accuracy = None
        report.location_is_demo = False
        report.last_location_update = None

    db.commit()
    db.refresh(report)

    try:
        from app.services.timeline_service import record_timeline_event
        readable_title = (report.status or "").replace("_", " ").title()
        record_timeline_event(
            db=db,
            report_id=report.id,
            status=report.status,
            title=f"Status: {readable_title}",
            description=f"Operations updated to {readable_title}" + (f" (Unit: {assigned_team_name})." if assigned_team_name else "."),
            actor_name=assigned_team_name or "Dispatch Command"
        )
    except Exception:
        pass

    if report.reporter and report.reporter.email:
        notification_service.notify_status_change(
            report.id, old_status, report.status, report.reporter.email
        )

    return report
