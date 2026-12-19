import base64
import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import List, Optional
from pydantic import BaseModel

from app.db.database import get_db
from app.models.user import User
from app.schemas.student import StudentCreate, StudentUpdate, StudentResponse, StudentDetailResponse
from app.schemas.face_profile import FaceProfileResponse, FaceProfileStatus, FacePreviewCheckResponse
from app.services.student_service import StudentService
from app.api.deps import assigned_courses, assigned_students, check_student_access, require_admin, require_staff

router = APIRouter(prefix="/students", tags=["Students"])


class Base64FaceRegisterRequest(BaseModel):
    image_base64: str
    append: bool = False


def _decode_base64_image(raw_b64: str) -> bytes:
    img_b64 = raw_b64
    if "," in img_b64:
        img_b64 = img_b64.split(",", 1)[1]
    try:
        return base64.b64decode(img_b64, validate=True)
    except Exception:
        raise HTTPException(
            status_code=400,
            detail={"error_code": "INVALID_IMAGE", "message": "Dữ liệu ảnh Base64 không hợp lệ."},
        )


@router.get("", response_model=List[StudentResponse])
def get_students(
    skip: int = 0,
    limit: int = 100,
    search: Optional[str] = None,
    class_id: Optional[int] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Lấy danh sách sinh viên có tìm kiếm và phân trang."""
    service = StudentService(db)
    student_ids = assigned_students(db, current_user) if current_user.role == "lecturer" else None
    return service.get_students(skip=skip, limit=limit, search=search, class_id=class_id, student_ids=student_ids)


@router.post("", response_model=StudentResponse)
def create_student(
    student_in: StudentCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Tạo mới hồ sơ sinh viên."""
    service = StudentService(db)
    student = service.create_student(student_in)
    return StudentService.serialize_student(student)


@router.get("/{student_id}", response_model=StudentDetailResponse)
def get_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    check_student_access(db, current_user, student_id)
    """Lấy thông tin chi tiết một sinh viên kèm học phần và ảnh khuôn mặt."""
    service = StudentService(db)
    student = service.get_student_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")
    data = StudentService.serialize_student(student, include_face_profile=current_user.role == "admin", include_details=True)
    if current_user.role == "lecturer":
        course_ids = {course_id for course_id, in assigned_courses(db, current_user)}
        data["enrolled_courses"] = [item for item in data["enrolled_courses"] if item["course_id"] in course_ids]
    return data

@router.put("/{student_id}", response_model=StudentResponse)
def update_student(
    student_id: int,
    student_in: StudentUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Cập nhật thông tin sinh viên."""
    service = StudentService(db)
    student = service.update_student(student_id, student_in)
    return StudentService.serialize_student(student)

@router.delete("/{student_id}")
def delete_student(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin)
):
    """Xóa sinh viên khỏi hệ thống."""
    service = StudentService(db)
    success = service.delete_student(student_id)
    if not success:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên để xóa.")
    return {"message": "Đã xóa sinh viên thành công."}

@router.post("/{student_id}/face-profile/preview", response_model=FacePreviewCheckResponse)
async def preview_face_profile_upload(
    student_id: int,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Kiểm tra trước chất lượng ảnh và nhận diện khuôn mặt YuNet (không lưu DB)."""
    service = StudentService(db)
    if not service.get_student_by_id(student_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, detail="Ảnh đăng ký vượt quá 5 MB.")
    return service.preview_face_quality(content)


@router.post("/{student_id}/face-profile/preview/base64", response_model=FacePreviewCheckResponse)
def preview_face_profile_base64(
    student_id: int,
    data: Base64FaceRegisterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Kiểm tra trước chất lượng ảnh webcam Base64 bằng YuNet (không lưu DB)."""
    service = StudentService(db)
    if not service.get_student_by_id(student_id):
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")
    img_bytes = _decode_base64_image(data.image_base64)
    return service.preview_face_quality(img_bytes)


@router.post("/{student_id}/face-profile", response_model=FaceProfileResponse)
async def register_face_profile_upload(
    student_id: int,
    file: UploadFile = File(...),
    append: bool = Query(False, description="True để thêm góc chụp tham chiếu (tối đa 3 ảnh)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Đăng ký ảnh khuôn mặt tham chiếu thông qua upload file ảnh."""
    service = StudentService(db)
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, detail="Ảnh đăng ký vượt quá 5 MB.")
    return service.register_face_from_image(
        student_id=student_id,
        image_bytes=content,
        filename_prefix="upload",
        registered_by_user_id=current_user.id,
        append=append,
    )


@router.post("/{student_id}/face-profile/base64", response_model=FaceProfileResponse)
def register_face_profile_base64(
    student_id: int,
    data: Base64FaceRegisterRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Đăng ký ảnh khuôn mặt chụp trực tiếp từ webcam qua Base64."""
    service = StudentService(db)
    img_bytes = _decode_base64_image(data.image_base64)
    return service.register_face_from_image(
        student_id=student_id,
        image_bytes=img_bytes,
        filename_prefix="webcam",
        registered_by_user_id=current_user.id,
        append=data.append,
    )


@router.delete("/{student_id}/face-profile")
def delete_face_profile(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Xóa toàn bộ hồ sơ khuôn mặt và ảnh tham chiếu của sinh viên."""
    return StudentService(db).delete_face_profile(student_id)


@router.delete("/{student_id}/face-profile/references/{ref_id}")
def delete_face_reference_image(
    student_id: int,
    ref_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Xóa 1 ảnh tham chiếu và tính lại vector khuôn mặt trung bình."""
    return StudentService(db).delete_face_reference(student_id, ref_id)


@router.get("/{student_id}/face-profile/image")
def get_primary_face_profile_image(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    check_student_access(db, current_user, student_id)
    """Trả ảnh khuôn mặt tham chiếu chính của sinh viên phục vụ đối chiếu (chỉ Admin/Giảng viên)."""
    img_path = StudentService(db).get_primary_face_image_path(student_id)
    return FileResponse(img_path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/{student_id}/face-profile/references/{ref_id}/image")
def get_face_reference_image(
    student_id: int,
    ref_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    check_student_access(db, current_user, student_id)
    """Trả ảnh tham chiếu đã đăng ký (chỉ Admin/Giảng viên được xem)."""
    img_path = StudentService(db).get_reference_image_path(student_id, ref_id)
    if not os.path.isfile(img_path):
        raise HTTPException(status_code=404, detail="Không tìm thấy file ảnh.")
    return FileResponse(img_path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/{student_id}/face-profile/status", response_model=FaceProfileStatus)
def get_face_profile_status(
    student_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    check_student_access(db, current_user, student_id)
    """Kiểm tra trạng thái đăng ký khuôn mặt của sinh viên."""
    service = StudentService(db)
    student = service.get_student_by_id(student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy sinh viên.")

    fp = student.face_profile
    refs = getattr(student, "face_reference_images", []) or []
    has_profile = fp is not None and fp.registration_status == "active"
    return {
        "student_id": student.id,
        "mssv": student.mssv,
        "has_profile": has_profile,
        "status": fp.registration_status if fp else "not_registered",
        "model_name": fp.model_name if fp else None,
        "reference_count": len(refs) if refs else (1 if has_profile else 0),
        "updated_at": fp.updated_at if fp else None,
    }
