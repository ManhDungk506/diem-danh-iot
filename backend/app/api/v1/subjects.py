from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.db.database import get_db
from app.models.subject import Subject
from app.models.user import User
from app.schemas.class_schema import SubjectCreate, SubjectResponse
from app.api.deps import require_admin, require_staff
from app.models.course import Course

router = APIRouter(prefix="/subjects", tags=["Subjects"])

@router.get("", response_model=List[SubjectResponse])
def get_subjects(db: Session = Depends(get_db), current_user: User = Depends(require_staff)):
    """Lấy danh sách các môn học / học phần."""
    query = db.query(Subject)
    if current_user.role == "lecturer":
        subjects = db.query(Course.subject_id).filter(Course.lecturer_id == current_user.id)
        query = query.filter(Subject.id.in_(subjects))
    return query.all()

@router.post("", response_model=SubjectResponse)
def create_subject(
    subject_in: SubjectCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Tạo mới môn học."""
    existing = db.query(Subject).filter(Subject.subject_code == subject_in.subject_code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Mã môn học đã tồn tại.")
    sub = Subject(
        subject_code=subject_in.subject_code,
        subject_name=subject_in.subject_name,
        credits=subject_in.credits,
        status=subject_in.status,
        description=subject_in.description
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


@router.put("/{item_id}", response_model=SubjectResponse)
def update_subject(item_id: int, data: SubjectCreate, db: Session = Depends(get_db),
                 actor: User = Depends(require_admin)):
    item = db.get(Subject, item_id)
    if item is None:
        raise HTTPException(404, detail="Không tìm thấy danh mục.")
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.commit()
    return item
