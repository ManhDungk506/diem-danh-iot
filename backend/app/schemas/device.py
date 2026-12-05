from pydantic import BaseModel, ConfigDict
from typing import Optional, List, Dict, Any
from datetime import datetime

class DeviceBase(BaseModel):
    device_code: str
    device_name: str
    device_type: str = "simulated_webcam"
    status: str = "online"

class DeviceCreate(DeviceBase):
    pass

class DeviceAssignSessionRequest(BaseModel):
    session_id: Optional[int] = None

class DeviceResponse(DeviceBase):
    id: int
    current_session_id: Optional[int] = None
    current_session_code: Optional[str] = None
    last_seen_at: Optional[datetime] = None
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
