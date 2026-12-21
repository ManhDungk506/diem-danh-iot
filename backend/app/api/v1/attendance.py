from collections import deque
from time import monotonic

from fastapi import APIRouter, Depends, Header, UploadFile, File, Form, HTTPException, Response
from app.api.deps import get_current_user
from app.api.v1.card_issues import reader_command, require_reader
from app.api.v1.camera_tests import test_command
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional

from app.db.database import get_db
from app.models.attendance import AttendanceRecord
from app.models.verification_log import VerificationLog
from app.schemas.attendance import (
    QRValidateRequest, QRValidateResponse, AttendanceVerifyRequest,
    AttendanceVerifyResponse, AttendanceRecordResponse, VerificationLogResponse,
    ESP32AttendanceResponse, ESP32StatusResponse
)
from app.services.attendance_service import AttendanceService
from app.services.session_service import open_now, local_now, check_owner
from app.models import AttendanceSession, User

router = APIRouter(prefix="/attendance", tags=["Attendance"])

# One paired reader, one Uvicorn worker. Status polling has a separate path.
_verify_times = deque(maxlen=6)
VERIFY_WINDOW_SECONDS = 10
MAX_CAMERA_BYTES = 1024 * 1024


def _limit_reader_verifications():
    now = monotonic()
    if len(_verify_times) == _verify_times.maxlen and now - _verify_times[0] < VERIFY_WINDOW_SECONDS:
        raise HTTPException(429, "Đầu đọc gửi ảnh quá nhanh. Vui lòng thử lại sau.")
    _verify_times.append(now)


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
def esp32_status(db: Session = Depends(get_db), reader: str = Depends(require_reader),
                 x_camera_test: str = Header("")):
    """Endpoint nhẹ để ESP32-S3 kiểm tra kết nối Wi-Fi/Server và lấy buổi học đang mở."""
    command = reader_command(db, reader)
    if not command and x_camera_test == "1":
        command = test_command(db, reader)
    active = db.query(AttendanceSession).filter(open_now(local_now())).order_by(AttendanceSession.id).all()
    active_session = active[0] if active else None
    if not active_session:
        return ESP32StatusResponse(
            online=True, **command,
            active_session_id=None,
            active_session_code=None,
            subject_name=None,
            message="Server OK - Chua co buoi hoc dang mo"
        )
    return ESP32StatusResponse(
        online=True, **command,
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
    device_code: Optional[str] = Form(None),
    request_id: Optional[str] = Form(None),
    reader: str = Depends(require_reader),
    db: Session = Depends(get_db)
):
    """
    Endpoint tối ưu cho ESP32-S3 (OV3660 + RC522):
    Nhận UID, MSSV (nếu có) và ảnh JPEG từ camera qua multipart/form-data.
    Nếu không truyền session_id, backend tự động lấy buổi học đang mở (active).
    """
    if device_code is not None and device_code != reader:
        raise HTTPException(403, "Mã thiết bị không khớp với đầu đọc.")
    if image.content_type != "image/jpeg":
        raise HTTPException(415, "Camera phải gửi ảnh JPEG.")
    image_bytes = await image.read(MAX_CAMERA_BYTES + 1)
    if len(image_bytes) > MAX_CAMERA_BYTES:
        raise HTTPException(413, "Ảnh điểm danh vượt quá 1 MiB.")
    if not image_bytes.startswith(b"\xff\xd8\xff"):
        raise HTTPException(400, "Dữ liệu ảnh JPEG không hợp lệ.")
    _limit_reader_verifications()
    service = AttendanceService(db)
    res = service.verify_esp32_attendance(
        raw_mssv=mssv,
        card_uid=card_uid,
        image_bytes=image_bytes,
        session_id=session_id,
        device_code=reader,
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

@router.get("/{record_id}/photo")
def get_attendance_photo(record_id: int, db: Session = Depends(get_db),
                         user: User = Depends(get_current_user)):
    record = db.get(AttendanceRecord, record_id)
    if not record:
        raise HTTPException(404, "Không tìm thấy bản ghi điểm danh.")
    check_owner(record.session, user)
    photo = record.attendance_photo
    if not photo:
        raise HTTPException(404, "Bản ghi này chưa có ảnh điểm danh.")
    return Response(content=photo, media_type="image/jpeg",
                    headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


def _records(db, user, session_id, student_id=None, limit=None):
    query = db.query(AttendanceRecord).options(
        joinedload(AttendanceRecord.student), joinedload(AttendanceRecord.device))
    if user.role != "admin":
        query = query.join(AttendanceRecord.session).filter(AttendanceSession.lecturer_id == user.id)
    if session_id is not None:
        query = query.filter(AttendanceRecord.session_id == session_id)
    if student_id is not None:
        query = query.filter(AttendanceRecord.student_id == student_id)
    records = query.order_by(AttendanceRecord.attendance_time.desc()).limit(limit).all()
    return [{
        "id": r.id,
        "session_id": r.session_id,
        "student_id": r.student_id,
        "mssv": r.student.mssv if r.student else None,
        "student_name": r.student.full_name if r.student else None,
        "attendance_time": r.attendance_time,
        "status": r.status,
        "has_photo": r.has_photo,
        "verification_method": r.verification_method,
        "verification_score": r.verification_score,
        "device_code": r.device.device_code if r.device else None
    } for r in records]


@router.get("", response_model=List[AttendanceRecordResponse])
def get_attendance_records(
    session_id: Optional[int] = None,
    student_id: Optional[int] = None,
    limit: int = 100,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    """Tra cứu lịch sử bản ghi điểm danh."""
    return _records(db, user, session_id, student_id, limit)

@router.get("/sessions/{session_id}", response_model=List[AttendanceRecordResponse])
def get_session_attendance(session_id: int, db: Session = Depends(get_db),
                           user: User = Depends(get_current_user)):
    """Lấy danh sách sinh viên đã điểm danh trong một buổi học."""
    return _records(db, user, session_id)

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
