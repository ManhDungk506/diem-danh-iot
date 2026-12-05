import base64
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, Body
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from app.db.database import get_db
from app.models.user import User
from app.schemas.student import StudentCreate, StudentUpdate, StudentResponse, StudentDetailResponse
from app.schemas.face_profile import FaceProfileResponse, FaceProfileStatus
from app.services.student_service import StudentService
from app.api.deps import get_current_user

router = APIRouter(prefix="/students", tags=["Students"])

class Base64FaceRegisterRequest(BaseModel):
    image_base64: str

@router.get("", response_model=List[StudentResponse])
def get_students(
    skip: int = 0,
    limit: int = 100,
    search: Optional[str] = None,
    class_id: Optional[int] = None,
    db: Session = Depends(get_db)
):
    """Lấy danh sách sinh viên có tìm kiếm và phân trang."""
    service = StudentService(db)
    return service.get_students(skip=skip, limit=limit, search=search, class_id=class_id)

@router.post("", response_model=StudentResponse)
def create_student(
    student_in: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Tạo mới hồ sơ sinh viên."""
    service = StudentService(db)
    student = service.create_student(student_in)
    return StudentService.serialize_student(student)

@router.get("/{student_id}", response_model=StudentDetailResponse)
def get_student(student_id: int, db: Session = Depends(get_db)):
    """Lấy thông tin chi tiết một sinh viên."""
    service = StudentService(db)
    student = service.get_student_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")
    return StudentService.serialize_student(student, include_face_profile=True)

@router.put("/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    student_in: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Cập nhật thông tin sinh viên."""
    service = StudentService(db)
    student = service.update_student(student_id, student_in)
    return StudentService.serialize_student(student)

@router.delete("/{student_id}")
def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Xóa sinh viên khỏi hệ thống."""
    service = StudentService(db)
    success = service.delete_student(student_id)
    if not success:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên để xóa.")
    return {"message": "Đã xóa sinh viên thành công."}

@router.post("/{student_id}/face-profile", response_model=FaceProfileResponse)
async def register_face_profile_upload(
    student_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Đăng ký ảnh khuôn mặt tham chiếu thông qua upload file ảnh."""
    service = StudentService(db)
    content = await file.read()
    profile = service.register_face_from_image(
        student_id=student_id,
        image_bytes=content,
        filename_prefix="upload",
        registered_by_user_id=current_user.id
    )
    return profile

@router.post("/{student_id}/face-profile/base64", response_model=FaceProfileResponse)
def register_face_profile_base64(
    student_id: int,
    data: Base64FaceRegisterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Đăng ký ảnh khuôn mặt chụp trực tiếp từ webcam qua Base64."""
    service = StudentService(db)
    img_b64 = data.image_base64
    if "," in img_b64:
        img_b64 = img_b64.split(",")[1]
    img_bytes = base64.b64decode(img_b64)
    profile = service.register_face_from_image(
        student_id=student_id,
        image_bytes=img_bytes,
        filename_prefix="webcam",
        registered_by_user_id=current_user.id
    )
    return profile

@router.get("/{student_id}/face-profile/status", response_model=FaceProfileStatus)
def get_face_profile_status(student_id: int, db: Session = Depends(get_db)):
    """Kiểm tra trạng thái đăng ký khuôn mặt của sinh viên."""
    service = StudentService(db)
    student = service.get_student_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")
    
    fp = student.face_profile
    return {
        "student_id": student.id,
        "mssv": student.mssv,
        "has_profile": fp is not None and fp.registration_status == "active",
        "status": fp.registration_status if fp else "not_registered",
        "model_name": fp.model_name if fp else None,
        "updated_at": fp.updated_at if fp else None
    }
