from sqlalchemy import Boolean, Column, Integer, String, Text, Float, DateTime, ForeignKey, JSON, false
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

class Report(Base):
    __tablename__ = "reports"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(150), nullable=False)
    description = Column(Text, nullable=False)
    animal_type = Column(String(50), nullable=False) # 'Dog', 'Cat', 'Bird', 'Wildlife', 'Other'
    severity = Column(String(20), default="medium", nullable=False) # 'low', 'medium', 'high', 'critical'
    status = Column(String(30), default="pending", nullable=False, index=True) # 'pending', 'assigned', 'in_progress', 'rescued', 'closed'
    photo_url = Column(String(500), nullable=True)
    latitude = Column(Float, nullable=False)
    longitude = Column(Float, nullable=False)
    address = Column(String(255), nullable=True)
    
    notification_status = Column(String(30), default="not_configured", nullable=False) # 'not_configured', 'sent', 'failed'
    is_injured_ai = Column(String(20), nullable=True) # 'yes', 'no', 'unknown'
    
    reporter_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    assigned_team_id = Column(Integer, ForeignKey("rescue_teams.id"), nullable=True, index=True)
    
    # Live Tracking & Delivery-style Assignment fields
    accepted_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    team_latitude = Column(Float, nullable=True)
    team_longitude = Column(Float, nullable=True)
    team_accuracy = Column(Float, nullable=True)
    location_is_demo = Column(Boolean, nullable=False, server_default=false())
    last_location_update = Column(DateTime, nullable=True)
    rescue_route = Column(JSON, nullable=True)
    
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    reporter = relationship("User", back_populates="reports", foreign_keys=[reporter_id])
    assigned_team = relationship("RescueTeam", back_populates="assigned_reports")
    timeline_events = relationship("ReportTimeline", back_populates="report", cascade="all, delete-orphan", order_by="ReportTimeline.created_at.asc()")
    gps_logs = relationship("RescueGPSLog", back_populates="report", cascade="all, delete-orphan", order_by="RescueGPSLog.updated_at.desc()")
