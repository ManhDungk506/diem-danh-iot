from datetime import datetime, date
from fastapi import APIRouter, Depends, Query, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db.database import get_db
from app.models.attendance import AttendanceRecord
from app.models.attendance_session import AttendanceSession
from app.models.verification_log import VerificationLog
from app.schemas.attendance import (
    QRValidateRequest, QRValidateResponse, AttendanceVerifyRequest,
    AttendanceVerifyResponse, AttendanceRecordResponse, VerificationLogResponse,
    ESP32AttendanceResponse, ESP32StatusResponse
)
from app.services.attendance_service import AttendanceService

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.post("/qr/validate", response_model=QRValidateResponse)
def validate_qr(request: QRValidateRequest, db: Session = Depends(get_db)):
    """Bước 1: Nhận chuỗi MSSV, chuẩn hóa, kiểm tra sự tồn tại và điều kiện tham gia buổi học."""
    service = AttendanceService(db)
    return service.validate_qr_for_session(request.mssv, request.session_id)


@router.post("/verify", response_model=AttendanceVerifyResponse)
def verify_attendance(request: AttendanceVerifyRequest, db: Session = Depends(get_db)):
    """Xác minh khuôn mặt từ webcam Web Frontend và ghi điểm danh trong Transaction an toàn."""
    service = AttendanceService(db)
    return service.verify_attendance(request)


@router.get("/esp32/status", response_model=ESP32StatusResponse)
def esp32_status(
    device_code: Optional[str] = Query("DEV_ESP32_S3"),
    db: Session = Depends(get_db),
):
    """Endpoint nhẹ để ESP32-S3 kiểm tra kết nối Wi-Fi/Server và buổi học được gắn cho thiết bị."""
    service = AttendanceService(db)
    session, err_code, err_msg = service.resolve_session_for_device(None, device_code)
    if not session:
        return ESP32StatusResponse(
            online=True,
            active_session_id=None,
            active_session_code=None,
            subject_name=None,
            message=err_msg or "Server OK - Chua co buoi hoc hop le cho thiet bi",
        )
    return ESP32StatusResponse(
        online=True,
        active_session_id=session.id,
        active_session_code=session.session_code,
        subject_name=session.subject.subject_name if session.subject else None,
        message="Server OK - San sang diem danh",
    )


@router.post("/esp32/verify", response_model=ESP32AttendanceResponse)
async def verify_esp32_attendance(
    mssv: str = Form(...),
    image: UploadFile = File(...),
    session_id: Optional[int] = Form(None),
    device_code: str = Form("DEV_ESP32_S3"),
    request_id: Optional[str] = Form(None),
    db: Session = Depends(get_db),
):
    """
    Endpoint tối ưu cho ESP32-S3 (OV3660 + RC522):
    Nhận multipart/form-data gồm MSSV đọc từ thẻ và file ảnh JPEG từ camera.
    Nếu không truyền session_id, hệ thống chỉ chọn buổi học gắn cứng cho device_code
    hoặc khi có duy nhất 1 buổi đang active (trả AMBIGUOUS_SESSION nếu có >= 2 buổi mở).
    """
    image_bytes = await image.read()
    service = AttendanceService(db)
    res = service.verify_esp32_attendance(
        raw_mssv=mssv,
        image_bytes=image_bytes,
        session_id=session_id,
        device_code=device_code,
        request_id=request_id,
    )
    esp_status = AttendanceService.map_result_code_to_esp32_status(res.result_code)
    message = res.failure_reason if not res.success else (res.failure_reason or "Diem danh thanh cong")
    return ESP32AttendanceResponse(
        success=res.success,
        status=esp_status,
        result_code=res.result_code,
        mssv=res.mssv,
        student_name=res.student_name,
        session_code=res.session_code,
        score=res.verification_score,
        message=message,
        remaining_attempts=res.remaining_attempts,
        processing_time_ms=res.processing_time_ms,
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
    limit: int = 200,
    db: Session = Depends(get_db),
):
    """Tra cứu lịch sử bản ghi điểm danh với đầy đủ bộ lọc môn, lớp, học phần, ngày, buổi học."""
    query = db.query(AttendanceRecord).join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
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
def get_session_attendance(session_id: int, db: Session = Depends(get_db)):
    """Lấy danh sách sinh viên đã điểm danh trong một buổi học."""
    records = db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session_id).all()
    result = []
    for r in records:
        result.append({
            "id": r.id,
            "session_id": r.session_id,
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
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """Tra cứu nhật ký mọi lượt quét & xác minh AI."""
    query = db.query(VerificationLog)
    if session_id:
        query = query.filter(VerificationLog.session_id == session_id)

    logs = query.order_by(VerificationLog.created_at.desc()).limit(limit).all()
    result = []
    for l in logs:
        result.append({
            "id": l.id,
            "session_id": l.session_id,
            "student_id": l.student_id,
            "mssv": l.student.mssv if l.student else "N/A",
            "student_name": l.student.full_name if l.student else "Chưa xác định",
            "request_id": l.request_id,
            "result_code": l.result_code,
            "verification_score": l.verification_score,
            "processing_time_ms": l.processing_time_ms,
            "failure_reason": l.failure_reason,
            "created_at": l.created_at,
        })
    return result
