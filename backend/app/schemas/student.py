import re
from typing import Annotated
from pydantic import BaseModel, EmailStr, ConfigDict, BeforeValidator, StringConstraints
from typing import Optional
from datetime import datetime

class FaceProfileSummary(BaseModel):
    id: int
    model_name: str
    model_version: str
    registration_status: str
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)

def normalize_uid(value):
    if value is not None and not isinstance(value, str):
        raise ValueError("UID phải là chuỗi ký tự.")
    if not value or not value.strip():
        return None
    uid = re.sub(r"[ :\-]", "", value).upper()
    if not re.fullmatch(r"(?:[0-9A-F]{8}|[0-9A-F]{14}|[0-9A-F]{20})", uid):
        raise ValueError("UID phải gồm 8, 14 hoặc 20 ký tự hệ thập lục phân.")
    return uid


CardUID = Annotated[Optional[str], BeforeValidator(normalize_uid)]
StudentCode = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_-]{4,20}$")]
StudentName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class StudentBase(BaseModel):
    mssv: str
    card_uid: CardUID = None
    full_name: str
    email: EmailStr
    class_id: Optional[int] = None
    status: str = "active"

class StudentCreate(StudentBase):
    mssv: StudentCode
    full_name: StudentName

class StudentUpdate(BaseModel):
    mssv: Optional[StudentCode] = None
    card_uid: CardUID = None
    full_name: Optional[StudentName] = None
    email: Optional[EmailStr] = None
    class_id: Optional[int] = None
    status: Optional[str] = None

class StudentResponse(StudentBase):
    id: int
    created_at: Optional[datetime] = None
    has_face_registered: bool = False
    class_code: Optional[str] = None
    class_name: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)

class StudentDetailResponse(StudentResponse):
    face_profile: Optional[FaceProfileSummary] = None

    model_config = ConfigDict(from_attributes=True)
