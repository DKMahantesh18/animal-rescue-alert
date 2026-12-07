from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime


class SmsDispatchResponse(BaseModel):
    id: int
    report_id: int
    rescue_request_code: str
    team_id: int
    team_name: Optional[str] = None
    phone_number: str
    distance_km: Optional[float] = None
    rank_order: int
    message_body: str
    delivery_status: str
    provider_sid: Optional[str] = None
    response_status: str
    responded_at: Optional[datetime] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class SmsWebhookJson(BaseModel):
    from_number: Optional[str] = None
    phone: Optional[str] = None
    body: Optional[str] = None
    message: Optional[str] = None
    report_id: Optional[int] = None


class SmsActionRequest(BaseModel):
    report_id: int
    action: str  # ACCEPT or REJECT
    team_id: Optional[int] = None
    phone_number: Optional[str] = None
