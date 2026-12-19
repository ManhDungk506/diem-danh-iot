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
    attendance_status: Optional[str] = None # present, late
    mssv: str
    student_name: Optional[str] = None
    class_name: Optional[str] = None
    subject_name: Optional[str] = None
    session_code: Optional[str] = None
    card_uid: Optional[str] = None
    request_id: Optional[str] = None
    replayed: bool = False
    verification_score: Optional[float] = None
    failure_reason: Optional[str] = None
    attendance_time: Optional[datetime] = None
    processing_time_ms: float
    device_state: DeviceSimulatorState
    remaining_attempts: int
    retryable: bool = False
    quality_issue: Optional[str] = None
    blur_score: Optional[float] = None
    brightness: Optional[float] = None
    num_faces: Optional[int] = None

class ESP32AttendanceResponse(BaseModel):
    success: bool
    status: str # success, late, invalid_student, student_inactive, session_closed, not_in_class, already_attended, no_face_profile, rate_limited, face_mismatch, uncertain, no_face, multiple_faces, low_quality, invalid_image, model_error, card_not_registered, card_locked, card_revoked, card_uid_mismatch
    result_code: str
    attendance_status: Optional[str] = None # present, late
    mssv: str
    student_name: Optional[str] = None
    class_name: Optional[str] = None
    subject_name: Optional[str] = None
    session_code: Optional[str] = None
    card_uid: Optional[str] = None
    request_id: Optional[str] = None
    replayed: bool = False
    score: Optional[float] = None
    message: str
    remaining_attempts: int
    processing_time_ms: float
    retryable: bool = False
    quality_issue: Optional[str] = None
    blur_score: Optional[float] = None
    brightness: Optional[float] = None
    num_faces: Optional[int] = None

class ESP32PendingIssuanceSummary(BaseModel):
    has_job: bool = False
    job_code: Optional[str] = None
    action_type: Optional[str] = None
    mssv: Optional[str] = None
    student_name: Optional[str] = None
    expires_in_seconds: Optional[int] = None

class ESP32StatusResponse(BaseModel):
    online: bool
    active_session_id: Optional[int] = None
    active_session_code: Optional[str] = None
    subject_name: Optional[str] = None
    class_name: Optional[str] = None
    message: str
    pending_issuance_job: Optional[ESP32PendingIssuanceSummary] = None

class ESP32PrecheckRequest(BaseModel):
    device_code: str = "DEV_ESP32_S3"
    mssv: str
    card_uid: Optional[str] = None
    session_id: Optional[int] = None

class ESP32PrecheckResponse(BaseModel):
    session_id: Optional[int] = None
    valid: bool
    result_code: str
    status: str
    mssv: str
    student_name: Optional[str] = None
    class_name: Optional[str] = None
    subject_name: Optional[str] = None
    session_code: Optional[str] = None
    card_uid: Optional[str] = None
    remaining_attempts: int = 3
    message: str

class AttendanceRecordResponse(BaseModel):
    id: int
    session_id: int
    session_code: Optional[str] = None
    subject_name: Optional[str] = None
    class_code: Optional[str] = None
    student_id: int
    mssv: Optional[str] = None
    student_name: Optional[str] = None
    attendance_time: datetime
    status: str
    verification_method: str
    verification_score: Optional[float] = None
    device_code: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class VerificationLogResponse(BaseModel):
    id: int
    session_id: Optional[int] = None
    session_code: Optional[str] = None
    subject_name: Optional[str] = None
    student_id: Optional[int] = None
    mssv: Optional[str] = None
    student_name: Optional[str] = None
    device_code: Optional[str] = None
    request_id: str
    transaction_id: Optional[str] = None
    attempt_number: Optional[int] = None
    capture_id: Optional[str] = None
    result_code: str
    verification_score: Optional[float] = None
    processing_time_ms: Optional[float] = None
    failure_reason: Optional[str] = None
    has_reference_image: bool = False
    analysis: Optional[Dict[str, Any]] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
