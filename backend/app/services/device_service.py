import json
import secrets
from datetime import datetime
from typing import Any, Dict, List, Optional
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.api.deps import verify_device_access
from app.core.config import settings
from app.core.exceptions import AttendanceException, DeviceDisabledException, DeviceNotFoundException
from app.core.security import hash_device_key
from app.device.device_protocol import DeviceHeartbeat
from app.models.attendance import AttendanceRecord
from app.models.attendance_session import AttendanceSession
from app.api.deps import assigned_courses, assigned_students, scoped_sessions
from app.models.class_model import ClassModel
from app.models.course import Course
from app.models.device import Device
from app.models.device_activity_log import DeviceActivityLog
from app.models.student import Student
from app.models.user import User
from app.models.verification_log import VerificationLog
from app.schemas.device import DeviceCreate


class DeviceService:
    def __init__(self, db: Session):
        self.db = db

    def log_activity(
        self,
        device_code: str,
        event_type: str,
        severity: str,
        message: str,
        metadata: Optional[Dict[str, Any]] = None,
        device_id: Optional[int] = None,
        commit: bool = True,
    ) -> DeviceActivityLog:
        if device_id is None and device_code:
            dev = self.get_device_by_code(device_code)
            device_id = dev.id if dev else None

        entry = DeviceActivityLog(
            device_id=device_id,
            device_code=device_code or "UNKNOWN",
            event_type=event_type,
            severity=severity if severity in ("info", "warning", "error") else "info",
            message=message,
            metadata_json=json.dumps(metadata, ensure_ascii=False, default=str) if metadata else None,
        )
        self.db.add(entry)
        if commit:
            self.db.commit()
            self.db.refresh(entry)
        return entry

    def get_logs(
        self,
        device_code: Optional[str] = None,
        severity: Optional[str] = None,
        limit: int = 100,
    ) -> List[DeviceActivityLog]:
        q = self.db.query(DeviceActivityLog)
        if device_code:
            q = q.filter(DeviceActivityLog.device_code == device_code)
        if severity:
            q = q.filter(DeviceActivityLog.severity == severity)
        return q.order_by(DeviceActivityLog.id.desc()).limit(limit).all()

    def _serialize_device(self, d: Device, session_map: Optional[Dict[int, str]] = None) -> Dict[str, Any]:
        if session_map is None:
            session_map = {s.id: s.session_code for s in self.db.query(AttendanceSession).all()}
        now = datetime.now()
        actually_online = (
            d.status == "online"
            and d.last_seen_at is not None
            and (now - d.last_seen_at).total_seconds() <= settings.DEVICE_ONLINE_TIMEOUT_SECONDS
        )
        return {
            "id": d.id,
            "device_code": d.device_code,
            "device_name": d.device_name,
            "device_type": d.device_type,
            "status": d.status,
            "current_session_id": d.current_session_id,
            "current_session_code": session_map.get(d.current_session_id) if d.current_session_id else None,
            "has_api_key": bool(d.device_secret_hash),
            "is_actually_online": actually_online,
            "ip_address": d.ip_address,
            "firmware_version": d.firmware_version,
            "current_mode": d.current_mode,
            "wifi_rssi": d.wifi_rssi if actually_online else None,
            "rfid_ok": d.rfid_ok if actually_online else None,
            "camera_ok": d.camera_ok if actually_online else None,
            "tft_ok": d.tft_ok if actually_online else None,
            "last_seen_at": d.last_seen_at,
            "last_heartbeat_at": d.last_heartbeat_at,
            "created_at": d.created_at,
        }

    def get_devices(self, hardware_only: bool = False) -> List[Dict[str, Any]]:
        q = self.db.query(Device)
        if hardware_only:
            q = q.filter(Device.device_type == "esp32_hardware")
        devices = q.all()
        session_map = {s.id: s.session_code for s in self.db.query(AttendanceSession).all()}
        return [self._serialize_device(d, session_map) for d in devices]

    def get_device_by_code(self, code: str) -> Optional[Device]:
        return self.db.query(Device).filter(Device.device_code == code).first()

    def create_device(self, dev_in: DeviceCreate) -> Dict[str, Any]:
        existing = self.get_device_by_code(dev_in.device_code)
        if existing:
            raise AttendanceException(status_code=400, error_code="DEVICE_EXISTS", message="Mã thiết bị đã tồn tại.")
        dev = Device(
            device_code=dev_in.device_code,
            device_name=dev_in.device_name,
            device_type=dev_in.device_type,
            status=dev_in.status,
        )
        self.db.add(dev)
        self.db.commit()
        self.db.refresh(dev)
        self.log_activity(dev.device_code, "device_created", "info", f"Đăng ký thiết bị {dev.device_name}", device_id=dev.id)
        return self._serialize_device(dev)

    def generate_api_key(self, device_id: int, performed_by: Optional[User] = None) -> Dict[str, Any]:
        dev = self.db.query(Device).filter(Device.id == device_id).first()
        if not dev:
            raise DeviceNotFoundException(str(device_id))
        raw_key = f"iot_{secrets.token_urlsafe(24)}"
        dev.device_secret_hash = hash_device_key(raw_key)
        self.log_activity(
            dev.device_code,
            "api_key_rotated",
            "info",
            f"Đã cấp/đổi khóa xác thực thiết bị bởi {performed_by.full_name if performed_by else 'Admin'}.",
            device_id=dev.id,
            commit=False,
        )
        self.db.commit()
        return {
            "device_id": dev.id,
            "device_code": dev.device_code,
            "api_key": raw_key,
            "message": "Hãy sao chép và cấu hình khóa này vào DEVICE_API_KEY của ESP32 (chỉ hiển thị 1 lần).",
        }

    def assign_session(self, device_id: int, session_id: Optional[int], actor_user: Optional[User] = None) -> Dict[str, Any]:
        """Gắn hoặc gỡ buổi học hiện tại cho thiết bị IoT (ví dụ DEV_ESP32_S3)."""
        dev = self.db.query(Device).filter(Device.id == device_id).first()
        if not dev:
            raise AttendanceException(status_code=404, error_code="DEVICE_NOT_FOUND", message="Không tìm thấy thiết bị.")

        if session_id is not None:
            ses = self.db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
            if not ses:
                raise AttendanceException(status_code=404, error_code="SESSION_NOT_FOUND", message="Không tìm thấy buổi học.")
            if actor_user and actor_user.role == "lecturer" and ses.lecturer_id != actor_user.id:
                raise AttendanceException(
                    status_code=403,
                    error_code="FORBIDDEN",
                    message="Giảng viên chỉ được gắn thiết bị vào buổi học do mình phụ trách.",
                )
            if ses.status != "active" or ses.end_time <= datetime.now():
                raise AttendanceException(
                    status_code=400,
                    error_code="SESSION_NOT_ACTIVE",
                    message="Chỉ được gắn thiết bị vào buổi học đang mở (active).",
                )

        if session_id is not None:
            if ses.device_id not in (None, dev.id):
                raise AttendanceException(409, "SESSION_DEVICE_CONFLICT", "Buổi học đã gán thiết bị khác.")
            busy_sessions = select(AttendanceSession.id).where(
                AttendanceSession.status == "active", AttendanceSession.end_time > datetime.now(),
                AttendanceSession.id != session_id,
            )
            assigned = self.db.execute(update(Device).where(
                Device.id == dev.id, Device.status != "disabled",
                Device.current_session_id.is_(None) | Device.current_session_id.not_in(busy_sessions),
            ).values(current_session_id=session_id))
            if assigned.rowcount != 1:
                raise AttendanceException(409, "DEVICE_BUSY", "Thiết bị đang phục vụ phiên khác hoặc đã bị vô hiệu hóa.")
            ses.device_id = dev.id
        else:
            dev.current_session_id = None
        self.log_activity(
            dev.device_code,
            "session_assigned",
            "info",
            f"Gắn buổi học ID={session_id} cho thiết bị {dev.device_code}.",
            device_id=dev.id,
            commit=False,
        )
        self.db.commit()
        self.db.refresh(dev)
        return self._serialize_device(dev)

    def set_device_status(self, device_id: int, status_value: str) -> Dict[str, Any]:
        if status_value not in ("online", "offline", "disabled"):
            raise AttendanceException(status_code=400, error_code="INVALID_STATUS", message="Trạng thái thiết bị không hợp lệ.")
        dev = self.db.query(Device).filter(Device.id == device_id).first()
        if not dev:
            raise AttendanceException(status_code=404, error_code="DEVICE_NOT_FOUND", message="Không tìm thấy thiết bị.")
        dev.status = status_value
        self.log_activity(dev.device_code, "status_changed", "warning", f"Đặt trạng thái thiết bị thành {status_value}.", device_id=dev.id, commit=False)
        self.db.commit()
        self.db.refresh(dev)
        return self._serialize_device(dev)

    def heartbeat(
        self,
        device_code: str,
        hb: Optional[DeviceHeartbeat] = None,
        x_device_key: Optional[str] = None,
    ) -> Device:
        dev = verify_device_access(self.db, device_code, x_device_key, require_registered=True)
        if dev:
            dev.status = "online"
            dev.last_seen_at = datetime.now()
            if hb:
                dev.last_heartbeat_at = dev.last_seen_at
                if hb.ip_address:
                    dev.ip_address = hb.ip_address
                if hb.firmware_version:
                    dev.firmware_version = hb.firmware_version
                if hb.current_mode:
                    dev.current_mode = hb.current_mode
                dev.wifi_rssi = hb.wifi_rssi
                dev.rfid_ok = hb.rfid_ok
                dev.camera_ok = hb.camera_ok
                dev.tft_ok = hb.tft_ok
        self.db.commit()
        self.db.refresh(dev)
        return dev


class ReportService:
    def __init__(self, db: Session):
        self.db = db

    def get_attendance_summary(self, actor=None) -> Dict[str, Any]:
        students = self.db.query(Student)
        classes = self.db.query(ClassModel)
        courses = self.db.query(Course)
        sessions = self.db.query(AttendanceSession)
        records = self.db.query(AttendanceRecord)
        logs = self.db.query(VerificationLog)
        if actor and actor.role == "lecturer":
            students = students.filter(Student.id.in_(assigned_students(self.db, actor)))
            courses = courses.filter(Course.id.in_(assigned_courses(self.db, actor)))
            classes = classes.filter(ClassModel.id.in_(courses.with_entities(Course.class_id)))
            sessions = scoped_sessions(sessions, actor)
            allowed_ids = sessions.with_entities(AttendanceSession.id)
            records = records.filter(AttendanceRecord.session_id.in_(allowed_ids))
            logs = logs.filter(VerificationLog.session_id.in_(allowed_ids))
        total_students = students.count()
        total_classes = classes.count()
        total_courses = courses.count()
        total_sessions = sessions.count()

        today_start = datetime.combine(datetime.today(), datetime.min.time())
        total_attendances_today = records.filter(AttendanceRecord.status.in_(("present", "late")),
            AttendanceRecord.attendance_time >= today_start
        ).count()

        total_failed_verifications = logs.filter(
            VerificationLog.result_code != "MATCH"
        ).count()

        avg_time = logs.with_entities(func.avg(VerificationLog.processing_time_ms)).scalar() or 0.0

        recent_logs = logs.order_by(VerificationLog.created_at.desc()).limit(10).all()
        recent_verifications = []
        for l in recent_logs:
            recent_verifications.append({
                "id": l.id,
                "mssv": l.student.mssv if l.student else "UNKNOWN",
                "student_name": l.student.full_name if l.student else "Không xác định",
                "result_code": l.result_code,
                "verification_score": l.verification_score,
                "processing_time_ms": l.processing_time_ms,
                "failure_reason": l.failure_reason,
                "created_at": l.created_at,
            })

        total_records = records.filter(AttendanceRecord.status.in_(("present", "late"))).count()
        attendance_rate = 0.0
        if total_students > 0 and total_sessions > 0:
            attendance_rate = round(min(100.0, (total_records / (total_students * total_sessions)) * 100), 2)

        return {
            "total_students": total_students,
            "total_classes": total_classes,
            "total_courses": total_courses,
            "total_sessions": total_sessions,
            "total_attendances_today": total_attendances_today,
            "attendance_rate": attendance_rate,
            "total_failed_verifications": total_failed_verifications,
            "recent_verifications": recent_verifications,
            "average_processing_time_ms": round(avg_time, 2),
        }

    def get_dashboard_summary(self) -> Dict[str, Any]:
        return self.get_attendance_summary()
