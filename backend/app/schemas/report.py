from pydantic import BaseModel, ConfigDict, Field
from typing import Annotated, Optional
from datetime import datetime
from uuid import UUID
from app.schemas.user import UserResponse
from app.schemas.rescue_team import RescueTeamResponse

class ReportBase(BaseModel):
    title: str
    description: str
    animal_type: str
    severity: Optional[str] = "medium"
    latitude: float
    longitude: float
    address: Optional[str] = None
    notification_status: Optional[str] = "not_configured"
    is_injured_ai: Optional[str] = None

class ReportCreate(ReportBase):
    photo_url: Optional[str] = None

class ReportUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    animal_type: Optional[str] = None
    severity: Optional[str] = None
    status: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    address: Optional[str] = None
    assigned_team_id: Optional[int] = None
    notification_status: Optional[str] = None
    is_injured_ai: Optional[str] = None

class ReportStatusUpdate(BaseModel):
    status: str
    assigned_team_id: Optional[int] = None

class RescueLocationUpdate(BaseModel):
    latitude: float = Field(..., ge=-90.0, le=90.0, description="Rescue vehicle GPS latitude")
    longitude: float = Field(..., ge=-180.0, le=180.0, description="Rescue vehicle GPS longitude")
    accuracy: Optional[float] = Field(None, ge=0.0, description="GPS accuracy in meters")
    timestamp: Optional[datetime] = None
    is_demo: bool = False

class RescueRouteGeometry(BaseModel):
    coordinates: list[tuple[
        Annotated[float, Field(ge=-180, le=180)],
        Annotated[float, Field(ge=-90, le=90)],
    ]] = Field(min_length=2, max_length=20000)

class RescueRouteUpdate(BaseModel):
    geometry: RescueRouteGeometry
    distance: float = Field(gt=0, allow_inf_nan=False)
    duration: float = Field(gt=0, allow_inf_nan=False)

class RescueRoute(RescueRouteUpdate):
    id: UUID

class RescueTrackingResponse(BaseModel):
    report_id: int
    title: str
    description: Optional[str] = None
    animal_type: str
    status: str
    severity: str
    animal_latitude: float
    animal_longitude: float
    animal_address: Optional[str] = None
    photo_url: Optional[str] = None
    is_injured_ai: Optional[str] = None
    team_id: Optional[int] = None
    team_name: Optional[str] = None
    team_phone: Optional[str] = None
    team_base_latitude: Optional[float] = None
    team_base_longitude: Optional[float] = None
    reporter_phone: Optional[str] = None
    can_manage: bool = False
    route: Optional[RescueRoute] = None
    team_latitude: Optional[float] = None
    team_longitude: Optional[float] = None
    team_accuracy: Optional[float] = None
    location_is_demo: bool = False
    distance_km: Optional[float] = None
    eta_minutes: Optional[int] = None
    accepted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    last_location_update: Optional[datetime] = None
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)

class ReportResponse(ReportBase):
    id: int
    status: str
    photo_url: Optional[str] = None
    notification_status: str = "not_configured"
    is_injured_ai: Optional[str] = None
    reporter_id: int
    assigned_team_id: Optional[int] = None
    accepted_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    team_latitude: Optional[float] = None
    team_longitude: Optional[float] = None
    team_accuracy: Optional[float] = None
    location_is_demo: bool = False
    last_location_update: Optional[datetime] = None
    distance_km: Optional[float] = None
    eta_minutes: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    reporter: Optional[UserResponse] = None
    assigned_team: Optional[RescueTeamResponse] = None

    model_config = ConfigDict(from_attributes=True)

class ReportWithEligibility(ReportResponse):
    can_accept: bool = False

class ReportTimelineResponse(BaseModel):
    id: Optional[int] = None
    report_id: int
    status: str
    title: str
    description: Optional[str] = None
    actor_name: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
