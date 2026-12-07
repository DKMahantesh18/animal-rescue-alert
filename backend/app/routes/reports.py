from fastapi import APIRouter, Depends, status, Form, File, UploadFile, Query, HTTPException
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database import get_db
from app.schemas.report import ReportResponse, ReportStatusUpdate, ReportTimelineResponse, ReportWithEligibility
from app.models.user import User
from app.services.auth_service import get_current_user, get_current_user_optional, get_current_active_rescue_user
from app.services.report_service import create_report, get_reports, get_report_by_id, update_report_status
from app.services.rescue_dispatch import COMPLETED_STATUSES, PENDING_STATUSES, ranked_rescue_teams, registered_rescue_team
from app.services.timeline_service import get_timeline_for_report
from app.services.geocoding_service import geocoding_service
from app.ml.injury_detector import animal_injury_detector, severity_from_detections
from app.ml.subject_gate import INVALID_SUBJECT_RESPONSE, InvalidSubjectError, classify_animal_subject
from app.utils.validators import validate_image_file

router = APIRouter(prefix="/reports", tags=["Reports"])

@router.get("/reverse-geocode")
async def reverse_geocode_location(
    lat: float = Query(..., description="GPS Latitude"),
    lng: float = Query(..., description="GPS Longitude")
):
    """
    Reverse geocodes exact GPS coordinates to the nearest and most specific human-readable address.
    """
    result = await geocoding_service.reverse_geocode(latitude=lat, longitude=lng)
    if not result or not result.get("address"):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Address could not be detected. Please try Refresh GPS."
        )
    return result

@router.post("/classify")
def classify_uploaded_image(
    file: UploadFile = File(...),
    animal_type: Optional[str] = Form(None)
):
    try:
        file_bytes = file.file.read()
        validate_image_file(file.filename, len(file_bytes))
        
        # 1. Species Identification (MobileNetV2 - 12 animal classes)
        species_res = classify_animal_subject(file_bytes, user_specified_type=animal_type)
        
        # 2. Injury Detection (YOLOv8n - bleeding, cut, fracture, infection)
        injury_res = animal_injury_detector.detect(file_bytes)
        
        is_injured = injury_res["is_injured"]
        detections = injury_res["detections"]

        combined_result = {
            # Species identification fields
            "animal_type": species_res.get("animal_type") or "Dog",
            "predicted_species": species_res.get("predicted_species") or species_res.get("animal_type") or "Dog",
            "species_confidence": species_res.get("confidence", 0.50),
            "confidence": species_res.get("confidence", 0.50),  # Backward compatibility
            "is_confident": species_res.get("is_confident", True),
            "species_model": "PyTorch MobileNetV2 (12 Classes)",
            "is_ai_classified": species_res.get("is_ai_classified", True),

            # Injury detection fields
            "injury_assessment_available": injury_res["assessment_available"],
            "is_injured": is_injured,
            "injury_detected": is_injured,
            "injury_count": injury_res.get("detections_count", 0),
            "injury_confidence_threshold": injury_res["confidence_threshold"],
            "injury_detections": detections,
            "injury_model": injury_res.get("model_name", "YOLOv8n Animal Injury Detector"),
            "injury_message": injury_res.get("message", ""),
            "image_dimensions": injury_res.get("image_dimensions", {"width": 0, "height": 0}),
            "severity": severity_from_detections(detections)
        }
        return combined_result
    except InvalidSubjectError:
        return INVALID_SUBJECT_RESPONSE
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e) or "Failed to classify image."
        )

@router.post("", response_model=ReportResponse, status_code=status.HTTP_201_CREATED)
async def submit_report(
    title: str = Form(...),
    description: str = Form(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    address: Optional[str] = Form(None),
    animal_type: Optional[str] = Form("Dog"),
    file: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    try:
        return await create_report(
            db=db,
            title=title,
            description=description,
            latitude=latitude,
            longitude=longitude,
            address=address,
            user_animal_type=animal_type,
            reporter=current_user,
            file=file
        )
    except InvalidSubjectError:
        return JSONResponse(status_code=422, content=INVALID_SUBJECT_RESPONSE)

@router.get("", response_model=List[ReportResponse])
def list_reports(
    animal_type: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    status_filter: Optional[str] = Query(None, alias="status"),
    my_reports_only: Optional[bool] = Query(False),
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional)
):
    if my_reports_only and current_user is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Sign in to view your reports.")
    reporter_id = current_user.id if (my_reports_only and current_user) else None
    return get_reports(
        db=db,
        animal_type=animal_type,
        severity=severity,
        status_filter=status_filter,
        reporter_id=reporter_id
    )

@router.get("/{report_id}", response_model=ReportWithEligibility)
def get_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: Optional[User] = Depends(get_current_user_optional),
):
    report = get_report_by_id(db, report_id)
    if (
        current_user and current_user.role in ("rescue_team", "admin")
        and report.assigned_team_id is None and report.status in PENDING_STATUSES
    ):
        team = registered_rescue_team(db, current_user.id)
        report.can_accept = team is not None and any(
            unit.id == team.id for unit, _ in ranked_rescue_teams(db, report, declined_ids=())
        )
    return report

@router.patch("/{report_id}/status", response_model=ReportResponse)
async def patch_report_status(
    report_id: int,
    status_in: ReportStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    report = get_report_by_id(db, report_id)
    if status_in.assigned_team_id is not None and status_in.assigned_team_id != report.assigned_team_id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Accept pending cases from the rescue dashboard.")
    if not report.assigned_team or (current_user.role != "admin" and report.assigned_team.leader_id != current_user.id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the assigned unit can update this rescue status.")
    if report.status in COMPLETED_STATUSES and status_in.status not in COMPLETED_STATUSES:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A completed rescue cannot be reopened.")
    updated = update_report_status(db, report_id, status_in)
    try:
        from datetime import datetime
        from app.services.websocket_manager import rescue_ws_manager
        await rescue_ws_manager.broadcast_status_update(
            report_id=updated.id,
            status=updated.status,
            rescue_team_id=updated.assigned_team_id,
            rescue_team_name=updated.assigned_team.name if updated.assigned_team else None,
            rescue_team_phone=updated.assigned_team.contact_phone if updated.assigned_team else None,
            timestamp=datetime.utcnow().isoformat()
        )
    except Exception:
        pass
    return updated

@router.get("/{report_id}/timeline", response_model=List[ReportTimelineResponse])
def get_report_timeline_endpoint(report_id: int, db: Session = Depends(get_db)):
    report = get_report_by_id(db, report_id)
    return get_timeline_for_report(db, report.id)

@router.post("/{report_id}/accept", response_model=ReportResponse)
async def accept_report_endpoint(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_rescue_user)
):
    from app.routes.rescue import accept_rescue_request
    return await accept_rescue_request(report_id=report_id, db=db, current_user=current_user)
