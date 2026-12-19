import json

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.security import get_password_hash
from app.db.database import get_db
from app.models.operations import SystemAuditLog
from app.models.user import User
from app.schemas.user import UserResponse

router = APIRouter(prefix="/administration", tags=["Administration"], dependencies=[Depends(require_admin)])


class LecturerCreate(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.-]+$")
    full_name: str = Field(min_length=1, max_length=100)
    email: str = Field(min_length=3, max_length=100)
    password: str = Field(min_length=8, max_length=72)


class LecturerUpdate(BaseModel):
    full_name: str | None = Field(None, min_length=1, max_length=100)
    email: str | None = Field(None, min_length=3, max_length=100)
    password: str | None = Field(None, min_length=8, max_length=72)
    is_active: bool | None = None


def audit(db, actor, action, target_id, details):
    db.add(SystemAuditLog(actor_id=actor.id, action=action, target_id=target_id,
                          details=json.dumps(details, ensure_ascii=False)))


@router.get("/lecturers", response_model=list[UserResponse])
def list_lecturers(db: Session = Depends(get_db)):
    return db.query(User).filter_by(role="lecturer").order_by(User.full_name, User.id).all()


@router.post("/lecturers", status_code=201, response_model=UserResponse)
def create_lecturer(payload: LecturerCreate, db: Session = Depends(get_db), actor: User = Depends(require_admin)):
    if db.query(User.id).filter(or_(User.username == payload.username, User.email == payload.email)).first():
        raise HTTPException(409, detail="Tên đăng nhập hoặc email đã được sử dụng.")
    user = User(**payload.model_dump(exclude={"password"}), role="lecturer",
                password_hash=get_password_hash(payload.password))
    db.add(user)
    db.flush()
    audit(db, actor, "lecturer_created", user.id, {"username": user.username})
    db.commit()
    return user


@router.patch("/lecturers/{user_id}", response_model=UserResponse)
def update_lecturer(user_id: int, payload: LecturerUpdate, db: Session = Depends(get_db),
                    actor: User = Depends(require_admin)):
    user = db.query(User).filter_by(id=user_id, role="lecturer").first()
    if user is None:
        raise HTTPException(404, detail="Không tìm thấy tài khoản giảng viên.")
    changes = payload.model_dump(exclude_none=True)
    password = changes.pop("password", None)
    for field, value in changes.items():
        setattr(user, field, value)
    if password:
        user.password_hash = get_password_hash(password)
    audit(db, actor, "lecturer_updated", user.id,
          {"fields": list(changes), "password_changed": bool(password)})
    db.commit()
    return user


@router.get("/audit-logs")
def list_system_audit(db: Session = Depends(get_db), limit: int = Query(100, ge=1, le=500)):
    entries = (
        db.query(SystemAuditLog, User.username)
        .join(User, User.id == SystemAuditLog.actor_id)
        .order_by(SystemAuditLog.id.desc()).limit(limit).all()
    )
    return [{"id": item.id, "actor": actor, "action": item.action, "target_id": item.target_id,
             "details": json.loads(item.details), "created_at": item.created_at} for item, actor in entries]
