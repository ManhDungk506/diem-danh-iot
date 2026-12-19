from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile, File, Form
from sqlalchemy.orm import Session
from typing import List, Optional
from datetime import date

from app.db.database import get_db
from app.models.attendance import AttendanceRecord
from app.models.verification_log import VerificationLog
from app.schemas.attendance import (
    QRValidateRequest, QRValidateResponse, AttendanceVerifyRequest,
    AttendanceVerifyResponse, AttendanceRecordResponse, VerificationLogResponse,
    ESP32AttendanceResponse, ESP32StatusResponse
)
from app.services.attendance_service import AttendanceService
from app.services.session_service import open_now, local_now
from app.models import AttendanceSession

router = APIRouter(prefix="/attendance", tags=["Attendance"])

@router.post("/qr/validate", response_model=QRValidateResponse)
def validate_qr(request: QRValidateRequest, db: Session = Depends(get_db)):
    """
    Bước 1 trong quy trình: Nhận chuỗi MSSV quét được từ QR thẻ sinh viên,
    chuẩn hóa, kiểm tra sự tồn tại trong database và điều kiện tham gia buổi học.
    """
    service = AttendanceService(db)
    result = service.validate_qr_for_session(request.mssv, request.session_id)
    return result

@router.post("/verify", response_model=AttendanceVerifyResponse)
def verify_attendance(request: AttendanceVerifyRequest, db: Session = Depends(get_db)):
    """
    Bước 2 & 3: Nhận ảnh chụp khuôn mặt trực tiếp từ webcam và MSSV.
    AI (YuNet + SFace) trích xuất đặc trưng và so khớp với ảnh tham chiếu trong DB.
    Backend đưa ra quyết định cuối cùng và ghi điểm danh trong Transaction an toàn.
    """
    service = AttendanceService(db)
    response = service.verify_attendance(request)
    return response

@router.get("/esp32/status", response_model=ESP32StatusResponse)
def esp32_status(db: Session = Depends(get_db)):
    """Endpoint nhẹ để ESP32-S3 kiểm tra kết nối Wi-Fi/Server và lấy buổi học đang mở."""
    active = db.query(AttendanceSession).filter(open_now(local_now())).order_by(AttendanceSession.id).all()
    active_session = active[0] if active else None
    if not active_session:
        return ESP32StatusResponse(
            online=True,
            active_session_id=None,
            active_session_code=None,
            subject_name=None,
            message="Server OK - Chua co buoi hoc dang mo"
        )
    return ESP32StatusResponse(
        online=True,
        active_count=len(active),
        class_code=active_session.class_obj.class_code if active_session.class_obj else None,
        class_name=active_session.class_obj.class_name if active_session.class_obj else None,
        active_session_id=active_session.id,
        active_session_code=active_session.session_code,
        subject_name=active_session.subject.subject_name if active_session.subject else None,
        message="Server OK - San sang diem danh"
    )

@router.post("/esp32/verify", response_model=ESP32AttendanceResponse)
async def verify_esp32_attendance(
    mssv: str = Form(""),
    card_uid: str = Form(""),
    image: UploadFile = File(...),
    session_id: Optional[int] = Form(None),
    device_code: str = Form("DEV_ESP32_S3"),
    request_id: Optional[str] = Form(None),
    db: Session = Depends(get_db)
):
    """
    Endpoint tối ưu cho ESP32-S3 (OV3660 + RC522):
    Nhận UID, MSSV (nếu có) và ảnh JPEG từ camera qua multipart/form-data.
    Nếu không truyền session_id, backend tự động lấy buổi học đang mở (active).
    """
    image_bytes = await image.read()
    service = AttendanceService(db)
    res = service.verify_esp32_attendance(
        raw_mssv=mssv,
        card_uid=card_uid,
        image_bytes=image_bytes,
        session_id=session_id,
        device_code=device_code,
        request_id=request_id
    )
    esp_status = AttendanceService.map_result_code_to_esp32_status(res.result_code)
    message = res.failure_reason if not res.success else "Diem danh thanh cong"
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
        processing_time_ms=res.processing_time_ms
    )

@router.get("", response_model=List[AttendanceRecordResponse])
def get_attendance_records(
    session_id: Optional[int] = None,
    student_id: Optional[int] = None,
    limit: int = 100,
    db: Session = Depends(get_db)
):
    """Tra cứu lịch sử bản ghi điểm danh."""
    query = db.query(AttendanceRecord)
    if session_id:
        query = query.filter(AttendanceRecord.session_id == session_id)
    if student_id:
        query = query.filter(AttendanceRecord.student_id == student_id)
        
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
            "device_code": r.device.device_code if r.device else None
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
            "device_code": r.device.device_code if r.device else None
        })
    return result

@router.get("/logs", response_model=List[VerificationLogResponse])
def get_verification_logs(
    session_id: Optional[int] = None,
    limit: int = 50,
    db: Session = Depends(get_db)
):
    """Tra cứu nhật ký mọi lượt quét & xác minh AI (đo lường độ trễ và nguyên nhân lỗi)."""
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
            "created_at": l.created_at
        })
    return result
