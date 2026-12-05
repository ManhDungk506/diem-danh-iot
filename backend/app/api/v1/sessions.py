from datetime import date
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db.database import get_db
from app.models.user import User
from app.schemas.attendance_session import (
    SessionCreate, SessionStatusUpdate, SessionResponse, SessionRosterResponse
)
from app.services.session_service import SessionService
from app.api.deps import get_current_user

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
    db: Session = Depends(get_db),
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
    )


@router.post("", response_model=SessionResponse)
def create_session(
    session_in: SessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Tạo mới một buổi điểm danh."""
    service = SessionService(db)
    return service.create_session(session_in, default_lecturer_id=current_user.id)


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: int, db: Session = Depends(get_db)):
    """Lấy thông tin chi tiết một buổi học."""
    service = SessionService(db)
    return service.get_session_detail(session_id)


@router.get("/{session_id}/roster", response_model=SessionRosterResponse)
def get_session_roster(session_id: int, db: Session = Depends(get_db)):
    """Lấy bảng tổng hợp điểm danh sinh viên trong buổi học (Đúng giờ, Đi muộn, Chưa điểm danh, Vắng)."""
    service = SessionService(db)
    return service.get_session_roster(session_id)


@router.patch("/{session_id}/status", response_model=SessionResponse)
def update_session_status(
    session_id: int,
    status_update: SessionStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Cập nhật trạng thái buổi học (pending, active, closed)."""
    service = SessionService(db)
    return service.update_session_status(session_id, status_update.status)
