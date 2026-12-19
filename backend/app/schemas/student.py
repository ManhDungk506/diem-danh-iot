from pydantic import BaseModel, EmailStr, ConfigDict
from typing import Optional, List
from datetime import datetime
from app.schemas.face_profile import FaceReferenceImageItem


class FaceProfileSummary(BaseModel):
    id: int
    model_name: str
    model_version: str
    registration_status: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class EnrolledCourseSummary(BaseModel):
    enrollment_id: int
    course_id: Optional[int] = None
    course_code: Optional[str] = None
    course_name: Optional[str] = None
    subject_code: Optional[str] = None
    subject_name: Optional[str] = None
    semester: Optional[str] = None


class StudentBase(BaseModel):
    mssv: str
    full_name: str
    email: EmailStr
    class_id: Optional[int] = None
    status: str = "active"


class StudentCreate(StudentBase):
    pass


class StudentUpdate(BaseModel):
    full_name: Optional[str] = None
    email: Optional[EmailStr] = None
    class_id: Optional[int] = None
    status: Optional[str] = None


class StudentResponse(StudentBase):
    id: int
    created_at: Optional[datetime] = None
    has_face_registered: bool = False
    face_reference_count: int = 0
    class_code: Optional[str] = None
    class_name: Optional[str] = None
    active_card_uid: Optional[str] = None
    active_card_status: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)


class StudentDetailResponse(StudentResponse):
    face_profile: Optional[FaceProfileSummary] = None
    reference_images: List[FaceReferenceImageItem] = []
    enrolled_courses: List[EnrolledCourseSummary] = []

    model_config = ConfigDict(from_attributes=True)
