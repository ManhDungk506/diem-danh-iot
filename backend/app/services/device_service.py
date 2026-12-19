from datetime import datetime, date
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import func

from app.models.device import Device
from app.services.session_service import local_now
from app.models.student import Student
from app.models.class_model import ClassModel
from app.models.attendance_session import AttendanceSession
from app.models.attendance import AttendanceRecord
from app.models.verification_log import VerificationLog
from app.schemas.device import DeviceCreate
from app.core.exceptions import AttendanceException

class DeviceService:
    def __init__(self, db: Session):
        self.db = db

    def get_devices(self) -> List[Device]:
        return self.db.query(Device).all()

    def get_device_by_code(self, code: str) -> Optional[Device]:
        return self.db.query(Device).filter(Device.device_code == code).first()

    def create_device(self, dev_in: DeviceCreate) -> Device:
        existing = self.get_device_by_code(dev_in.device_code)
        if existing:
            raise AttendanceException(status_code=400, error_code="DEVICE_EXISTS", message="Mã thiết bị đã tồn tại.")
        dev = Device(
            device_code=dev_in.device_code,
            device_name=dev_in.device_name,
            device_type=dev_in.device_type,
            status=dev_in.status
        )
        self.db.add(dev)
        self.db.commit()
        self.db.refresh(dev)
        return dev

    def heartbeat(self, device_code: str) -> Device:
        dev = self.get_device_by_code(device_code)
        if not dev:
            dev = Device(
                device_code=device_code,
                device_name=f"Device {device_code}",
                device_type="esp32_hardware",
                status="online"
            )
            self.db.add(dev)
        else:
            dev.status = "online"
            dev.last_seen_at = datetime.now()
        self.db.commit()
        self.db.refresh(dev)
        return dev

class ReportService:
    def __init__(self, db: Session):
        self.db = db

    def get_dashboard_summary(self) -> Dict[str, Any]:
        total_students = self.db.query(Student).count()
        total_classes = self.db.query(ClassModel).count()
        total_sessions = self.db.query(AttendanceSession).count()
        
        # Điểm danh hôm nay
        today_start = local_now().replace(hour=0, minute=0, second=0, microsecond=0)
        today_attendances = self.db.query(AttendanceRecord).filter(
            AttendanceRecord.attendance_time >= today_start
        ).count()
        
        # Số lượt xác minh thất bại
        failed_count = self.db.query(VerificationLog).filter(
            VerificationLog.result_code != "MATCH"
        ).count()
        
        # Thời gian xử lý trung bình ms
        avg_time = self.db.query(func.avg(VerificationLog.processing_time_ms)).scalar() or 0.0
        
        # Lịch sử 10 lượt xác minh mới nhất
        recent_logs = self.db.query(VerificationLog).order_by(
            VerificationLog.created_at.desc()
        ).limit(10).all()
        
        recent_list = []
        for l in recent_logs:
            st_name = l.student.full_name if l.student else "Chưa xác định"
            mssv = l.student.mssv if l.student else "N/A"
            recent_list.append({
                "id": l.id,
                "request_id": l.request_id,
                "mssv": mssv,
                "student_name": st_name,
                "result_code": l.result_code,
                "verification_score": l.verification_score,
                "processing_time_ms": l.processing_time_ms,
                "failure_reason": l.failure_reason,
                "created_at": l.created_at.strftime("%H:%M:%S %d/%m/%Y") if l.created_at else None
            })
            
        rate = round((today_attendances / total_students * 100), 1) if total_students > 0 else 0.0
        
        return {
            "total_students": total_students,
            "total_classes": total_classes,
            "total_sessions": total_sessions,
            "total_attendances_today": today_attendances,
            "attendance_rate": rate,
            "total_failed_verifications": failed_count,
            "average_processing_time_ms": round(float(avg_time), 2),
            "recent_verifications": recent_list
        }
