from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.db.database import get_db
from app.models.class_model import ClassModel
from app.models.student import Student
from app.schemas.class_schema import ClassCreate, ClassResponse
from app.models.user import User
from app.api.deps import assigned_courses, assigned_students, require_admin, require_staff
from app.models.course import Course

router = APIRouter(prefix="/classes", tags=["Classes"])

@router.get("", response_model=List[ClassResponse])
def get_classes(db: Session = Depends(get_db), current_user: User = Depends(require_staff)):
    """Lấy danh sách các lớp học cùng số lượng sinh viên."""
    query = db.query(ClassModel)
    student_query = db.query(Student)
    if current_user.role == "lecturer":
        assigned_class_ids = db.query(Course.class_id).filter(Course.id.in_(assigned_courses(db, current_user)))
        student_query = student_query.filter(Student.id.in_(assigned_students(db, current_user)))
        query = query.filter(
            ClassModel.id.in_(assigned_class_ids) | ClassModel.id.in_(student_query.with_entities(Student.class_id))
        )
    classes = query.all()
    result = []
    for c in classes:
        st_count = student_query.filter(Student.class_id == c.id).count()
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

@router.post("", response_model=ClassResponse)
def create_class(
    class_in: ClassCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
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


@router.put("/{item_id}", response_model=ClassResponse)
def update_class(item_id: int, data: ClassCreate, db: Session = Depends(get_db),
                 actor: User = Depends(require_admin)):
    item = db.get(ClassModel, item_id)
    if item is None:
        raise HTTPException(404, detail="Không tìm thấy danh mục.")
    for key, value in data.model_dump().items():
        setattr(item, key, value)
    db.commit()
    return item
