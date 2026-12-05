from pydantic import BaseModel, ConfigDict
from typing import Optional, List
from datetime import datetime

class SessionBase(BaseModel):
    session_code: str
    course_id: Optional[int] = None
    class_id: Optional[int] = None
    subject_id: Optional[int] = None
    lecturer_id: Optional[int] = None
    device_id: Optional[int] = None
    start_time: datetime
    end_time: datetime
    late_after_minutes: int = 15
    status: str = "pending" # 'pending', 'active', 'closed'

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

class SessionRosterResponse(BaseModel):
    session: SessionResponse
    summary: SessionRosterSummary
    students: List[SessionRosterItem]
