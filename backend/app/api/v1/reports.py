import csv
import io
from datetime import datetime, date
from fastapi import APIRouter, Depends, Response, Query
from sqlalchemy.orm import Session
from typing import Optional

from app.db.database import get_db
from app.models.attendance import AttendanceRecord
from app.models.attendance_session import AttendanceSession
from app.schemas.device import AttendanceSummaryReport
from app.services.device_service import ReportService
from app.services.session_service import SessionService

router = APIRouter(prefix="/reports", tags=["Reports"])


@router.get("/attendance-summary", response_model=AttendanceSummaryReport)
def get_summary_report(db: Session = Depends(get_db)):
    """Lấy dữ liệu tổng hợp phục vụ màn hình Dashboard."""
    service = ReportService(db)
    return service.get_dashboard_summary()


@router.get("/session/{session_id}/export")
def export_session_roster_csv(session_id: int, db: Session = Depends(get_db)):
    """Xuất CSV bảng điểm danh đầy đủ của 1 buổi học (Có mặt, Đi muộn, Chưa điểm danh, Vắng)."""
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
        writer.writerow([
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
    filename = f"attendance_{ses['session_code']}.csv"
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
    db: Session = Depends(get_db),
):
    """Xuất danh sách điểm danh ra định dạng file CSV chuẩn UTF-8 (có hỗ trợ lọc)."""
    if session_id and not any([subject_id, class_id, course_id, attendance_date]):
        return export_session_roster_csv(session_id, db)

    query = db.query(AttendanceRecord).join(AttendanceSession, AttendanceRecord.session_id == AttendanceSession.id)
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

        writer.writerow([
            idx, mssv, st_name, session_code, subj_name, time_str,
            status_vn, r.verification_method, score, dev_code
        ])

    output.seek(0)
    return Response(
        content=output.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": "attachment; filename=attendance_export.csv"},
    )
