from sqlalchemy import Column, Integer, String, Text, Float, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class SmsDispatch(Base):
    """Tracks SMS emergency alerts sent to nearest rescue teams and their ACCEPT / REJECT responses."""

    __tablename__ = "sms_dispatches"

    id = Column(Integer, primary_key=True, index=True)
    report_id = Column(Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    rescue_request_code = Column(String(32), nullable=False, index=True)
    team_id = Column(Integer, ForeignKey("rescue_teams.id", ondelete="CASCADE"), nullable=False, index=True)
    phone_number = Column(String(30), nullable=False, index=True)
    distance_km = Column(Float, nullable=True)
    rank_order = Column(Integer, default=1, nullable=False)
    message_body = Column(Text, nullable=False)
    delivery_status = Column(String(30), default="logged_not_configured", nullable=False)  # 'sent', 'logged_not_configured', 'failed'
    provider_sid = Column(String(120), nullable=True)
    response_status = Column(String(20), default="pending", nullable=False, index=True)  # 'pending', 'accepted', 'rejected', 'expired'
    responded_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    report = relationship("Report", foreign_keys=[report_id])
    team = relationship("RescueTeam", foreign_keys=[team_id])

    __table_args__ = (
        Index("ix_sms_report_team", "report_id", "team_id"),
    )
