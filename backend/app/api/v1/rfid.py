from typing import List, Optional
from fastapi import APIRouter, Depends, Header, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin, require_staff, verify_device_access
from app.db.database import get_db
from app.models.user import User
from app.schemas.rfid import (
    CardIssuanceJobCreate,
    CardIssuanceJobResponse,
    ESP32CheckCardRequest,
    ESP32CheckCardResponse,
    ESP32JobReportRequest,
    ESP32PendingJobResponse,
    RfidCardActionRequest,
    RfidCardHistoryResponse,
    RfidCardResponse,
)
from app.services.rfid_service import RfidService

router = APIRouter(prefix="/rfid", tags=["RFID Cards & Issuance"])


@router.get("/cards", response_model=List[RfidCardResponse])
def list_rfid_cards(
    student_id: Optional[int] = None,
    status: Optional[str] = None,
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).list_cards(student_id=student_id, status=status, search=search)


@router.get("/cards/by-uid/{card_uid}", response_model=RfidCardResponse)
def inspect_card_by_uid(
    card_uid: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).get_card_by_uid(card_uid)


@router.get("/students/{student_id}/cards", response_model=List[RfidCardResponse])
def get_student_cards(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).list_cards(student_id=student_id)


@router.post("/cards/{card_id}/lock", response_model=RfidCardResponse)
def lock_rfid_card(
    card_id: int,
    payload: RfidCardActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).lock_card(card_id, payload.reason, current_user)


@router.post("/cards/{card_id}/unlock", response_model=RfidCardResponse)
def unlock_rfid_card(
    card_id: int,
    payload: RfidCardActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).unlock_card(card_id, payload.reason, current_user)


@router.post("/cards/{card_id}/revoke", response_model=RfidCardResponse)
def revoke_rfid_card(
    card_id: int,
    payload: RfidCardActionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).revoke_card(card_id, payload.reason, payload.mark_lost, current_user)


@router.get("/history", response_model=List[RfidCardHistoryResponse])
def list_rfid_history(
    student_id: Optional[int] = None,
    card_uid: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).list_history(student_id=student_id, card_uid=card_uid, limit=limit)


@router.post("/jobs", response_model=CardIssuanceJobResponse)
def create_card_issuance_job(
    payload: CardIssuanceJobCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).create_issuance_job(
        student_id=payload.student_id,
        device_id=payload.device_id,
        action_type=payload.action_type,
        expires_in_seconds=payload.expires_in_seconds,
        requested_by=current_user,
    )


@router.get("/jobs", response_model=List[CardIssuanceJobResponse])
def list_card_issuance_jobs(
    device_id: Optional[int] = None,
    limit: int = Query(30, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).list_jobs(limit=limit, device_id=device_id)


@router.get("/jobs/{job_code}", response_model=CardIssuanceJobResponse)
def get_card_issuance_job(
    job_code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).get_job(job_code)


@router.post("/jobs/{job_code}/cancel", response_model=CardIssuanceJobResponse)
def cancel_card_issuance_job(
    job_code: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    return RfidService(db).cancel_job(job_code, current_user)


# ------------------------------------------------------------------
# Endpoints dành cho ESP32-S3 (Poll lệnh cấp thẻ & báo kết quả)
# ------------------------------------------------------------------
@router.get("/esp32/pending-job", response_model=ESP32PendingJobResponse)
def esp32_get_pending_job(
    device_code: str = Query("DEV_ESP32_S3"),
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    device = verify_device_access(db, device_code, x_device_key, require_registered=True)
    return RfidService(db).get_pending_job_for_device(device)


@router.post("/esp32/jobs/{job_code}/claim", response_model=CardIssuanceJobResponse)
def esp32_claim_job(
    job_code: str,
    device_code: str = Query("DEV_ESP32_S3"),
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    device = verify_device_access(db, device_code, x_device_key, require_registered=True)
    return RfidService(db).claim_job_for_device(job_code, device)


@router.post("/esp32/jobs/{job_code}/check-card", response_model=ESP32CheckCardResponse)
def esp32_check_card(
    job_code: str,
    payload: ESP32CheckCardRequest,
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    device = verify_device_access(db, payload.device_code, x_device_key, require_registered=True)
    return RfidService(db).check_card_before_write(
        job_code=job_code,
        device=device,
        raw_card_uid=payload.card_uid,
        current_block_mssv=payload.current_block_mssv,
    )


@router.post("/esp32/jobs/{job_code}/report", response_model=CardIssuanceJobResponse)
def esp32_report_job_result(
    job_code: str,
    payload: ESP32JobReportRequest,
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    device = verify_device_access(db, payload.device_code, x_device_key, require_registered=True)
    return RfidService(db).report_job_result(
        job_code=job_code,
        device=device,
        success=payload.success,
        raw_card_uid=payload.card_uid,
        mssv_written=payload.mssv_written,
        failure_code=payload.failure_code,
        failure_reason=payload.failure_reason,
        request_id=payload.request_id,
    )
