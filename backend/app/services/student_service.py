import os
import time
import base64
import cv2
import numpy as np
from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy.orm import Session, selectinload
from sqlalchemy.exc import IntegrityError
from app.models.enrollment import Enrollment
from fastapi import UploadFile

from app.core.config import settings
from app.models.student import Student
from app.models.face_profile import FaceProfile
from app.models.class_model import ClassModel
from app.schemas.student import StudentCreate, StudentUpdate
from app.ai.face_detector import FaceDetector
from app.ai.face_embedder import FaceEmbedder
from app.ai.image_quality import check_image_quality
from app.core.exceptions import AttendanceException

class StudentService:
    def __init__(
        self,
        db: Session,
        detector: Optional[FaceDetector] = None,
        embedder: Optional[FaceEmbedder] = None
    ):
        self.db = db
        self.detector = detector
        self.embedder = embedder
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    def get_students(
        self,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        class_id: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        query = self.db.query(Student)
        if search:
            search_term = f"%{search}%"
            query = query.filter((Student.mssv.like(search_term)) | (Student.full_name.like(search_term)))
        if class_id:
            query = query.filter(Student.class_id == class_id)
            
        students = query.options(selectinload(Student.face_profile), selectinload(Student.student_class)).order_by(Student.mssv).offset(skip).limit(limit).all()
        result = []
        for s in students:
            result.append({
                "id": s.id,
                "mssv": s.mssv,
                "card_uid": s.card_uid,
                "full_name": s.full_name,
                "email": s.email,
                "class_id": s.class_id,
                "class_code": s.student_class.class_code if s.student_class else None,
                "class_name": s.student_class.class_name if s.student_class else None,
                "status": s.status,
                "created_at": s.created_at,
                "has_face_registered": s.face_profile is not None and s.face_profile.registration_status == "active"
            })
        return result

    def get_student_by_id(self, student_id: int) -> Optional[Student]:
        return self.db.query(Student).filter(Student.id == student_id).first()

    def get_student_by_mssv(self, mssv: str) -> Optional[Student]:
        return self.db.query(Student).filter(Student.mssv == mssv).first()

    def create_student(self, student_in: StudentCreate) -> Student:
        existing = self.get_student_by_mssv(student_in.mssv)
        if existing:
            raise AttendanceException(
                status_code=400,
                error_code="MSSV_EXISTS",
                message=f"MSSV {student_in.mssv} đã tồn tại trong hệ thống."
            )
        return self._save(Student(**student_in.model_dump()))

    def _save(self, student: Student) -> Student:
        if student.class_id is not None and not self.db.get(ClassModel, student.class_id):
            raise AttendanceException(message="Lớp học không tồn tại.")
        self.db.add(student)
        try:
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
            raise AttendanceException(409, "STUDENT_CONFLICT", "MSSV, email hoặc UID thẻ đã được sử dụng.")
        self.db.refresh(student)
        return student

    def update_student(self, student_id: int, student_in: StudentUpdate) -> Student:
        student = self.get_student_by_id(student_id)
        if not student:
            raise AttendanceException(status_code=404, error_code="NOT_FOUND", message="Không tìm thấy sinh viên.")
            
        for key, value in student_in.model_dump(exclude_unset=True).items():
            if value is not None or key == "card_uid":
                setattr(student, key, value)
        return self._save(student)

    def delete_student(self, student_id: int) -> bool:
        student = self.get_student_by_id(student_id)
        if not student:
            return False
        self.db.query(Enrollment).filter_by(student_id=student.id).delete()
        self.db.delete(student)
        self.db.commit()
        return True

    def register_face_from_image(
        self,
        student_id: int,
        image_bytes: bytes,
        filename_prefix: str,
        registered_by_user_id: Optional[int] = None
    ) -> FaceProfile:
        """
        Đăng ký ảnh khuôn mặt tham chiếu cho sinh viên:
        1. Giải mã mảng numpy ảnh
        2. Kiểm tra chất lượng (Laplacian, độ sáng)
        3. Phát hiện khuôn mặt (YuNet) - Yêu cầu chính xác 1 khuôn mặt
        4. Trích xuất vector đặc trưng 128 chiều (SFace)
        5. Lưu file ảnh vào thư mục an toàn
        6. Lưu vector đặc trưng JSON vào database bảng face_profiles
        """
        student = self.get_student_by_id(student_id)
        if not student:
            raise AttendanceException(status_code=404, error_code="STUDENT_NOT_FOUND", message="Không tìm thấy sinh viên.")
            
        # 1. Giải mã ảnh
        nparr = np.frombuffer(image_bytes, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if image is None:
            raise AttendanceException(status_code=400, error_code="INVALID_IMAGE", message="Không thể giải mã file ảnh tải lên.")
            
        # 2. Kiểm tra chất lượng
        is_ok, quality_err = check_image_quality(image)
        if not is_ok:
            raise AttendanceException(status_code=400, error_code="LOW_QUALITY", message=quality_err)
            
        # 3. Phát hiện khuôn mặt
        self.detector = self.detector or FaceDetector()
        self.embedder = self.embedder or FaceEmbedder()
        det_status, face_info, det_err = self.detector.detect_faces(image)
        if det_status != "SUCCESS":
            raise AttendanceException(status_code=400, error_code=det_status, message=det_err)
            
        # 4. Trích xuất vector đặc trưng SFace
        embedding = self.embedder.extract_embedding(image, face_info)
        embedding_json = self.embedder.embedding_to_json(embedding)
        
        # 5. Lưu ảnh gốc an toàn
        safe_filename = f"{student.mssv}_{int(time.time())}.jpg"
        save_path = os.path.join(settings.UPLOAD_DIR, safe_filename)
        cv2.imwrite(save_path, image)
        
        # 6. Lưu / cập nhật bảng face_profiles
        face_profile = self.db.query(FaceProfile).filter(FaceProfile.student_id == student.id).first()
        if not face_profile:
            face_profile = FaceProfile(
                student_id=student.id,
                image_reference=save_path,
                embedding=embedding_json,
                model_name="SFace",
                model_version="2021dec",
                registration_status="active",
                registered_by=registered_by_user_id
            )
            self.db.add(face_profile)
        else:
            face_profile.image_reference = save_path
            face_profile.embedding = embedding_json
            face_profile.registration_status = "active"
            face_profile.registered_by = registered_by_user_id
            
        self.db.commit()
        self.db.refresh(face_profile)
        return face_profile
