from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List, Optional

from app.db.database import get_db
from app.models.user import User
from app.schemas.attendance_session import SessionCreate, SessionStatusUpdate, SessionResponse
from app.services.session_service import SessionService
from app.api.deps import get_current_user

router = APIRouter(prefix="/sessions", tags=["Attendance Sessions"])

@router.get("", response_model=List[SessionResponse])
def get_sessions(
    skip: int = 0,
    limit: int = 100,
    status: Optional[str] = None,
    db: Session = Depends(get_db)
):
    """Lấy danh sách các buổi học/điểm danh."""
    service = SessionService(db)
    return service.get_sessions(skip=skip, limit=limit, status=status)

@router.post("", response_model=SessionResponse)
def create_session(
    session_in: SessionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Tạo mới một buổi điểm danh."""
    service = SessionService(db)
    return service.create_session(session_in)

@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: int, db: Session = Depends(get_db)):
    """Lấy thông tin chi tiết một buổi học."""
    service = SessionService(db)
    session = service.get_session_by_id(session_id)
    if not session:
        raise HTTPException(status_code=404, detail="Không tìm thấy buổi học.")
    return session

@router.patch("/{session_id}/status", response_model=SessionResponse)
def update_session_status(
    session_id: int,
    status_update: SessionStatusUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Cập nhật trạng thái buổi học (pending, active, closed)."""
    service = SessionService(db)
    return service.update_session_status(session_id, status_update.status)
