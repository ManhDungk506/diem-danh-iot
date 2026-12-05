import csv
import io
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session
from typing import Optional

from app.db.database import get_db
from app.models.attendance import AttendanceRecord
from app.schemas.device import AttendanceSummaryReport
from app.services.device_service import ReportService

router = APIRouter(prefix="/reports", tags=["Reports"])

@router.get("/attendance-summary", response_model=AttendanceSummaryReport)
def get_summary_report(db: Session = Depends(get_db)):
    """Lấy dữ liệu tổng hợp phục vụ màn hình Dashboard."""
    service = ReportService(db)
    return service.get_dashboard_summary()

@router.get("/export")
def export_attendance_csv(session_id: Optional[int] = None, db: Session = Depends(get_db)):
    """Xuất danh sách điểm danh ra định dạng file CSV chuẩn UTF-8."""
    query = db.query(AttendanceRecord)
    if session_id:
        query = query.filter(AttendanceRecord.session_id == session_id)
        
    records = query.order_by(AttendanceRecord.attendance_time.asc()).all()
    
    output = io.StringIO()
    writer = csv.writer(output)
    # Ghi BOM UTF-8 để Excel đọc tiếng Việt không bị lỗi font
    output.write('\ufeff')
    writer.writerow([
        "STT", "MSSV", "Họ và Tên", "Buổi học", "Thời gian điểm danh",
        "Trạng thái", "Phương thức", "Điểm tin cậy AI", "Mã thiết bị"
    ])
    
    for idx, r in enumerate(records, 1):
        st_name = r.student.full_name if r.student else ""
        mssv = r.student.mssv if r.student else ""
        session_code = r.session.session_code if r.session else ""
        time_str = r.attendance_time.strftime("%d/%m/%Y %H:%M:%S") if r.attendance_time else ""
        score = f"{r.verification_score:.4f}" if r.verification_score else "N/A"
        dev_code = r.device.device_code if r.device else "N/A"
        
        writer.writerow([
            idx, mssv, st_name, session_code, time_str,
            r.status, r.verification_method, score, dev_code
        ])
        
    output.seek(0)
    return Response(
        content=output.getvalue(),
        media_type="text/csv",
        headers={"Content-Disposition": f"attachment; filename=attendance_export.csv"}
    )
