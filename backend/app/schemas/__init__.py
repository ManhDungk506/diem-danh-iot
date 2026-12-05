from app.schemas.user import UserBase, UserCreate, UserLogin, UserResponse, TokenResponse
from app.schemas.student import StudentBase, StudentCreate, StudentUpdate, StudentResponse, StudentDetailResponse
from app.schemas.face_profile import FaceProfileResponse, FaceProfileStatus
from app.schemas.class_schema import (
    ClassBase, ClassCreate, ClassResponse,
    SubjectBase, SubjectCreate, SubjectResponse,
    CourseBase, CourseCreate, CourseResponse, CourseEnrollRequest
)
from app.schemas.attendance_session import (
    SessionBase, SessionCreate, SessionStatusUpdate, SessionResponse,
    SessionRosterItem, SessionRosterSummary, SessionRosterResponse
)
from app.schemas.attendance import (
    QRValidateRequest, QRValidateResponse, AttendanceVerifyRequest,
    AttendanceVerifyResponse, AttendanceRecordResponse, VerificationLogResponse, DeviceSimulatorState,
    ESP32AttendanceResponse, ESP32StatusResponse
)
from app.schemas.device import DeviceBase, DeviceCreate, DeviceAssignSessionRequest, DeviceResponse, AttendanceSummaryReport

__all__ = [
    "UserBase", "UserCreate", "UserLogin", "UserResponse", "TokenResponse",
    "StudentBase", "StudentCreate", "StudentUpdate", "StudentResponse", "StudentDetailResponse",
    "FaceProfileResponse", "FaceProfileStatus",
    "ClassBase", "ClassCreate", "ClassResponse", "SubjectBase", "SubjectCreate", "SubjectResponse",
    "CourseBase", "CourseCreate", "CourseResponse", "CourseEnrollRequest",
    "SessionBase", "SessionCreate", "SessionStatusUpdate", "SessionResponse",
    "SessionRosterItem", "SessionRosterSummary", "SessionRosterResponse",
    "QRValidateRequest", "QRValidateResponse", "AttendanceVerifyRequest",
    "AttendanceVerifyResponse", "AttendanceRecordResponse", "VerificationLogResponse", "DeviceSimulatorState",
    "ESP32AttendanceResponse", "ESP32StatusResponse",
    "DeviceBase", "DeviceCreate", "DeviceAssignSessionRequest", "DeviceResponse", "AttendanceSummaryReport"
]
