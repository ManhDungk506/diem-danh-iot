from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field


class RfidCardResponse(BaseModel):
    id: int
    card_uid: str
    student_id: int
    mssv: Optional[str] = None
    student_name: Optional[str] = None
    class_name: Optional[str] = None
    status: str
    issued_at: Optional[datetime] = None
    locked_reason: Optional[str] = None
    revoked_reason: Optional[str] = None
    revoked_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class RfidCardActionRequest(BaseModel):
    reason: Optional[str] = None
    mark_lost: bool = False


class CardIssuanceJobCreate(BaseModel):
    student_id: int
    device_id: int
    action_type: str = Field("issue_new", description="issue_new hoặc reissue")
    expires_in_seconds: Optional[int] = Field(90, ge=20, le=300)


class CardIssuanceJobResponse(BaseModel):
    id: int
    job_code: str
    student_id: int
    mssv: str
    student_name: Optional[str] = None
    device_id: int
    device_code: Optional[str] = None
    device_name: Optional[str] = None
    action_type: str
    status: str
    card_uid: Optional[str] = None
    failure_code: Optional[str] = None
    failure_reason: Optional[str] = None
    expires_at: datetime
    completed_at: Optional[datetime] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)


class ESP32PendingJobResponse(BaseModel):
    has_job: bool
    job_code: Optional[str] = None
    action_type: Optional[str] = None
    student_id: Optional[int] = None
    mssv: Optional[str] = None
    student_name: Optional[str] = None
    expires_in_seconds: Optional[int] = None


class ESP32CheckCardRequest(BaseModel):
    device_code: str
    card_uid: str
    current_block_mssv: Optional[str] = None


class ESP32CheckCardResponse(BaseModel):
    allowed: bool
    error_code: Optional[str] = None
    message: str


class ESP32JobReportRequest(BaseModel):
    device_code: str
    request_id: Optional[str] = None
    success: bool
    card_uid: Optional[str] = None
    mssv_written: Optional[str] = None
    failure_code: Optional[str] = None
    failure_reason: Optional[str] = None


class RfidCardHistoryResponse(BaseModel):
    id: int
    card_id: Optional[int] = None
    card_uid: Optional[str] = None
    student_id: Optional[int] = None
    mssv: Optional[str] = None
    student_name: Optional[str] = None
    device_code: Optional[str] = None
    action: str
    performed_by_name: Optional[str] = None
    details: Optional[str] = None
    created_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True)
