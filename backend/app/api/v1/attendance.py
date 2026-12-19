import json
import os
from datetime import datetime, date
from fastapi import APIRouter, Depends, Header, HTTPException, Query, UploadFile, File, Form
from starlette.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from typing import List, Optional

from app.api.deps import check_session_access, require_staff, scoped_sessions, verify_device_access
from app.services.debug_capture_service import DebugCaptureService
from app.db.database import get_db
from app.models.attendance import AttendanceRecord
from app.models.attendance_session import AttendanceSession
from app.models.user import User
from app.models.idempotency_record import ApiIdempotencyRecord
from app.models.verification_log import VerificationLog
from app.schemas.attendance import (
    AttendanceRecordResponse, AttendanceVerifyResponse, VerificationLogResponse,
    ESP32AttendanceResponse, ESP32StatusResponse, ESP32PrecheckRequest, ESP32PrecheckResponse
)
from app.services.attendance_service import AttendanceService
from app.services.rfid_service import RfidService

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.get("/esp32/status", response_model=ESP32StatusResponse)
def esp32_status(
    device_code: Optional[str] = Query("DEV_ESP32_S3"),
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """Endpoint nhẹ để ESP32-S3 kiểm tra kết nối Wi-Fi/Server, buổi học đang gắn và lệnh cấp thẻ chờ xử lý."""
    dev = verify_device_access(db, device_code, x_device_key, require_registered=True)
    if dev:
        dev.status = "online"
        dev.last_seen_at = datetime.now()
        db.commit()

    pending_job = RfidService(db).get_pending_job_for_device(dev)

    service = AttendanceService(db)
    session, err_code, err_msg = service.resolve_session_for_device(None, device_code)
    if not session:
        return ESP32StatusResponse(
            online=True,
            active_session_id=None,
            active_session_code=None,
            subject_name=None,
            class_name=None,
            message=err_msg or "Server OK - Chua co buoi hoc hop le cho thiet bi",
            pending_issuance_job=pending_job,
        )
    return ESP32StatusResponse(
        online=True,
        active_session_id=session.id,
        active_session_code=session.session_code,
        subject_name=session.subject.subject_name if session.subject else None,
        class_name=session.class_obj.class_name if session.class_obj else None,
        message="Server OK - San sang diem danh",
        pending_issuance_job=pending_job,
    )


@router.post("/esp32/precheck", response_model=ESP32PrecheckResponse)
def esp32_precheck(
    payload: ESP32PrecheckRequest,
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """Kiểm tra thẻ RFID (UID + MSSV), sinh viên, học phần và phiên điểm danh trước khi chụp ảnh khuôn mặt."""
    service = AttendanceService(db)
    return service.precheck_esp32_attendance(
        raw_mssv=payload.mssv,
        card_uid=payload.card_uid,
        session_id=payload.session_id,
        device_code=payload.device_code,
        x_device_key=x_device_key,
    )


@router.post("/esp32/verify", response_model=ESP32AttendanceResponse)
async def verify_esp32_attendance(
    mssv: str = Form(...),
    image: UploadFile = File(...),
    session_id: Optional[int] = Form(None),
    device_code: str = Form("DEV_ESP32_S3"),
    request_id: Optional[str] = Form(None, max_length=80),
    card_uid: Optional[str] = Form(None),
    transaction_id: Optional[str] = Form(None, max_length=100),
    attempt: Optional[int] = Form(None, ge=1, le=3),
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """
    Endpoint tối ưu cho ESP32-S3 (OV3660 + RC522):
    Nhận multipart/form-data gồm MSSV (+ card_uid, transaction_id, attempt nếu có) và file ảnh JPEG từ camera.
    """
    if image.size is not None and image.size > 2 * 1024 * 1024:
        raise HTTPException(413, detail="Ảnh JPEG vượt quá 2 MB.")
    image_bytes = await image.read(2 * 1024 * 1024 + 1)
    if len(image_bytes) > 2 * 1024 * 1024:
        raise HTTPException(413, detail="Ảnh JPEG vượt quá 2 MB.")
    service = AttendanceService(db)
    res = await run_in_threadpool(
        service.verify_esp32_attendance,
        raw_mssv=mssv,
        image_bytes=image_bytes,
        session_id=session_id,
        device_code=device_code,
        request_id=request_id,
        card_uid=card_uid,
        x_device_key=x_device_key,
        transaction_id=transaction_id,
        attempt=attempt,
    )
    return _verification_response(res)


@router.get("/esp32/verify-result/{request_id}", response_model=ESP32AttendanceResponse)
def get_esp32_verify_result(
    request_id: str,
    device_code: str = Query("DEV_ESP32_S3"),
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    device = verify_device_access(db, device_code, x_device_key, require_registered=True)
    cached = db.query(ApiIdempotencyRecord).filter(
        ApiIdempotencyRecord.request_id == request_id,
        ApiIdempotencyRecord.endpoint == f"verify:RFID_AND_FACE_AI:{device.device_code}",
        ApiIdempotencyRecord.device_code == device.device_code,
        ApiIdempotencyRecord.expires_at > datetime.now(),
    ).first()
    if not cached:
        raise HTTPException(404, detail="Chưa có kết quả xác nhận cho yêu cầu này.")
    response = AttendanceVerifyResponse.model_validate_json(cached.response_json)
    response.replayed = True
    return _verification_response(response)


def _verification_response(res):
    esp_status = AttendanceService.map_result_code_to_esp32_status(res.result_code, res.attendance_status)
    message = res.failure_reason if not res.success else (res.failure_reason or "Diem danh thanh cong")
    return ESP32AttendanceResponse(
        success=res.success,
        status=esp_status,
        result_code=res.result_code,
        attendance_status=res.attendance_status,
        mssv=res.mssv,
        student_name=res.student_name,
        class_name=res.class_name,
        subject_name=res.subject_name,
        session_code=res.session_code,
        card_uid=res.card_uid,
        request_id=res.request_id,
        replayed=res.replayed,
        score=res.verification_score,
        message=message,
        remaining_attempts=res.remaining_attempts,
        processing_time_ms=res.processing_time_ms,
        retryable=res.retryable,
        quality_issue=res.quality_issue,
        blur_score=res.blur_score,
        brightness=res.brightness,
        num_faces=res.num_faces,
    )


@router.get("", response_model=List[AttendanceRecordResponse])
def get_attendance_records(
    session_id: Optional[int] = None,
    student_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    class_id: Optional[int] = None,
    course_id: Optional[int] = None,
    attendance_date: Optional[date] = Query(None, description="Lọc theo ngày (YYYY-MM-DD)"),
    status: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    limit: int = Query(200, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Tra cứu lịch sử bản ghi điểm danh với đầy đủ bộ lọc môn, lớp, học phần, ngày, buổi học."""
    query = db.query(AttendanceRecord).join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
    query = scoped_sessions(query, current_user)
    if session_id:
        query = query.filter(AttendanceRecord.session_id == session_id)
    if student_id:
        query = query.filter(AttendanceRecord.student_id == student_id)
    if subject_id:
        query = query.filter(AttendanceSession.subject_id == subject_id)
    if class_id:
        query = query.filter(AttendanceSession.class_id == class_id)
    if course_id:
        query = query.filter(AttendanceSession.course_id == course_id)
    if date_from:
        query = query.filter(AttendanceSession.start_time >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        query = query.filter(AttendanceSession.start_time <= datetime.combine(date_to, datetime.max.time()))
    if attendance_date:
        day_start = datetime.combine(attendance_date, datetime.min.time())
        day_end = datetime.combine(attendance_date, datetime.max.time())
        query = query.filter(
            AttendanceRecord.attendance_time >= day_start,
            AttendanceRecord.attendance_time <= day_end,
        )
    if status:
        query = query.filter(AttendanceRecord.status == status)

    records = query.order_by(AttendanceRecord.attendance_time.desc()).limit(limit).all()
    result = []
    for r in records:
        result.append({
            "id": r.id,
            "session_id": r.session_id,
            "session_code": r.session.session_code if r.session else None,
            "subject_name": r.session.subject.subject_name if (r.session and r.session.subject) else None,
            "class_code": r.session.student_class.class_code if (r.session and r.session.student_class) else None,
            "student_id": r.student_id,
            "mssv": r.student.mssv if r.student else None,
            "student_name": r.student.full_name if r.student else None,
            "attendance_time": r.attendance_time,
            "status": r.status,
            "verification_method": r.verification_method,
            "verification_score": r.verification_score,
            "device_code": r.device.device_code if r.device else None,
        })
    return result


@router.get("/sessions/{session_id}", response_model=List[AttendanceRecordResponse])
def get_session_attendance(session_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_staff)):
    """Lấy danh sách sinh viên đã điểm danh trong một buổi học."""
    check_session_access(db, current_user, session_id)
    records = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session_id).all()
    result = []
    for r in records:
        result.append({
            "id": r.id,
            "session_id": r.session_id,
            "session_code": r.session.session_code if r.session else None,
            "subject_name": r.session.subject.subject_name if (r.session and r.session.subject) else None,
            "class_code": r.session.student_class.class_code if (r.session and r.session.student_class) else None,
            "student_id": r.student_id,
            "mssv": r.student.mssv if r.student else None,
            "student_name": r.student.full_name if r.student else None,
            "attendance_time": r.attendance_time,
            "status": r.status,
            "verification_method": r.verification_method,
            "verification_score": r.verification_score,
            "device_code": r.device.device_code if r.device else None,
        })
    return result


@router.get("/logs", response_model=List[VerificationLogResponse])
def get_verification_logs(
    session_id: Optional[int] = None,
    transaction_id: Optional[str] = None,
    result_code: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Tra cứu nhật ký mọi lượt quét & xác minh AI kèm thông số phân tích và liên kết transaction_id."""
    query = db.query(VerificationLog)
    if current_user.role == "lecturer":
        allowed = scoped_sessions(db.query(AttendanceSession.id), current_user)
        query = query.filter(VerificationLog.session_id.in_(allowed))
    if session_id:
        query = query.filter(VerificationLog.session_id == session_id)
    if transaction_id:
        query = query.filter(VerificationLog.transaction_id == transaction_id)
    if result_code:
        query = query.filter(VerificationLog.result_code == result_code)

    logs = query.order_by(VerificationLog.created_at.desc(), VerificationLog.id.desc()).limit(limit).all()
    dbg = DebugCaptureService()
    result = []
    for l in logs:
        dev_code = l.device.device_code if l.device else None
        has_ref = bool(
            l.student
            and l.student.face_profile
            and l.student.face_profile.image_reference
            and os.path.isfile(l.student.face_profile.image_reference)
        )
        analysis = None
        if l.analysis_json:
            try:
                analysis = json.loads(l.analysis_json)
            except Exception:
                analysis = None

        # Gắn URL ảnh debug nếu vẫn còn trong thời hạn lưu 24h trên máy chủ
        if analysis is not None:
            if has_ref and l.student_id:
                analysis["reference_image_url"] = f"/api/v1/students/{l.student_id}/face-profile/image"
            else:
                analysis["reference_image_url"] = None
            if l.capture_id and dev_code:
                orig_exists = dbg.get_capture_image_path(dev_code, l.capture_id, kind="original") is not None
                ann_exists = dbg.get_capture_image_path(dev_code, l.capture_id, kind="annotated") is not None
                al_exists = dbg.get_capture_image_path(dev_code, l.capture_id, kind="aligned") is not None
                analysis["original_image_url"] = (
                    f"/api/v1/devices/{dev_code}/debug-captures/{l.capture_id}/image?kind=original"
                    if orig_exists
                    else None
                )
                analysis["annotated_image_url"] = (
                    f"/api/v1/devices/{dev_code}/debug-captures/{l.capture_id}/image?kind=annotated"
                    if ann_exists
                    else None
                )
                analysis["aligned_image_url"] = (
                    f"/api/v1/devices/{dev_code}/debug-captures/{l.capture_id}/image?kind=aligned"
                    if al_exists
                    else None
                )

        result.append({
            "id": l.id,
            "session_id": l.session_id,
            "session_code": l.session.session_code if l.session else None,
            "subject_name": l.session.subject.subject_name if (l.session and l.session.subject) else None,
            "student_id": l.student_id,
            "mssv": l.student.mssv if l.student else "N/A",
            "student_name": l.student.full_name if l.student else "Chưa xác định",
            "device_code": dev_code,
            "request_id": l.request_id,
            "transaction_id": l.transaction_id,
            "attempt_number": l.attempt_number,
            "capture_id": l.capture_id,
            "result_code": l.result_code,
            "verification_score": l.verification_score,
            "processing_time_ms": l.processing_time_ms,
            "failure_reason": l.failure_reason,
            "has_reference_image": has_ref,
            "analysis": analysis,
            "created_at": l.created_at,
        })
    return result
