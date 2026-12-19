from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime

class DeviceBase(BaseModel):
    device_code: str
    device_name: str
    device_type: str = "esp32_hardware"
    status: str = "online"

class DeviceCreate(DeviceBase):
    pass

class DeviceAssignSessionRequest(BaseModel):
    session_id: Optional[int] = None

class DeviceResponse(DeviceBase):
    id: int
    current_session_id: Optional[int] = None
    current_session_code: Optional[str] = None
    has_api_key: bool = False
    is_actually_online: bool = False
    ip_address: Optional[str] = None
    firmware_version: Optional[str] = None
    current_mode: Optional[str] = None
    wifi_rssi: Optional[int] = None
    rfid_ok: Optional[bool] = None
    camera_ok: Optional[bool] = None
    tft_ok: Optional[bool] = None
    last_seen_at: Optional[datetime] = None
    last_heartbeat_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class DeviceApiKeyResponse(BaseModel):
    device_id: int
    device_code: str
    api_key: str
    message: str

class DeviceEventCreate(BaseModel):
    device_code: str
    event_type: str
    severity: str = "info"  # info, warning, error
    message: str
    metadata: Optional[Dict[str, Any]] = None

class DeviceActivityLogResponse(BaseModel):
    id: int
    device_id: Optional[int] = None
    device_code: str
    event_type: str
    severity: str
    message: str
    metadata_json: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class AttendanceSummaryReport(BaseModel):
    total_students: int
    total_classes: int
    total_courses: int = 0
    total_sessions: int
    total_attendances_today: int
    attendance_rate: float
    total_failed_verifications: int
    recent_verifications: List[Dict[str, Any]]
    average_processing_time_ms: float
