from datetime import datetime
from typing import List, Optional, Dict, Any
from sqlalchemy.orm import Session
from app.models.attendance_session import AttendanceSession
from app.models.student import Student
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.enrollment import Enrollment
from app.models.attendance import AttendanceRecord
from app.schemas.attendance_session import SessionCreate
from app.core.exceptions import AttendanceException

class SessionService:
    def __init__(self, db: Session):
        self.db = db

    def get_sessions(
        self,
        skip: int = 0,
        limit: int = 100,
        status: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        query = self.db.query(AttendanceSession)
        if status:
            query = query.filter(AttendanceSession.status == status)
            
        sessions = query.order_by(AttendanceSession.created_at.desc()).offset(skip).limit(limit).all()
        result = []
        for s in sessions:
            attended_count = self.db.query(AttendanceRecord).filter(AttendanceRecord.session_id == s.id).count()
            # Đếm tổng sinh viên trong lớp hoặc đăng ký học phần
            total_students = self.db.query(Enrollment).filter(
                (Enrollment.class_id == s.class_id) | (Enrollment.subject_id == s.subject_id)
            ).count()
            
            result.append({
                "id": s.id,
                "session_code": s.session_code,
                "class_id": s.class_id,
                "class_name": s.class_obj.class_name if s.class_obj else None,
                "subject_id": s.subject_id,
                "subject_name": s.subject.subject_name if s.subject else None,
                "lecturer_id": s.lecturer_id,
                "lecturer_name": s.lecturer.full_name if s.lecturer else None,
                "start_time": s.start_time,
                "end_time": s.end_time,
                "status": s.status,
                "created_at": s.created_at,
                "attended_count": attended_count,
                "total_students": total_students or 10
            })
        return result

    def get_session_by_id(self, session_id: int) -> Optional[AttendanceSession]:
        return self.db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()

    def get_session_by_code(self, session_code: str) -> Optional[AttendanceSession]:
        return self.db.query(AttendanceSession).filter(AttendanceSession.session_code == session_code).first()

    def create_session(self, session_in: SessionCreate) -> AttendanceSession:
        existing = self.get_session_by_code(session_in.session_code)
        if existing:
            raise AttendanceException(
                status_code=400,
                error_code="SESSION_EXISTS",
                message=f"Mã buổi học {session_in.session_code} đã tồn tại."
            )
        new_session = AttendanceSession(
            session_code=session_in.session_code,
            class_id=session_in.class_id,
            subject_id=session_in.subject_id,
            lecturer_id=session_in.lecturer_id,
            start_time=session_in.start_time,
            end_time=session_in.end_time,
            status=session_in.status
        )
        self.db.add(new_session)
        self.db.commit()
        self.db.refresh(new_session)
        return new_session

    def update_session_status(self, session_id: int, new_status: str) -> AttendanceSession:
        session = self.get_session_by_id(session_id)
        if not session:
            raise AttendanceException(status_code=404, error_code="NOT_FOUND", message="Không tìm thấy buổi học.")
        session.status = new_status
        self.db.commit()
        self.db.refresh(session)
        return session
