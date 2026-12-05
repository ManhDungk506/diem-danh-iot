from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime

class ClassBase(BaseModel):
    class_code: str
    class_name: str
    academic_year: str
    status: str = "active"

class ClassCreate(ClassBase):
    pass

class ClassResponse(ClassBase):
    id: int
    created_at: Optional[datetime] = None
    student_count: Optional[int] = 0

    model_config = ConfigDict(from_attributes=True)

class SubjectBase(BaseModel):
    subject_code: str
    subject_name: str
    description: Optional[str] = None

class SubjectCreate(SubjectBase):
    pass

class SubjectResponse(SubjectBase):
    id: int
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
