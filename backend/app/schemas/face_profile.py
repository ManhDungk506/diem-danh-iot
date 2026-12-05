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

    model_config = ConfigDict(from_attributes=True)

class FaceProfileStatus(BaseModel):
    student_id: int
    mssv: str
    has_profile: bool
    status: Optional[str] = None
    model_name: Optional[str] = None
    updated_at: Optional[datetime] = None
