from datetime import datetime, date
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from app.models.attendance_session import AttendanceSession
from app.models.student import Student
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.course import Course
from app.models.enrollment import Enrollment
from app.models.attendance import AttendanceRecord
from app.models.device import Device
from app.models.operations import SessionRosterMember, SystemAuditLog
from app.api.deps import scoped_sessions
from sqlalchemy import select, update
import json
from uuid import uuid4
from app.schemas.attendance_session import SessionCreate
from app.core.exceptions import AttendanceException


class SessionService:
    def __init__(self, db: Session):
        self.db = db

    def _get_enrolled_students(self, session: AttendanceSession) -> List[Student]:
        """Lấy danh sách sinh viên thuộc buổi học theo học phần (course_id) hoặc môn/lớp."""
        if session.roster_frozen:
            return (
                self.db.query(Student)
                .join(SessionRosterMember, SessionRosterMember.student_id == Student.id)
                .filter(SessionRosterMember.session_id == session.id)
                .order_by(Student.mssv)
                .all()
            )
        if session.course_id:
            enrolls = (
                self.db.query(Enrollment)
                .filter(Enrollment.course_id == session.course_id)
                .all()
            )
            students = [e.student for e in enrolls if e.student is not None]
            return sorted(students, key=lambda s: s.mssv)

        # Fallback nếu buổi học tạo theo class_id / subject_id trực tiếp
        enrolls = (
            self.db.query(Enrollment)
            .filter(
                (Enrollment.subject_id == session.subject_id)
                | (Enrollment.class_id == session.class_id)
            )
            .all()
        )
        seen = {}
        for e in enrolls:
            if e.student is not None:
                seen[e.student.id] = e.student

        if session.class_id:
            for st in self.db.query(Student).filter(Student.class_id == session.class_id).all():
                seen[st.id] = st

        return sorted(seen.values(), key=lambda s: s.mssv)

    def _serialize_session(self, s: AttendanceSession) -> Dict[str, Any]:
        records = self.db.query(AttendanceRecord).filter(AttendanceRecord.session_id == s.id).all()
        on_time_count = sum(1 for r in records if r.status == "present")
        late_count = sum(1 for r in records if r.status == "late")
        attended_count = len(records)
        enrolled_students = self._get_enrolled_students(s)
        is_expired = bool(s.status in {"active", "pending"} and s.end_time and datetime.now() >= s.end_time)
        effective_status = "expired" if is_expired else s.status

        return {
            "id": s.id,
            "session_code": s.session_code,
            "course_id": s.course_id,
            "course_code": s.course.course_code if s.course else None,
            "course_name": s.course.course_name if s.course else None,
            "class_id": s.class_id,
            "class_name": s.class_obj.class_name if s.class_obj else None,
            "subject_id": s.subject_id,
            "subject_code": s.subject.subject_code if s.subject else None,
            "subject_name": s.subject.subject_name if s.subject else None,
            "lecturer_id": s.lecturer_id,
            "lecturer_name": s.lecturer.full_name if s.lecturer else None,
            "device_id": s.device_id,
            "device_code": s.device.device_code if s.device else None,
            "start_time": s.start_time,
            "end_time": s.end_time,
            "late_after_minutes": s.late_after_minutes if s.late_after_minutes is not None else 15,
            "status": s.status,
            "is_expired": is_expired,
            "effective_status": effective_status,
            "created_at": s.created_at,
            "attended_count": attended_count,
            "on_time_count": on_time_count,
            "late_count": late_count,
            "total_students": len(enrolled_students),
        }

    def get_sessions(
        self,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None,
        subject_id: Optional[int] = None,
        class_id: Optional[int] = None,
        course_id: Optional[int] = None,
        session_date: Optional[date] = None,
        actor=None,
        date_from=None,
        date_to=None,
        student_id=None,
    ) -> List[Dict[str, Any]]:
        query = self.db.query(AttendanceSession)
        if actor:
            query = scoped_sessions(query, actor)
        if status == "expired":
            query = query.filter(AttendanceSession.status == "active", AttendanceSession.end_time <= datetime.now())
        elif status:
            query = query.filter(AttendanceSession.status == status)
            if status == "active":
                query = query.filter(AttendanceSession.end_time > datetime.now())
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
        if student_id:
            query = query.filter(
                AttendanceSession.id.in_(select(SessionRosterMember.session_id).where(SessionRosterMember.student_id == student_id))
                | (AttendanceSession.roster_frozen.is_(False) & AttendanceSession.course_id.in_(
                    select(Enrollment.course_id).where(Enrollment.student_id == student_id)
                ))
                | AttendanceSession.id.in_(select(AttendanceRecord.session_id).where(AttendanceRecord.student_id == student_id))
            )
        if session_date:
            day_start = datetime.combine(session_date, datetime.min.time())
            day_end = datetime.combine(session_date, datetime.max.time())
            query = query.filter(
                AttendanceSession.start_time >= day_start,
                AttendanceSession.start_time <= day_end,
            )

        sessions = query.order_by(AttendanceSession.start_time.desc(), AttendanceSession.id.desc()).offset(skip).limit(limit).all()
        return [self._serialize_session(s) for s in sessions]

    def get_session_by_id(self, session_id: int) -> Optional[AttendanceSession]:
        return self.db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()

    def get_session_detail(self, session_id: int) -> Dict[str, Any]:
        s = self.get_session_by_id(session_id)
        if not s:
            raise AttendanceException(status_code=404, error_code="NOT_FOUND", message="Không tìm thấy buổi học.")
        return self._serialize_session(s)

    def get_session_by_code(self, session_code: str) -> Optional[AttendanceSession]:
        return self.db.query(AttendanceSession).filter(AttendanceSession.session_code == session_code).first()

    def create_session(self, session_in: SessionCreate, default_lecturer_id: Optional[int] = None, actor=None) -> Dict[str, Any]:
        code = session_in.session_code or f"BUOI-{uuid4().hex[:12].upper()}"
        existing = self.get_session_by_code(code)
        if existing:
            raise AttendanceException(
                status_code=400,
                error_code="SESSION_EXISTS",
                message=f"Mã buổi học {session_in.session_code} đã tồn tại.",
            )

        subject_id = session_in.subject_id
        class_id = session_in.class_id
        lecturer_id = session_in.lecturer_id or default_lecturer_id

        if session_in.course_id:
            course = self.db.query(Course).filter(Course.id == session_in.course_id).first()
            if not course:
                raise AttendanceException(status_code=404, error_code="COURSE_NOT_FOUND", message="Không tìm thấy lớp học phần.")
            if actor and actor.role == "lecturer" and course.lecturer_id != actor.id:
                raise AttendanceException(403, "FORBIDDEN", "Bạn không phụ trách lớp học phần này.")
            if course.status != "active":
                raise AttendanceException(409, "COURSE_INACTIVE", "Lớp học phần đã ngừng hoạt động.")
            subject_id, class_id, lecturer_id = course.subject_id, course.class_id, course.lecturer_id
        elif actor:
            raise AttendanceException(422, "COURSE_REQUIRED", "Chọn lớp học phần trước khi tạo buổi học.")

        if not subject_id or not lecturer_id:
            raise AttendanceException(
                status_code=400,
                error_code="MISSING_FIELDS",
                message="Cần chọn lớp học phần hoặc môn học & giảng viên phụ trách.",
            )

        if session_in.end_time <= session_in.start_time:
            raise AttendanceException(
                status_code=400,
                error_code="INVALID_TIME_RANGE",
                message="Giờ kết thúc phải sau giờ bắt đầu buổi học.",
            )

        new_session = AttendanceSession(
            session_code=code,
            course_id=session_in.course_id,
            class_id=class_id,
            subject_id=subject_id,
            lecturer_id=lecturer_id,
            device_id=session_in.device_id,
            start_time=session_in.start_time,
            end_time=session_in.end_time,
            late_after_minutes=session_in.late_after_minutes,
            status=session_in.status,
        )
        if new_session.device_id and not self.db.get(Device, new_session.device_id):
            raise AttendanceException(404, "DEVICE_NOT_FOUND", "Không tìm thấy thiết bị ESP32.")
        self.db.add(new_session)
        self.db.flush()
        if new_session.status == "active":
            self._open_session(new_session)
        self.db.commit()
        return self._serialize_session(new_session)

    def _freeze_roster(self, session):
        if session.roster_frozen:
            return
        student_ids = {student.id for student in self._get_enrolled_students(session)}
        student_ids.update(
            self.db.scalars(select(AttendanceRecord.student_id).where(AttendanceRecord.session_id == session.id))
        )
        self.db.add_all(SessionRosterMember(session_id=session.id, student_id=student_id) for student_id in student_ids)
        session.roster_frozen = True

    def _open_session(self, session):
        if session.end_time <= datetime.now():
            raise AttendanceException(409, "SESSION_EXPIRED", "Buổi học đã hết thời gian.")
        if session.device_id:
            busy_sessions = select(AttendanceSession.id).where(
                AttendanceSession.id != session.id,
                AttendanceSession.status == "active",
                AttendanceSession.end_time > datetime.now(),
            )
            claimed = self.db.execute(update(Device).where(
                Device.id == session.device_id,
                Device.status != "disabled",
                Device.current_session_id.is_(None) | Device.current_session_id.not_in(busy_sessions),
            ).values(current_session_id=session.id))
            if claimed.rowcount != 1:
                raise AttendanceException(409, "DEVICE_BUSY", "Thiết bị đang phục vụ buổi khác hoặc đã bị vô hiệu hóa.")
        self._freeze_roster(session)


    def update_session_status(self, session_id: int, new_status: str, actor_user=None) -> Dict[str, Any]:
        if new_status not in ("pending", "active", "closed", "cancelled"):
            raise AttendanceException(status_code=400, error_code="INVALID_STATUS", message="Trạng thái buổi học không hợp lệ.")
        session = self.get_session_by_id(session_id)
        if not session:
            raise AttendanceException(status_code=404, error_code="NOT_FOUND", message="Không tìm thấy buổi học.")
        if actor_user and getattr(actor_user, "role", None) == "lecturer" and not scoped_sessions(self.db.query(AttendanceSession.id), actor_user).filter(AttendanceSession.id == session_id).first():
            raise AttendanceException(
                status_code=403,
                error_code="FORBIDDEN",
                message="Giảng viên chỉ được phép mở/đóng buổi học do mình phụ trách.",
            )

        if session.status == new_status:
            return self._serialize_session(session)
        allowed = {"pending": {"active", "cancelled"}, "active": {"closed"}}
        if new_status not in allowed.get(session.status, set()):
            raise AttendanceException(409, "INVALID_SESSION_TRANSITION", "Không thể chuyển buổi học sang trạng thái này.")
        changed = self.db.execute(update(AttendanceSession).where(
            AttendanceSession.id == session.id, AttendanceSession.status == session.status,
        ).values(status=new_status))
        if changed.rowcount != 1:
            self.db.rollback()
            raise AttendanceException(409, "SESSION_CHANGED", "Trạng thái buổi học vừa thay đổi. Vui lòng làm mới.")

        if new_status == "closed":
            self._freeze_roster(session)
            # Giải phóng thiết bị đang gắn với buổi học này khi đóng buổi
            for dev in self.db.query(Device).filter(Device.current_session_id == session.id).all():
                dev.current_session_id = None
        elif new_status == "active":
            self._open_session(session)

        self.db.commit()
        self.db.refresh(session)
        return self._serialize_session(session)

    def get_session_roster(self, session_id: int) -> Dict[str, Any]:
        """
        Trả về bảng điểm danh đầy đủ của buổi học:
        - Có mặt đúng giờ ('present')
        - Đi muộn ('late')
        - Nếu chưa có bản ghi:
            + Buổi học chưa kết thúc ('active'/'pending') -> 'not_attended' (Chưa điểm danh)
            + Buổi học đã kết thúc ('closed') -> 'absent' (Vắng mặt)
        """
        session = self.get_session_by_id(session_id)
        if not session:
            raise AttendanceException(status_code=404, error_code="NOT_FOUND", message="Không tìm thấy buổi học.")

        enrolled_students = self._get_enrolled_students(session)
        records = self.db.query(AttendanceRecord).filter(AttendanceRecord.session_id == session.id).all()
        record_by_student = {r.student_id: r for r in records}

        items = []
        on_time_count = 0
        late_count = 0
        not_attended_count = 0
        absent_count = 0
        manual_count = 0

        for st in enrolled_students:
            rec = record_by_student.get(st.id)
            if rec:
                att_status = rec.status
                if rec.verification_method == "MANUAL":
                    manual_count += 1
                if att_status == "late":
                    late_count += 1
                elif att_status == "present":
                    on_time_count += 1
                elif att_status == "absent":
                    absent_count += 1
            else:
                if session.status == "closed":
                    att_status = "absent"
                    absent_count += 1
                else:
                    att_status = "not_attended"
                    not_attended_count += 1

            items.append({
                "student_id": st.id,
                "mssv": st.mssv,
                "full_name": st.full_name,
                "class_code": st.student_class.class_code if st.student_class else None,
                "has_face_registered": st.face_profile is not None and st.face_profile.registration_status == "active",
                "attendance_status": att_status,
                "attendance_time": rec.attendance_time if rec else None,
                "verification_method": rec.verification_method if rec else None,
                "verification_score": rec.verification_score if rec else None,
                "device_code": rec.device.device_code if (rec and rec.device) else None,
            })

        return {
            "session": self._serialize_session(session),
            "summary": {
                "total_students": len(enrolled_students),
                "on_time_count": on_time_count,
                "late_count": late_count,
                "not_attended_count": not_attended_count,
                "absent_count": absent_count,
                "manual_count": manual_count,
            },
            "students": items,
        }

    def adjust_attendance(self, session_id, student_id, status, reason, actor):
        session = self.get_session_by_id(session_id)
        if session.status != "closed":
            raise AttendanceException(409, "SESSION_NOT_CLOSED", "Chỉ điều chỉnh sau khi đóng buổi học.")
        self._freeze_roster(session)
        self.db.flush()
        if not self.db.get(SessionRosterMember, (session_id, student_id)):
            raise AttendanceException(404, "STUDENT_NOT_IN_SESSION", "Sinh viên không có trong danh sách buổi học.")
        record = self.db.query(AttendanceRecord).filter_by(session_id=session_id, student_id=student_id).first()
        previous = record.status if record else "absent"
        if record is None:
            record = AttendanceRecord(session_id=session_id, student_id=student_id, attendance_time=datetime.now())
            self.db.add(record)
        self.db.add(SystemAuditLog(
            actor_id=actor.id,
            action="attendance_adjusted",
            target_id=session_id,
            details=json.dumps({"student_id": student_id, "before": previous, "after": status, "reason": reason}, ensure_ascii=False),
        ))
        record.status = status
        record.verification_method = "MANUAL"
        self.db.commit()
        return self.get_session_roster(session_id)
