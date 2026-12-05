from sqlalchemy import Column, Integer, String, DateTime, func
from app.db.base import Base

class Device(Base):
    __tablename__ = "devices"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    device_code = Column(String(50), unique=True, index=True, nullable=False)
    device_name = Column(String(100), nullable=False)
    device_type = Column(String(50), default="simulated_webcam", nullable=False) # 'simulated_webcam', 'esp32_hardware'
    status = Column(String(20), default="online", nullable=False) # 'online', 'offline', 'disabled'
    current_session_id = Column(Integer, nullable=True) # Gắn cứng buổi học hiện tại cho thiết bị IoT
    last_seen_at = Column(DateTime, server_default=func.now(), onupdate=func.now())
    created_at = Column(DateTime, server_default=func.now())
