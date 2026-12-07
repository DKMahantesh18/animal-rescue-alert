from sqlalchemy import Column, Integer, String, Float, DateTime, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.database import Base

class RescueTeam(Base):
    __tablename__ = "rescue_teams"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), nullable=False)
    contact_phone = Column(String(20), nullable=False)
    address = Column(String(200), nullable=True)
    district = Column(String(100), nullable=True)
    taluk = Column(String(100), nullable=True)
    latitude = Column(Float, nullable=True) # Base/Registered Station Latitude
    longitude = Column(Float, nullable=True) # Base/Registered Station Longitude
    current_latitude = Column(Float, nullable=True) # Live broadcast GPS Latitude
    current_longitude = Column(Float, nullable=True) # Live broadcast GPS Longitude
    area_of_operation = Column(String(150), nullable=True)
    status = Column(String(30), default="active", nullable=False) # 'active', 'busy', 'offline', 'inactive'
    leader_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    leader = relationship("User", back_populates="led_teams")
    assigned_reports = relationship("Report", back_populates="assigned_team")
