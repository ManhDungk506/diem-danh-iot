from pydantic import BaseModel, ConfigDict, Field, field_validator
from typing import Literal
from typing import Optional, List
from datetime import datetime

class SessionBase(BaseModel):
    session_code: str | None = Field(None, max_length=50)
    course_id: Optional[int] = None
    class_id: Optional[int] = None
    subject_id: Optional[int] = None
    lecturer_id: Optional[int] = None
    device_id: Optional[int] = None
    start_time: datetime
    end_time: datetime
    late_after_minutes: int = Field(15, ge=0, le=240)
    status: Literal["pending", "active"] = "pending"

    @field_validator("start_time", "end_time")
    @classmethod
    def local_time(cls, value):
        return value.astimezone().replace(tzinfo=None) if value.tzinfo else value

class SessionCreate(SessionBase):
    pass

class SessionStatusUpdate(BaseModel):
    status: str # 'pending', 'active', 'closed'

class SessionResponse(BaseModel):
    id: int
    session_code: str
    course_id: Optional[int] = None
    course_code: Optional[str] = None
    course_name: Optional[str] = None
    class_id: Optional[int] = None
    class_name: Optional[str] = None
    subject_id: int
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    lecturer_id: int
    lecturer_name: Optional[str] = None
    device_id: Optional[int] = None
    device_code: Optional[str] = None
    start_time: datetime
    end_time: datetime
    late_after_minutes: int = 15
    status: str
    is_expired: bool = False
    effective_status: str = "pending"
    created_at: Optional[datetime] = None
    attended_count: Optional[int] = 0
    on_time_count: Optional[int] = 0
    late_count: Optional[int] = 0
    total_students: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)

class SessionRosterItem(BaseModel):
    student_id: int
    mssv: str
    full_name: str
    class_code: Optional[str] = None
    has_face_registered: bool = False
    attendance_status: str # 'present', 'late', 'not_attended', 'absent', 'excused'
    attendance_time: Optional[datetime] = None
    verification_method: Optional[str] = None
    verification_score: Optional[float] = None
    device_code: Optional[str] = None

class SessionRosterSummary(BaseModel):
    total_students: int
    on_time_count: int
    late_count: int
    not_attended_count: int
    absent_count: int
    manual_count: int = 0

class SessionRosterResponse(BaseModel):
    session: SessionResponse
    summary: SessionRosterSummary
    students: List[SessionRosterItem]


class AttendanceAdjustment(BaseModel):
    status: Literal["present", "late", "absent", "excused"]
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason", mode="before")
    @classmethod
    def trim_reason(cls, value):
        return value.strip() if isinstance(value, str) else value
