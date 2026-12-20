from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.models import AttendanceSession, CourseSchedule, Enrollment, Subject
from app.services.session_service import local_now


def remove_course(db: Session, subject_id: int, schedule_id: int | None = None):
    subject = db.query(Subject).filter_by(id=subject_id, is_archived=False).with_for_update().first()
    if not subject:
        raise HTTPException(404, "Không tìm thấy môn học.")

    schedules = db.query(CourseSchedule).filter_by(subject_id=subject_id)
    sessions = db.query(AttendanceSession).filter_by(subject_id=subject_id)
    if schedule_id is not None:
        schedules = schedules.filter_by(id=schedule_id)
        sessions = sessions.filter_by(schedule_id=schedule_id)
    ids = [row.id for row in schedules.with_entities(CourseSchedule.id).with_for_update()]
    if schedule_id is not None and not ids:
        raise HTTPException(404, "Không tìm thấy lịch học.")

    try:
        # Xóa cả các buổi lẻ chưa diễn ra khi xóa toàn bộ môn.
        pending = sessions.filter(
            AttendanceSession.start_time > local_now(),
            AttendanceSession.status == "pending",
            ~AttendanceSession.attendance_records.any(),
        ).options(selectinload(AttendanceSession.attendance_records),
                  selectinload(AttendanceSession.verification_logs)).with_for_update().all()
        for session in pending:
            db.delete(session)
        db.flush()

        if ids:
            # Lịch từng đổi mã môn có thể còn liên kết với buổi học của mã cũ.
            db.query(AttendanceSession).filter(AttendanceSession.schedule_id.in_(ids)).update(
                {AttendanceSession.schedule_id: None}, synchronize_session=False
            )
            db.query(CourseSchedule).filter(CourseSchedule.id.in_(ids)).delete(synchronize_session=False)

        if schedule_id is None:
            if sessions.first() or db.query(Enrollment).filter_by(subject_id=subject_id).first():
                subject.is_archived = True
            else:
                db.delete(subject)
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Lịch học vừa thay đổi. Hãy tải lại danh sách và thử lại.")
    return {"deleted_schedules": len(ids), "deleted_sessions": len(pending)}
