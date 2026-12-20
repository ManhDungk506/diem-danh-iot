from datetime import date, datetime, time, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import or_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user, require_admin
from app.db.database import get_db
from app.models import AttendanceSession, ClassModel, CourseSchedule, Subject, User
from app.services.course_service import remove_course
from app.services.session_service import check_early_overlap, closes_at, local_now, session_status

router = APIRouter(prefix="/schedules", tags=["Course schedules"])


class ScheduleInput(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    semester: str = Field(pattern=r"^\d{4}-[123]$")
    subject_code: str = Field(min_length=1, max_length=30)
    subject_name: str = Field(min_length=1, max_length=150)
    lecturer_id: int
    class_id: int
    first_week: date
    last_week: date
    weekday: int = Field(ge=0, le=6)
    start_at: time
    end_at: time

    @model_validator(mode="after")
    def validate_range(self):
        if self.first_week.weekday() or self.last_week.weekday():
            raise ValueError("Ngày đầu tuần phải là thứ Hai.")
        if not 0 <= (self.last_week - self.first_week).days <= 52 * 7:
            raise ValueError("Tuần kết thúc phải từ tuần bắt đầu và cách tối đa 52 tuần.")
        if self.start_at.tzinfo or self.end_at.tzinfo or self.start_at >= self.end_at:
            raise ValueError("Giờ kết thúc phải sau giờ bắt đầu trong cùng ngày.")
        return self

    def occurrences(self):
        for offset in range(0, (self.last_week - self.first_week).days + 1, 7):
            day = self.first_week + timedelta(days=offset + self.weekday)
            yield datetime.combine(day, self.start_at), datetime.combine(day, self.end_at)


def serialize(row):
    return {
        "id": row.id, "subject_id": row.subject_id, "semester": row.semester,
        "subject_code": row.subject.subject_code, "subject_name": row.subject.subject_name,
        "class_id": row.class_id, "class_code": row.class_obj.class_code, "class_name": row.class_obj.class_name,
        "lecturer_id": row.lecturer_id, "lecturer_name": row.lecturer.full_name,
        "first_week": row.first_week, "last_week": row.last_week, "weekday": row.weekday,
        "start_at": row.start_at.strftime("%H:%M"), "end_at": row.end_at.strftime("%H:%M"),
    }


@router.get("")
def list_schedules(db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    query = db.query(CourseSchedule).options(joinedload(CourseSchedule.subject),
                                             joinedload(CourseSchedule.class_obj),
                                             joinedload(CourseSchedule.lecturer))
    if user.role != "admin":
        query = query.filter_by(lecturer_id=user.id)
    lecturers = db.query(User).filter_by(role="lecturer", is_active=True).order_by(User.full_name)
    return {
        "schedules": [serialize(row) for row in query.order_by(CourseSchedule.weekday, CourseSchedule.start_at)],
        "lecturers": [{"id": u.id, "full_name": u.full_name} for u in lecturers
                      if user.role == "admin" or u.id == user.id],
    }


def save_schedule(db, data, row=None):
    if row and row.class_id != data.class_id:
        raise HTTPException(400, "Hãy thêm lịch học riêng cho lớp khác.")
    if not db.query(User).filter_by(id=data.lecturer_id, role="lecturer", is_active=True).first():
        raise HTTPException(400, "Giảng viên không hợp lệ.")
    if not db.query(ClassModel).filter_by(id=data.class_id, status="active").first():
        raise HTTPException(400, "Lớp học không hợp lệ.")

    code = data.subject_code.upper()
    subject = db.query(Subject).filter_by(subject_code=code).with_for_update().first()
    if row and row.subject.subject_code == code:
        subject.subject_name = data.subject_name
    elif subject and subject.subject_name != data.subject_name:
        raise HTTPException(409, f"Mã {code} đã thuộc môn {subject.subject_name}.")
    elif not subject:
        # Reuse a private catalog entry when correcting its code before teaching starts.
        # Otherwise keep the previous code for other classes and historical sessions.
        shared = row and db.query(CourseSchedule).filter(
            CourseSchedule.subject_id == row.subject_id, CourseSchedule.id != row.id).first()
        history = row and db.query(AttendanceSession).filter(
            AttendanceSession.subject_id == row.subject_id,
            or_(AttendanceSession.schedule_id.is_(None), AttendanceSession.start_time <= local_now(),
                AttendanceSession.status != "pending")).first()
        if row and not shared and not history:
            subject = row.subject
            subject.subject_code = code
            subject.subject_name = data.subject_name
        else:
            subject = Subject(subject_code=code, subject_name=data.subject_name)
            db.add(subject)

    subject.is_archived = False
    now = local_now()
    locked_weeks = set()
    if row:
        # Keep started sessions and their attendance, even after an early closure.
        for old in db.query(AttendanceSession).filter_by(schedule_id=row.id):
            if old.start_time <= now or old.status != "pending" or old.attendance_records:
                locked_weeks.add(old.start_time.date() - timedelta(days=old.start_time.weekday()))
            else:
                db.delete(old)
        db.flush()
    else:
        row = CourseSchedule()
        db.add(row)

    row.subject = subject
    for key, value in data.model_dump(exclude={"subject_code", "subject_name"}).items():
        setattr(row, key, value)
    try:
        db.flush()
        # SQLite có thể cấp lại ID lịch đã xóa, trong khi mã buổi cũ vẫn còn trong lịch sử.
        prefix = f"TKB-{row.id}-"
        used_codes = {code for code, in db.query(AttendanceSession.session_code).filter(
            AttendanceSession.session_code.startswith(prefix))}
        for start, end in data.occurrences():
            if start.date() - timedelta(days=data.weekday) in locked_weeks:
                continue
            conflict = db.query(AttendanceSession).filter(
                AttendanceSession.start_time < end, AttendanceSession.end_time > start,
                or_(AttendanceSession.class_id == row.class_id,
                    AttendanceSession.lecturer_id == row.lecturer_id)).first()
            if conflict:
                raise HTTPException(409, f"Lớp hoặc giảng viên đã có lịch vào {start:%d/%m/%Y %H:%M}.")
            base_code = f"{prefix}{start:%Y%m%d}"
            session_code = base_code
            suffix = 1
            while session_code in used_codes:
                suffix += 1
                session_code = f"{base_code}-{suffix}"
            session = AttendanceSession(
                session_code=session_code, schedule_id=row.id,
                class_id=row.class_id, subject_id=subject.id, lecturer_id=row.lecturer_id,
                start_time=start, end_time=end)
            session.status = session_status(session, now)
            check_early_overlap(db, row.class_id, max(start, now), closes_at(session))
            db.add(session)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Trùng mã môn hoặc lịch học. Hãy tải lại danh sách.")
    except HTTPException:
        db.rollback()
        raise
    return serialize(row)


@router.post("", dependencies=[Depends(require_admin)])
def create_schedule(data: ScheduleInput, db: Session = Depends(get_db)):
    return save_schedule(db, data)


@router.put("/{schedule_id}", dependencies=[Depends(require_admin)])
def update_schedule(schedule_id: int, data: ScheduleInput, db: Session = Depends(get_db)):
    row = db.get(CourseSchedule, schedule_id)
    if not row:
        raise HTTPException(404, "Không tìm thấy lịch học.")
    return save_schedule(db, data, row)


@router.delete("/{schedule_id}", dependencies=[Depends(require_admin)])
def delete_schedule(schedule_id: int, db: Session = Depends(get_db)):
    """Chỉ xóa một lịch của lớp, giữ môn học trong danh mục."""
    row = db.get(CourseSchedule, schedule_id)
    if not row:
        raise HTTPException(404, "Không tìm thấy lịch học.")
    return remove_course(db, row.subject_id, schedule_id)
