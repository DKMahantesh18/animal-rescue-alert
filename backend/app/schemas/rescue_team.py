from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime

class RescueTeamBase(BaseModel):
    name: str
    contact_phone: str
    address: Optional[str] = None
    district: Optional[str] = None
    taluk: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    current_latitude: Optional[float] = None
    current_longitude: Optional[float] = None
    area_of_operation: Optional[str] = None
    status: Optional[str] = "active"

class RescueTeamCreate(RescueTeamBase):
    leader_id: Optional[int] = None

class RescueTeamUpdate(BaseModel):
    name: Optional[str] = None
    contact_phone: Optional[str] = None
    address: Optional[str] = None
    district: Optional[str] = None
    taluk: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    current_latitude: Optional[float] = None
    current_longitude: Optional[float] = None
    area_of_operation: Optional[str] = None
    status: Optional[str] = None
    leader_id: Optional[int] = None

class RescueTeamResponse(RescueTeamBase):
    id: int
    leader_id: Optional[int] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)

class NearbyTeamResponse(RescueTeamBase):
    id: int
    leader_id: Optional[int] = None
    distance_km: Optional[float] = None
    eta_minutes: Optional[int] = None

    model_config = ConfigDict(from_attributes=True)
