import csv
import io
from datetime import datetime, date
from fastapi import APIRouter, Depends, HTTPException, Response, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.api.deps import check_session_access, require_admin, require_staff, scoped_sessions
from app.api.v1.administration import audit
from app.core.config import settings
from app.db.database import get_db
from app.models.attendance import AttendanceRecord
from app.models.attendance_session import AttendanceSession
from app.models.user import User
from app.schemas.device import AttendanceSummaryReport
from app.services.debug_capture_service import DebugCaptureService
from app.services.device_service import ReportService
from app.services.session_service import SessionService
from pydantic import BaseModel, Field

router = APIRouter(prefix="/reports", tags=["Reports"])


def csv_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")) and value != "-":
        return "'" + value
    return value


@router.get("/attendance-summary", response_model=AttendanceSummaryReport)
def get_summary_report(db: Session = Depends(get_db), current_user: User = Depends(require_staff)):
    """Lấy dữ liệu tổng hợp phục vụ màn hình Dashboard."""
    service = ReportService(db)
    return service.get_attendance_summary(current_user)


class SystemAiConfigUpdate(BaseModel):
    esp32_blur_threshold: Optional[float] = Field(None, ge=5.0, le=60.0)
    ai_diagnostic_mode: Optional[bool] = None
    debug_esp32_capture: Optional[bool] = None
    registration_blur_threshold: float | None = Field(None, ge=1, le=300)
    min_brightness: float | None = Field(None, ge=0, lt=255)
    max_brightness: float | None = Field(None, gt=0, le=255)
    yunet_confidence: float | None = Field(None, gt=0, le=1)
    sface_threshold: float | None = Field(None, gt=0, le=1)
    max_verification_attempts: int | None = Field(None, ge=1, le=10)
    retention_hours: int | None = Field(None, ge=1, le=72)
    max_captures: int | None = Field(None, ge=3, le=100)


@router.get("/system-config")
def get_system_config(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Trả về thông số AI, ngưỡng OV3660, chế độ AI Diagnostic, chống gian lận và database thực tế từ Backend."""
    import os
    from sqlalchemy import text

    fk_enabled = False
    try:
        if db.bind and db.bind.dialect.name == "sqlite":
            fk_enabled = bool(db.execute(text("PRAGMA foreign_keys")).scalar())
        else:
            fk_enabled = True
    except Exception:
        fk_enabled = False

    runtime_cfg = DebugCaptureService().get_config()

    return {
        "ai": {
            "detector_model": "YuNet (face_detection_yunet_2023mar)",
            "recognizer_model": "SFace (face_recognition_sface_2021dec)",
            "face_match_threshold": runtime_cfg["sface_threshold"],
            "face_uncertain_lower": settings.FACE_UNCERTAIN_LOWER,
            "face_detection_confidence": runtime_cfg["yunet_confidence"],
            "blur_threshold": runtime_cfg["registration_blur_threshold"],
            "esp32_blur_threshold": runtime_cfg["esp32_blur_threshold"],
            "ai_diagnostic_mode": runtime_cfg["ai_diagnostic_mode"],
            "debug_esp32_capture": runtime_cfg["enabled"],
            "min_brightness": runtime_cfg["min_brightness"],
            "max_brightness": runtime_cfg["max_brightness"],
            "retention_hours": runtime_cfg["retention_hours"],
            "max_captures": runtime_cfg["max_captures"],
            "detector_exists": os.path.exists(settings.FACE_DETECTOR_MODEL),
            "recognizer_exists": os.path.exists(settings.FACE_RECOGNIZER_MODEL),
        },
        "security": {
            "max_verification_attempts": runtime_cfg["max_verification_attempts"],
            "lockout_duration_seconds": settings.LOCKOUT_DURATION_SECONDS,
            "require_device_auth": settings.REQUIRE_DEVICE_AUTH,
            "card_issuance_ttl_seconds": settings.CARD_ISSUANCE_TTL_SECONDS,
            "device_online_timeout_seconds": settings.DEVICE_ONLINE_TIMEOUT_SECONDS,
            "idempotency_ttl_hours": settings.IDEMPOTENCY_TTL_HOURS,
        },
        "database": {
            "dialect": db.bind.dialect.name if db.bind else "unknown",
            "foreign_keys_enabled": fk_enabled,
        },
    }


@router.patch("/system-config")
def update_system_config(
    payload: SystemAiConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Cho phép Admin hiệu chỉnh ngưỡng độ nét riêng cho OV3660 và bật/tắt AI Diagnostic (không hạ ngưỡng SFace 0.48)."""
    service = DebugCaptureService()
    before = service.get_config()
    parameters = payload.model_dump(include={
        "registration_blur_threshold", "min_brightness", "max_brightness",
        "yunet_confidence", "sface_threshold", "max_verification_attempts",
    }, exclude_none=True)
    next_parameters = before | parameters
    if next_parameters["min_brightness"] >= next_parameters["max_brightness"]:
        raise HTTPException(422, detail="Độ sáng tối đa phải lớn hơn độ sáng tối thiểu.")
    if next_parameters["sface_threshold"] < settings.FACE_UNCERTAIN_LOWER:
        raise HTTPException(422, detail="Ngưỡng SFace phải bằng hoặc cao hơn ngưỡng nghi vấn.")
    after = service.update_config(
        ai_parameters=parameters,
        retention_hours=payload.retention_hours,
        max_captures=payload.max_captures,
        enabled=payload.debug_esp32_capture,
        esp32_blur_threshold=payload.esp32_blur_threshold,
        ai_diagnostic_mode=payload.ai_diagnostic_mode,
    )
    audit(db, current_user, "ai_configuration_changed", None, {"before": before, "after": after})
    db.commit()
    return get_system_config(db=db, current_user=current_user)


@router.get("/session/{session_id}/export")
def export_session_roster_csv(session_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_staff)):
    """Xuất CSV bảng điểm danh đầy đủ của 1 buổi học (Có mặt, Đi muộn, Chưa điểm danh, Vắng)."""
    check_session_access(db, current_user, session_id)
    session_service = SessionService(db)
    roster = session_service.get_session_roster(session_id)
    ses = roster["session"]

    status_label = {
        "present": "Có mặt (Đúng giờ)",
        "late": "Đi muộn",
        "not_attended": "Chưa điểm danh",
        "absent": "Vắng mặt",
        "excused": "Có phép",
    }

    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow([
        "STT", "MSSV", "Họ và Tên", "Lớp", "Mã buổi học", "Môn học",
        "Trạng thái", "Thời gian điểm danh", "Phương thức", "Điểm AI", "Mã thiết bị"
    ])

    for idx, item in enumerate(roster["students"], 1):
        time_str = item["attendance_time"].strftime("%d/%m/%Y %H:%M:%S") if item["attendance_time"] else "-"
        score_str = f"{item['verification_score']:.4f}" if item["verification_score"] is not None else "-"
        writer.writerow(csv_cell(value) for value in [
            idx,
            item["mssv"],
            item["full_name"],
            item["class_code"] or "-",
            ses["session_code"],
            ses["subject_name"] or "-",
            status_label.get(item["attendance_status"], item["attendance_status"]),
            time_str,
            item["verification_method"] or "-",
            score_str,
            item["device_code"] or "-",
        ])

    output.seek(0)
    filename = f"attendance_{ses['id']}.csv"
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@router.get("/export")
def export_attendance_csv(
    session_id: Optional[int] = None,
    subject_id: Optional[int] = None,
    class_id: Optional[int] = None,
    course_id: Optional[int] = None,
    attendance_date: Optional[date] = Query(None),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[int] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Xuất danh sách điểm danh ra định dạng file CSV chuẩn UTF-8 (có hỗ trợ lọc)."""
    if session_id and not any([subject_id, class_id, course_id, attendance_date, date_from, date_to, student_id, status]):
        return export_session_roster_csv(session_id, db, current_user)

    query = db.query(AttendanceRecord).join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
    query = scoped_sessions(query, current_user)
    if student_id:
        query = query.filter(AttendanceRecord.student_id == student_id)
    if status:
        query = query.filter(AttendanceRecord.status == status)
    if date_from:
        query = query.filter(AttendanceSession.start_time >= datetime.combine(date_from, datetime.min.time()))
    if date_to:
        query = query.filter(AttendanceSession.start_time <= datetime.combine(date_to, datetime.max.time()))
    if session_id:
        query = query.filter(AttendanceRecord.session_id == session_id)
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

    records = query.order_by(AttendanceRecord.attendance_time.asc()).all()

    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow([
        "STT", "MSSV", "Họ và Tên", "Buổi học", "Môn học", "Thời gian điểm danh",
        "Trạng thái", "Phương thức", "Điểm tin cậy AI", "Mã thiết bị"
    ])

    for idx, r in enumerate(records, 1):
        st_name = r.student.full_name if r.student else ""
        mssv = r.student.mssv if r.student else ""
        session_code = r.session.session_code if r.session else ""
        subj_name = r.session.subject.subject_name if (r.session and r.session.subject) else ""
        time_str = r.attendance_time.strftime("%d/%m/%Y %H:%M:%S") if r.attendance_time else ""
        score = f"{r.verification_score:.4f}" if r.verification_score else "N/A"
        dev_code = r.device.device_code if r.device else "N/A"
        status_vn = "Đi muộn" if r.status == "late" else ("Có mặt" if r.status == "present" else r.status)

        writer.writerow(csv_cell(value) for value in [
            idx, mssv, st_name, session_code, subj_name, time_str,
            status_vn, r.verification_method, score, dev_code
        ])

    output.seek(0)
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=attendance_export.csv"},
    )
