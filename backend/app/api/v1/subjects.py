from app.api.deps import require_admin
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.db.database import get_db
from app.models.subject import Subject
from app.schemas.class_schema import SubjectCreate, SubjectResponse
from app.services.course_service import remove_course

router = APIRouter(prefix="/subjects", tags=["Subjects"])

@router.get("", response_model=List[SubjectResponse])
def get_subjects(db: Session = Depends(get_db)):
    """Lấy danh sách các môn học / học phần."""
    return db.query(Subject).filter_by(is_archived=False).all()

@router.post("", dependencies=[Depends(require_admin)], response_model=SubjectResponse)
def create_subject(subject_in: SubjectCreate, db: Session = Depends(get_db)):
    """Tạo mới môn học."""
    existing = db.query(Subject).filter(Subject.subject_code == subject_in.subject_code).with_for_update().first()
    if existing:
        if existing.is_archived and existing.subject_name == subject_in.subject_name:
            existing.is_archived = False
            db.commit()
            return existing
        raise HTTPException(status_code=400, detail="Mã môn học đã tồn tại.")
    sub = Subject(
        subject_code=subject_in.subject_code,
        subject_name=subject_in.subject_name,
        description=subject_in.description
    )
    db.add(sub)
    db.commit()
    db.refresh(sub)
    return sub


@router.delete("/{subject_id}", dependencies=[Depends(require_admin)])
def delete_subject(subject_id: int, db: Session = Depends(get_db)):
    """Xóa môn khỏi danh mục và hủy các buổi chưa bắt đầu ở mọi học kỳ."""
    return remove_course(db, subject_id)
