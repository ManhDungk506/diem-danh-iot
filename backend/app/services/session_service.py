from datetime import datetime, timedelta, timezone

from sqlalchemy import and_, or_, func
from sqlalchemy.orm import Session, joinedload

from app.core.exceptions import AttendanceException
from app.models import AttendanceSession, AttendanceRecord, Student, Enrollment, ClassModel, Subject, User

WINDOW = timedelta(minutes=30)
VIETNAM = timezone(timedelta(hours=7))


def local_now():
    # The timetable stores local wall times, including when the server runs in UTC.
    return datetime.now(VIETNAM).replace(tzinfo=None)


def closes_at(session):
    return min(session.end_time, session.start_time + WINDOW)


def session_status(session, now):
    if session.status == "closed" or now >= closes_at(session):
        return "closed"
    if session.status == "active" or now >= session.start_time:
        return "active"
    return "pending"


def open_now(now):
    return and_(AttendanceSession.status != "closed",
                or_(AttendanceSession.status == "active", AttendanceSession.start_time <= now),
                AttendanceSession.start_time > now - WINDOW,
                AttendanceSession.end_time > now)


def check_early_overlap(db, class_id, start, end, exclude_id=None):
    """Prevent two overlapping scan windows for one class on a shared reader."""
    if class_id is None or end <= start:
        return
    conflict = db.query(AttendanceSession).filter(
        AttendanceSession.class_id == class_id,
        AttendanceSession.id != exclude_id,
        AttendanceSession.status != "closed",
        AttendanceSession.end_time > start,
        AttendanceSession.start_time > start - WINDOW,
        or_(AttendanceSession.status == "active", AttendanceSession.start_time < end),
    ).first()
    if conflict:
        raise AttendanceException(
            409, "CLASS_CONFLICT",
            "Thời gian điểm danh trùng với một buổi khác của lớp. Hãy chờ buổi đó đóng.",
        )


def roster(db, session):
    query = db.query(Student).filter(Student.status == "active")
    if session.class_id is not None:
        return query.filter(Student.class_id == session.class_id)
    enrolled = db.query(Enrollment.student_id).filter_by(subject_id=session.subject_id)
    return query.filter(Student.id.in_(enrolled))


def check_owner(session, user):
    if user.role != "admin" and session.lecturer_id != user.id:
        raise AttendanceException(403, "FORBIDDEN", "Bạn chỉ được quản lý buổi học của mình.")


class SessionService:
    def __init__(self, db: Session):
        self.db = db

    def get_sessions(self, skip=0, limit=100, status=None, week=None, session_id=None, lecturer_id=None):
        now = local_now()
        query = self.db.query(AttendanceSession).options(
            joinedload(AttendanceSession.class_obj), joinedload(AttendanceSession.lecturer),
            joinedload(AttendanceSession.subject))
        if week:
            monday = week - timedelta(days=week.weekday())
            query = query.filter(AttendanceSession.start_time >= monday,
                                 AttendanceSession.start_time < monday + timedelta(days=7))
        if session_id is not None:
            query = query.filter_by(id=session_id)
        if lecturer_id is not None:
            query = query.filter_by(lecturer_id=lecturer_id)
        if status == "active":
            query = query.filter(open_now(now))
        elif status == "pending":
            query = query.filter(AttendanceSession.status == "pending", AttendanceSession.start_time > now)
        elif status == "closed":
            query = query.filter(or_(AttendanceSession.status == "closed",
                                     AttendanceSession.end_time <= now,
                                     AttendanceSession.start_time <= now - WINDOW))

        sessions = query.order_by(AttendanceSession.start_time, AttendanceSession.id).offset(skip).limit(limit).all()
        if not sessions:
            return []
        totals = dict(self.db.query(Student.class_id, func.count(Student.id)).filter(
            Student.status == "active").group_by(Student.class_id).all())
        counts = dict(self.db.query(AttendanceRecord.session_id, func.count(AttendanceRecord.id))
                      .filter(AttendanceRecord.session_id.in_([s.id for s in sessions]))
                      .group_by(AttendanceRecord.session_id).all())
        return [{
            "id": s.id, "session_code": s.session_code,
            "class_id": s.class_id, "class_code": s.class_obj.class_code if s.class_obj else None,
            "class_name": s.class_obj.class_name if s.class_obj else None,
            "subject_id": s.subject_id, "subject_name": s.subject.subject_name if s.subject else None,
            "subject_code": s.subject.subject_code if s.subject else None,
            "lecturer_id": s.lecturer_id, "lecturer_name": s.lecturer.full_name if s.lecturer else None,
            "start_time": s.start_time, "end_time": s.end_time, "created_at": s.created_at,
            "status": session_status(s, now), "closes_at": closes_at(s),
            "attended_count": counts.get(s.id, 0),
            "total_students": totals.get(s.class_id, 0) if s.class_id else roster(self.db, s).count(),
        } for s in sessions]

    def detail(self, session_id):
        rows = self.get_sessions(session_id=session_id)
        if not rows:
            raise AttendanceException(404, "NOT_FOUND", "Không tìm thấy buổi học.")
        return rows[0]

    def attendance_list(self, session_id, user):
        session = self.db.get(AttendanceSession, session_id)
        if not session:
            raise AttendanceException(404, "NOT_FOUND", "Không tìm thấy buổi học.")
        check_owner(session, user)
        records = self.db.query(AttendanceRecord).filter_by(session_id=session_id).all()
        by_student = {r.student_id: r for r in records}
        return [{
            "id": student.id, "mssv": student.mssv, "full_name": student.full_name,
            "attendance_time": by_student[student.id].attendance_time if student.id in by_student else None,
            "photo_record_id": (by_student[student.id].id if student.id in by_student
                                and by_student[student.id].has_photo else None),
        } for student in roster(self.db, session).order_by(Student.mssv)]

    def create_session(self, data, user):
        session = AttendanceSession(**data.model_dump())
        check_owner(session, user)
        for field in ("start_time", "end_time"):
            value = getattr(session, field)
            if value.tzinfo:
                setattr(session, field, value.astimezone(VIETNAM).replace(tzinfo=None))
        if session.start_time >= session.end_time:
            raise AttendanceException(message="Giờ kết thúc phải sau giờ bắt đầu.")
        if (not self.db.query(Subject).filter_by(id=session.subject_id, is_archived=False).with_for_update().first()
                or not self.db.get(User, session.lecturer_id)
                or (session.class_id is not None and not self.db.get(ClassModel, session.class_id))):
            raise AttendanceException(message="Môn học, lớp hoặc giảng viên không hợp lệ.")
        if self.db.query(AttendanceSession).filter_by(session_code=data.session_code).first():
            raise AttendanceException(400, "SESSION_EXISTS", "Mã buổi học đã tồn tại.")
        # Early opening is an explicit action, separate from creating a future session.
        if session.status != "closed":
            session.status = "pending"
        now = local_now()
        session.status = session_status(session, now)
        if session.status != "closed":
            check_early_overlap(self.db, session.class_id, max(session.start_time, now), closes_at(session))
        self.db.add(session)
        self.db.commit()
        return self.detail(session.id)

    def open_early(self, session_id, user):
        session = self.db.get(AttendanceSession, session_id, with_for_update=True)
        if not session:
            raise AttendanceException(404, "NOT_FOUND", "Không tìm thấy buổi học.")
        check_owner(session, user)
        now = local_now()
        if session_status(session, now) != "pending":
            raise AttendanceException(409, "NOT_PENDING", "Chỉ có thể mở sớm buổi học chưa bắt đầu.")

        check_early_overlap(self.db, session.class_id, now, closes_at(session), session.id)
        session.status = "active"
        self.db.commit()
        return self.detail(session_id)

    def close(self, session_id, user, confirm):
        students = self.attendance_list(session_id, user)
        session = self.db.get(AttendanceSession, session_id)
        if session_status(session, local_now()) != "active":
            raise AttendanceException(409, "NOT_ACTIVE", "Buổi học hiện không mở điểm danh.")
        missing = sum(s["attendance_time"] is None for s in students)
        if missing and not confirm:
            raise AttendanceException(409, "INCOMPLETE", f"Còn {missing} sinh viên chưa điểm danh.")
        session.status = "closed"
        self.db.commit()
        return self.detail(session_id)
