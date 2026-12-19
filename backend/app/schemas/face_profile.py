from pydantic import BaseModel, ConfigDict
from typing import Optional
from datetime import datetime


class FaceProfileResponse(BaseModel):
    id: int
    student_id: int
    image_reference: str
    model_name: str
    model_version: str
    registration_status: str
    registered_by: Optional[int] = None
    created_at: Optional[datetime] = None
    reference_count: int = 1
    blur_score: Optional[float] = None
    brightness: Optional[float] = None

    model_config = ConfigDict(from_attributes=True)


class FaceReferenceImageItem(BaseModel):
    id: int
    student_id: int
    source_type: str
    sharpness: Optional[float] = None
    brightness: Optional[float] = None
    det_confidence: Optional[float] = None
    image_url: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class FacePreviewCheckResponse(BaseModel):
    quality_ok: bool
    face_ok: bool
    blur_score: float
    brightness: float
    width: int
    height: int
    num_faces: int
    det_confidence: Optional[float] = None
    issue_code: Optional[str] = None
    message: str


class FaceProfileStatus(BaseModel):
    student_id: int
    mssv: str
    has_profile: bool
    status: Optional[str] = None
    model_name: Optional[str] = None
    reference_count: int = 0
    updated_at: Optional[datetime] = None
