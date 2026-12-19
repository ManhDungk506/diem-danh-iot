from sqlalchemy import Boolean, Column, Integer, String, DateTime, func
from app.db.base import Base

class Device(Base):
    __tablename__ = "devices"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    device_code = Column(String(50), unique=True, index=True, nullable=False)
    device_name = Column(String(100), nullable=False)
    device_type = Column(String(50), default="esp32_hardware", nullable=False) # 'simulated_webcam', 'esp32_hardware'
    status = Column(String(20), default="online", nullable=False) # 'online', 'offline', 'disabled'
    current_session_id = Column(Integer, nullable=True) # Gắn cứng buổi học hiện tại cho thiết bị IoT
    device_secret_hash = Column(String(255), nullable=True) # SHA-256 HMAC key hash cho xác thực X-Device-Key
    ip_address = Column(String(64), nullable=True)
    firmware_version = Column(String(32), nullable=True)
    current_mode = Column(String(32), nullable=True)
    wifi_rssi = Column(Integer, nullable=True)
    rfid_ok = Column(Boolean, nullable=True)
    camera_ok = Column(Boolean, nullable=True)
    tft_ok = Column(Boolean, nullable=True)
    last_seen_at = Column(DateTime, nullable=True)
    last_heartbeat_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, server_default=func.now())
