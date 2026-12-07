from sqlalchemy import Column, Integer, Float, DateTime, ForeignKey, Index
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base


class RescueGPSLog(Base):
    """Stores historical and latest rescue vehicle GPS telemetry points for each rescue mission."""

    __tablename__ = "rescue_gps_logs"

    id = Column(Integer, primary_key=True, index=True)
    rescue_id = Column(Integer, ForeignKey("reports.id", ondelete="CASCADE"), nullable=False, index=True)
    team_id = Column(Integer, ForeignKey("rescue_teams.id", ondelete="CASCADE"), nullable=False, index=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    accuracy = Column(Float, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)

    report = relationship("Report", back_populates="gps_logs")

    __table_args__ = (
        Index("ix_rescue_gps_rescue_updated", "rescue_id", "updated_at"),
    )
