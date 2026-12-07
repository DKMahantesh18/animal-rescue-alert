from sqlalchemy.orm import Session
from typing import Optional, List
from datetime import datetime
from app.models.report import Report
from app.models.report_timeline import ReportTimeline
from app.schemas.report import ReportTimelineResponse

def record_timeline_event(
    db: Session,
    report_id: int,
    status: str,
    title: str,
    description: Optional[str] = None,
    actor_name: Optional[str] = None
) -> ReportTimeline:
    """
    Records a new milestone event in the report's rescue lifecycle timeline.
    """
    event = ReportTimeline(
        report_id=report_id,
        status=status,
        title=title,
        description=description,
        actor_name=actor_name,
        created_at=datetime.utcnow()
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return event

def get_timeline_for_report(db: Session, report_id: int) -> List[ReportTimelineResponse]:
    """
    Returns the complete chronological rescue status timeline for a given report,
    with graceful fallback for reports created before timeline tracking.
    """
    report = db.query(Report).filter(Report.id == report_id).first()
    if not report:
        return []

    events = (
        db.query(ReportTimeline)
        .filter(ReportTimeline.report_id == report_id)
        .order_by(ReportTimeline.created_at.asc())
        .all()
    )

    if events:
        return events

    # Dynamic fallback reconstruction
    timeline = [
        ReportTimelineResponse(
            report_id=report.id,
            status="reported",
            title="Incident Reported",
            description=f"Animal distress report ({report.animal_type}) submitted by citizen with GPS location.",
            actor_name=report.reporter.full_name if report.reporter else "Citizen Reporter",
            created_at=report.created_at
        )
    ]

    if report.accepted_at and report.assigned_team:
        timeline.append(
            ReportTimelineResponse(
                report_id=report.id,
                status="accepted",
                title="Rescue Unit Assigned",
                description=f"Mission accepted by {report.assigned_team.name}.",
                actor_name=report.assigned_team.name,
                created_at=report.accepted_at
            )
        )

    norm_status = (report.status or "").lower()
    if norm_status in ["on_the_way", "ontheway", "en_route", "enroute"]:
        timeline.append(
            ReportTimelineResponse(
                report_id=report.id,
                status="on_the_way",
                title="Rescue Unit En Route",
                description="Rescue vehicle dispatched and traveling to incident scene.",
                actor_name=report.assigned_team.name if report.assigned_team else "Rescue Unit",
                created_at=report.last_location_update or report.updated_at
            )
        )
    elif norm_status == "arrived":
        timeline.append(
            ReportTimelineResponse(
                report_id=report.id,
                status="arrived",
                title="Arrived On Scene",
                description="Rescue team has reached the distress location.",
                actor_name=report.assigned_team.name if report.assigned_team else "Rescue Unit",
                created_at=report.last_location_update or report.updated_at
            )
        )
    elif norm_status in ["rescue_in_progress", "in_progress"]:
        timeline.append(
            ReportTimelineResponse(
                report_id=report.id,
                status="rescue_in_progress",
                title="Rescue Operation In Progress",
                description="Active field medical aid and containment underway.",
                actor_name=report.assigned_team.name if report.assigned_team else "Rescue Unit",
                created_at=report.updated_at
            )
        )
    elif norm_status in ["rescued", "animal_rescued"]:
        timeline.append(
            ReportTimelineResponse(
                report_id=report.id,
                status="rescued",
                title="Animal Successfully Rescued",
                description="Animal has been safely extracted and received emergency care.",
                actor_name=report.assigned_team.name if report.assigned_team else "Rescue Unit",
                created_at=report.updated_at
            )
        )
    elif norm_status in ["completed", "closed"]:
        timeline.append(
            ReportTimelineResponse(
                report_id=report.id,
                status="completed",
                title="Case Completed & Closed",
                description="Rescue mission finalized and transferred to rehabilitation.",
                actor_name=report.assigned_team.name if report.assigned_team else "Rescue Command",
                created_at=report.updated_at
            )
        )

    return timeline
