from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db.database import get_db
from app.models.user import User
from app.schemas.attendance_session import (
    AttendanceAdjustment, SessionCreate, SessionStatusUpdate, SessionResponse, SessionRosterResponse
)
from app.services.session_service import SessionService
from app.api.deps import check_session_access, require_staff

router = APIRouter(prefix="/sessions", tags=["Attendance Sessions"])


@router.get("", response_model=List[SessionResponse])
def get_sessions(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    subject_id: Optional[int] = None,
    class_id: Optional[int] = None,
    course_id: Optional[int] = None,
    session_date: Optional[date] = Query(None, description="Lọc theo ngày (YYYY-MM-DD)"),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    student_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Lấy danh sách buổi học có hỗ trợ lọc theo môn, lớp, học phần, ngày và trạng thái."""
    service = SessionService(db)
    return service.get_sessions(
        skip=skip,
        limit=limit,
        status=status,
        subject_id=subject_id,
        class_id=class_id,
        course_id=course_id,
        session_date=session_date,
        actor=current_user,
        date_from=date_from, date_to=date_to, student_id=student_id,
    )


@router.post("", response_model=SessionResponse)
def create_session(
    session_in: SessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Tạo mới một buổi điểm danh."""
    service = SessionService(db)
    return service.create_session(session_in, default_lecturer_id=current_user.id, actor=current_user)


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_staff)):
    """Lấy thông tin chi tiết một buổi học."""
    check_session_access(db, current_user, session_id)
    service = SessionService(db)
    return service.get_session_detail(session_id)


@router.get("/{session_id}/roster", response_model=SessionRosterResponse)
def get_session_roster(session_id: int, db: Session = Depends(get_db), current_user: User = Depends(require_staff)):
    """Lấy bảng tổng hợp điểm danh sinh viên trong buổi học (Đúng giờ, Đi muộn, Chưa điểm danh, Vắng)."""
    check_session_access(db, current_user, session_id)
    service = SessionService(db)
    return service.get_session_roster(session_id)


@router.patch("/{session_id}/status", response_model=SessionResponse)
def update_session_status(
    session_id: int,
    status_update: SessionStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Cập nhật trạng thái buổi học (pending, active, closed)."""
    service = SessionService(db)
    check_session_access(db, current_user, session_id)
    return service.update_session_status(session_id, status_update.status, actor_user=current_user)


@router.patch("/{session_id}/roster/{student_id}", response_model=SessionRosterResponse)
def adjust_attendance(
    session_id: int,
    student_id: int,
    payload: AttendanceAdjustment,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    check_session_access(db, current_user, session_id)
    return SessionService(db).adjust_attendance(session_id, student_id, payload.status, payload.reason, current_user)
