from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_admin
from app.db.database import get_db
from app.models import User
from app.schemas.attendance_session import SessionCreate, SessionStatusUpdate, SessionResponse
from app.services.session_service import SessionService, check_owner
from app.models import AttendanceSession

router = APIRouter(prefix="/sessions", tags=["Attendance Sessions"])


@router.get("", response_model=list[SessionResponse])
def get_sessions(skip: int = Query(0, ge=0), limit: Optional[int] = Query(None, ge=1),
                 status: Optional[Literal["active", "pending", "closed"]] = None,
                 week: Optional[date] = None, db: Session = Depends(get_db),
                 user: User = Depends(get_current_user)):
    lecturer_id = None if user.role == "admin" else user.id
    return SessionService(db).get_sessions(skip, limit, status, week, lecturer_id=lecturer_id)


@router.post("", response_model=SessionResponse)
def create_session(session_in: SessionCreate, db: Session = Depends(get_db),
                   user: User = Depends(require_admin)):
    return SessionService(db).create_session(session_in, user)


@router.get("/{session_id}", response_model=SessionResponse)
def get_session(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    session = db.get(AttendanceSession, session_id)
    if session:
        check_owner(session, user)
    return SessionService(db).detail(session_id)


@router.get("/{session_id}/roster")
def get_roster(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return SessionService(db).attendance_list(session_id, user)


@router.post("/{session_id}/open-early", response_model=SessionResponse)
def open_early(session_id: int, db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return SessionService(db).open_early(session_id, user)


@router.patch("/{session_id}/status", response_model=SessionResponse)
def update_session_status(session_id: int, status_update: SessionStatusUpdate,
                          db: Session = Depends(get_db), user: User = Depends(get_current_user)):
    return SessionService(db).close(session_id, user, status_update.confirm_incomplete)
