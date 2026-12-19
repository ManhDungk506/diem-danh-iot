from app.api.deps import require_admin
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.db.database import get_db
from app.models.class_model import ClassModel
from app.models.student import Student
from app.schemas.class_schema import ClassCreate, ClassResponse

router = APIRouter(prefix="/classes", tags=["Classes"])

@router.get("", response_model=List[ClassResponse])
def get_classes(db: Session = Depends(get_db)):
    """Lấy danh sách các lớp học cùng số lượng sinh viên."""
    classes = db.query(ClassModel).all()
    result = []
    for c in classes:
        st_count = db.query(Student).filter(Student.class_id == c.id).count()
        result.append({
            "id": c.id,
            "class_code": c.class_code,
            "class_name": c.class_name,
            "academic_year": c.academic_year,
            "status": c.status,
            "created_at": c.created_at,
            "student_count": st_count
        })
    return result

@router.post("", dependencies=[Depends(require_admin)], response_model=ClassResponse)
def create_class(class_in: ClassCreate, db: Session = Depends(get_db)):
    """Tạo mới một lớp học."""
    existing = db.query(ClassModel).filter(ClassModel.class_code == class_in.class_code).first()
    if existing:
        raise HTTPException(status_code=400, detail="Mã lớp học đã tồn tại.")
    new_class = ClassModel(
        class_code=class_in.class_code,
        class_name=class_in.class_name,
        academic_year=class_in.academic_year,
        status=class_in.status
    )
    db.add(new_class)
    db.commit()
    db.refresh(new_class)
    return new_class
