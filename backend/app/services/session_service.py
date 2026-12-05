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
from app.schemas.attendance_session import SessionCreate
from app.core.exceptions import AttendanceException


class SessionService:
    def __init__(self, db: Session):
        self.db = db

    def _get_enrolled_students(self, session: AttendanceSession) -> List[Student]:
        """Lấy danh sách sinh viên thuộc buổi học theo học phần (course_id) hoặc môn/lớp."""
        if session.course_id:
            enrolls = (
                self.db.query(Enrollment)
                .filter(Enrollment.course_id == session.course_id)
                .all()
            )
            students = [e.student for e in enrolls if e.student is not None]
            if students:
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
    ) -> List[Dict[str, Any]]:
        query = self.db.query(AttendanceSession)
        if status:
            query = query.filter(AttendanceSession.status == status)
        if subject_id:
            query = query.filter(AttendanceSession.subject_id == subject_id)
        if class_id:
            query = query.filter(AttendanceSession.class_id == class_id)
        if course_id:
            query = query.filter(AttendanceSession.course_id == course_id)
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

    def create_session(self, session_in: SessionCreate, default_lecturer_id: Optional[int] = None) -> Dict[str, Any]:
        existing = self.get_session_by_code(session_in.session_code)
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
            subject_id = subject_id or course.subject_id
            class_id = class_id or course.class_id
            lecturer_id = lecturer_id or course.lecturer_id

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
            session_code=session_in.session_code,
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
        self.db.add(new_session)
        self.db.commit()
        self.db.refresh(new_session)

        # Nếu mở ngay buổi học và có gán thiết bị ESP32 -> bind cứng current_session_id
        if new_session.status == "active" and new_session.device_id:
            dev = self.db.query(Device).filter(Device.id == new_session.device_id).first()
            if dev:
                dev.current_session_id = new_session.id
                self.db.commit()

        return self._serialize_session(new_session)

    def update_session_status(self, session_id: int, new_status: str) -> Dict[str, Any]:
        if new_status not in ("pending", "active", "closed"):
            raise AttendanceException(status_code=400, error_code="INVALID_STATUS", message="Trạng thái buổi học không hợp lệ.")
        session = self.get_session_by_id(session_id)
        if not session:
            raise AttendanceException(status_code=404, error_code="NOT_FOUND", message="Không tìm thấy buổi học.")

        session.status = new_status

        if new_status == "closed":
            # Giải phóng thiết bị đang gắn với buổi học này khi đóng buổi
            for dev in self.db.query(Device).filter(Device.current_session_id == session.id).all():
                dev.current_session_id = None
        elif new_status == "active" and session.device_id:
            dev = self.db.query(Device).filter(Device.id == session.device_id).first()
            if dev:
                dev.current_session_id = session.id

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

        for st in enrolled_students:
            rec = record_by_student.get(st.id)
            if rec:
                att_status = rec.status
                if att_status == "late":
                    late_count += 1
                else:
                    on_time_count += 1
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
            },
            "students": items,
        }
