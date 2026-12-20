from pydantic import BaseModel, ConfigDict
from typing import Optional, Dict, Any
from datetime import datetime

class QRValidateRequest(BaseModel):
    mssv: str
    session_id: Optional[int] = None

class QRValidateResponse(BaseModel):
    is_valid: bool
    mssv: str
    student_id: Optional[int] = None
    student_name: Optional[str] = None
    class_name: Optional[str] = None
    has_face_profile: bool = False
    is_already_attended: bool = False
    message: str

class AttendanceVerifyRequest(BaseModel):
    mssv: str
    session_id: int
    image_base64: str # Ảnh chụp khuôn mặt trực tiếp từ webcam
    device_code: Optional[str] = "DEV_WEBCAM_01"
    request_id: str # UUID chống replay

class DeviceSimulatorState(BaseModel):
    lcd_line1: str
    lcd_line2: str
    lcd_line3: Optional[str] = None
    lcd_line4: Optional[str] = None
    led_color: str # 'green', 'red', 'yellow', 'off'
    buzzer_action: str # 'short_beep', 'error_beep', 'none'

class AttendanceVerifyResponse(BaseModel):
    success: bool
    result_code: str # MATCH, NO_MATCH, UNCERTAIN, NO_FACE, MULTIPLE_FACES, LOW_QUALITY, ALREADY_ATTENDED, etc.
    mssv: str
    student_name: Optional[str] = None
    session_code: Optional[str] = None
    verification_score: Optional[float] = None
    failure_reason: Optional[str] = None
    attendance_time: Optional[datetime] = None
    processing_time_ms: float
    device_state: DeviceSimulatorState
    remaining_attempts: int

class ESP32AttendanceResponse(BaseModel):
    success: bool
    status: str # success, invalid_student, student_inactive, session_closed, not_in_class, already_attended, no_face_profile, rate_limited, face_mismatch, uncertain, no_face, multiple_faces, low_quality, invalid_image, model_error
    result_code: str
    mssv: str
    student_name: Optional[str] = None
    session_code: Optional[str] = None
    score: Optional[float] = None
    message: str
    remaining_attempts: int
    processing_time_ms: float

class ESP32StatusResponse(BaseModel):
    online: bool
    camera_test_id: Optional[str] = None
    issue_id: Optional[str] = None
    issue_mssv: Optional[str] = None
    active_session_id: Optional[int] = None
    active_session_code: Optional[str] = None
    class_code: Optional[str] = None
    class_name: Optional[str] = None
    active_count: int = 0
    subject_name: Optional[str] = None
    message: str

class AttendanceRecordResponse(BaseModel):
    id: int
    session_id: int
    student_id: int
    mssv: Optional[str] = None
    student_name: Optional[str] = None
    attendance_time: datetime
    status: str
    has_photo: bool
    verification_method: str
    verification_score: Optional[float] = None
    device_code: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class VerificationLogResponse(BaseModel):
    id: int
    session_id: Optional[int] = None
    student_id: Optional[int] = None
    mssv: Optional[str] = None
    student_name: Optional[str] = None
    request_id: str
    result_code: str
    verification_score: Optional[float] = None
    processing_time_ms: Optional[float] = None
    failure_reason: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
