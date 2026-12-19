from pydantic import BaseModel, ConfigDict, Field
from typing import Optional, List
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
    credits: int | None = Field(None, ge=0, le=30)
    status: str = "active"

class SubjectCreate(SubjectBase):
    pass

class SubjectResponse(SubjectBase):
    id: int
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class CourseBase(BaseModel):
    course_code: str
    course_name: str
    subject_id: int
    class_id: Optional[int] = None
    lecturer_id: Optional[int] = None
    semester: str = "HK1 2026-2027"
    status: str = "active"

class CourseCreate(CourseBase):
    pass

class CourseResponse(CourseBase):
    id: int
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    class_code: Optional[str] = None
    class_name: Optional[str] = None
    lecturer_name: Optional[str] = None
    enrolled_count: int = 0
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

class CourseEnrollRequest(BaseModel):
    student_ids: List[int]
