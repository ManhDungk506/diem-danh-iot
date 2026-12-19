from pydantic import BaseModel, ConfigDict
from typing import Optional, Literal
from datetime import datetime

class SessionBase(BaseModel):
    session_code: str
    class_id: Optional[int] = None
    subject_id: int
    lecturer_id: int
    start_time: datetime
    end_time: datetime
    status: str = "pending" # 'pending', 'active', 'closed'

class SessionCreate(SessionBase):
    pass

class SessionStatusUpdate(BaseModel):
    status: Literal["closed"]
    confirm_incomplete: bool = False

class SessionResponse(SessionBase):
    id: int
    created_at: Optional[datetime] = None
    class_code: Optional[str] = None
    subject_code: Optional[str] = None
    closes_at: Optional[datetime] = None
    class_name: Optional[str] = None
    subject_name: Optional[str] = None
    lecturer_name: Optional[str] = None
    attended_count: Optional[int] = 0
    total_students: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)
