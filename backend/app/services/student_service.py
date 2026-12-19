import os
from pathlib import Path
from uuid import uuid4
import time
import base64
import cv2
import numpy as np
from typing import Optional, List, Dict, Any, Tuple
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError
from fastapi import UploadFile

from app.core.config import settings
from app.core.ai_runtime import read_ai_parameters
from app.models.student import Student
from app.models.face_profile import FaceProfile
from app.models.face_reference_image import FaceReferenceImage
from app.models.class_model import ClassModel
from app.schemas.student import StudentCreate, StudentUpdate
from app.ai.face_detector import FaceDetector
from app.ai.face_embedder import FaceEmbedder
from app.ai.image_quality import analyze_image_quality, check_image_quality
from app.core.exceptions import AttendanceException

MAX_FACE_REFERENCES = 3

class StudentService:
    def __init__(
        self,
        db: Session,
        detector: Optional[FaceDetector] = None,
        embedder: Optional[FaceEmbedder] = None
    ):
        self.db = db
        self._detector = detector
        self._embedder = embedder
        os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

    @property
    def detector(self) -> FaceDetector:
        if self._detector is None:
            self._detector = FaceDetector()
        return self._detector

    @property
    def embedder(self) -> FaceEmbedder:
        if self._embedder is None:
            self._embedder = FaceEmbedder()
        return self._embedder

    @staticmethod
    def serialize_student(
        s: Student,
        include_face_profile: bool = False,
        include_details: bool = False,
    ) -> Dict[str, Any]:
        cards = getattr(s, "rfid_cards", []) or []
        active_card = next((c for c in cards if c.status == "active"), None)
        if not active_card:
            locked_or_latest = sorted(cards, key=lambda c: c.id, reverse=True)
            active_card = locked_or_latest[0] if locked_or_latest else None

        refs = getattr(s, "face_reference_images", []) or []
        has_face = s.face_profile is not None and s.face_profile.registration_status == "active"
        ref_count = len(refs) if refs else (1 if has_face else 0)

        data = {
            "id": s.id,
            "mssv": s.mssv,
            "full_name": s.full_name,
            "email": s.email,
            "class_id": s.class_id,
            "class_code": s.student_class.class_code if s.student_class else None,
            "class_name": s.student_class.class_name if s.student_class else None,
            "status": s.status,
            "created_at": s.created_at,
            "has_face_registered": has_face,
            "face_reference_count": ref_count,
            "active_card_uid": active_card.card_uid if active_card else None,
            "active_card_status": active_card.status if active_card else None,
        }
        if include_face_profile:
            data["face_profile"] = s.face_profile
        if include_details:
            ref_items = []
            for r in refs:
                ref_items.append({
                    "id": r.id,
                    "student_id": r.student_id,
                    "source_type": r.source_type,
                    "sharpness": r.sharpness,
                    "brightness": r.brightness,
                    "det_confidence": r.det_confidence,
                    "image_url": f"/api/v1/students/{s.id}/face-profile/references/{r.id}/image",
                    "created_at": r.created_at,
                })
            data["reference_images"] = ref_items

            courses = []
            seen_course_keys = set()
            for enr in (getattr(s, "enrollments", []) or []):
                c = enr.course
                subj = c.subject if c else enr.subject
                key = (c.id if c else None, subj.id if subj else None)
                if key in seen_course_keys:
                    continue
                seen_course_keys.add(key)
                courses.append({
                    "enrollment_id": enr.id,
                    "course_id": c.id if c else None,
                    "course_code": c.course_code if c else None,
                    "course_name": c.course_name if c else None,
                    "subject_code": subj.subject_code if subj else None,
                    "subject_name": subj.subject_name if subj else None,
                    "semester": c.semester if c else None,
                })
            data["enrolled_courses"] = courses
        return data

    def get_students(
        self,
        skip: int = 0,
        limit: int = 100,
        search: Optional[str] = None,
        class_id: Optional[int] = None,
        student_ids=None,
    ) -> List[Dict[str, Any]]:
        query = self.db.query(Student)
        if student_ids is not None:
            query = query.filter(Student.id.in_(student_ids))
        if search:
            search_term = f"%{search}%"
            query = query.filter((Student.mssv.like(search_term)) | (Student.full_name.like(search_term)))
        if class_id:
            query = query.filter(Student.class_id == class_id)
            
        students = query.offset(skip).limit(limit).all()
        return [self.serialize_student(s) for s in students]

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
        existing_email = self.db.query(Student).filter(Student.email == student_in.email).first()
        if existing_email:
            raise AttendanceException(
                status_code=400,
                error_code="EMAIL_EXISTS",
                message=f"Email {student_in.email} đã được sử dụng cho sinh viên khác."
            )
        new_student = Student(
            mssv=student_in.mssv,
            full_name=student_in.full_name,
            email=student_in.email,
            class_id=student_in.class_id,
            status=student_in.status
        )
        self.db.add(new_student)
        self.db.commit()
        self.db.refresh(new_student)
        return new_student

    def update_student(self, student_id: int, student_in: StudentUpdate) -> Student:
        student = self.get_student_by_id(student_id)
        if not student:
            raise AttendanceException(status_code=404, error_code="NOT_FOUND", message="Không tìm thấy sinh viên.")
            
        if student_in.full_name is not None:
            student.full_name = student_in.full_name
        if student_in.email is not None:
            student.email = student_in.email
        if student_in.class_id is not None:
            student.class_id = student_in.class_id
        if student_in.status is not None:
            student.status = student_in.status

        try:
            self.db.commit()
            self.db.refresh(student)
        except IntegrityError:
            self.db.rollback()
            raise AttendanceException(
                status_code=409,
                error_code="EMAIL_EXISTS",
                message="Email hoặc thông tin bị trùng với sinh viên khác.",
            )
        return student

    def delete_student(self, student_id: int) -> bool:
        student = self.get_student_by_id(student_id)
        if not student:
            return False
        student.status = "inactive"
        self.db.commit()
        return True

    def _safe_remove_face_file(self, path: Optional[str]) -> None:
        if not path:
            return
        try:
            abs_upload = os.path.abspath(settings.UPLOAD_DIR)
            abs_path = os.path.abspath(path)
            if abs_path.startswith(abs_upload) and os.path.isfile(abs_path):
                used_elsewhere = (
                    self.db.query(FaceReferenceImage)
                    .filter(FaceReferenceImage.image_reference == path)
                    .count()
                )
                if used_elsewhere == 0:
                    os.remove(abs_path)
        except Exception:
            pass

    def _compute_centroid_embedding(self, refs: List[FaceReferenceImage]) -> str:
        vecs = [
            np.array(self.embedder.json_to_embedding(r.embedding), dtype=np.float32)
            for r in refs
        ]
        mean_vec = np.mean(vecs, axis=0)
        norm = float(np.linalg.norm(mean_vec))
        if norm > 1e-8:
            mean_vec = mean_vec / norm
        return self.embedder.embedding_to_json(mean_vec)

    def preview_face_quality(self, image_bytes: bytes) -> Dict[str, Any]:
        """Kiểm tra chất lượng ảnh & phát hiện khuôn mặt (YuNet) mà chưa lưu vào DB."""
        nparr = np.frombuffer(image_bytes, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if image is None:
            return {
                "quality_ok": False,
                "face_ok": False,
                "blur_score": 0.0,
                "brightness": 0.0,
                "width": 0,
                "height": 0,
                "num_faces": 0,
                "det_confidence": None,
                "issue_code": "INVALID_IMAGE",
                "message": "Không thể giải mã file ảnh.",
            }

        thresholds = read_ai_parameters()
        q = analyze_image_quality(image, blur_threshold=thresholds["registration_blur_threshold"],
                                  min_brightness=thresholds["min_brightness"],
                                  max_brightness=thresholds["max_brightness"])
        if not q["is_valid"]:
            return {
                "quality_ok": False,
                "face_ok": False,
                "blur_score": q["blur_score"],
                "brightness": q["brightness"],
                "width": q["width"],
                "height": q["height"],
                "num_faces": 0,
                "det_confidence": None,
                "issue_code": q["quality_issue"],
                "message": q["reason"],
            }

        det_status, face_info, det_err = self.detector.detect_faces(image)
        if det_status != "SUCCESS":
            num_faces = 0 if det_status == "NO_FACE" else 2
            return {
                "quality_ok": True,
                "face_ok": False,
                "blur_score": q["blur_score"],
                "brightness": q["brightness"],
                "width": q["width"],
                "height": q["height"],
                "num_faces": num_faces,
                "det_confidence": None,
                "issue_code": det_status,
                "message": det_err or "Không phát hiện đúng 1 khuôn mặt hợp lệ.",
            }

        det_conf = round(float(face_info[-1]), 4) if face_info is not None and len(face_info) > 0 else None
        return {
            "quality_ok": True,
            "face_ok": True,
            "blur_score": q["blur_score"],
            "brightness": q["brightness"],
            "width": q["width"],
            "height": q["height"],
            "num_faces": 1,
            "det_confidence": det_conf,
            "issue_code": None,
            "message": f"Ảnh đạt chuẩn (độ nét {q['blur_score']}, độ sáng {q['brightness']}, tin cậy {det_conf}).",
        }

    def register_face_from_image(
        self,
        student_id: int,
        image_bytes: bytes,
        filename_prefix: str,
        registered_by_user_id: Optional[int] = None,
        append: bool = False,
    ) -> FaceProfile:
        """
        Đăng ký ảnh khuôn mặt tham chiếu cho sinh viên (hỗ trợ tối đa 3 ảnh để tính vector chuẩn):
        1. Giải mã mảng numpy ảnh
        2. Kiểm tra chất lượng (Laplacian >= 40, độ sáng 35..235)
        3. Phát hiện khuôn mặt (YuNet) - Yêu cầu chính xác 1 khuôn mặt
        4. Trích xuất vector đặc trưng 128 chiều (SFace)
        5. Lưu file ảnh vào thư mục an toàn & cập nhật face_reference_images + centroid face_profiles
        """
        student = self.get_student_by_id(student_id)
        if not student:
            raise AttendanceException(status_code=404, error_code="STUDENT_NOT_FOUND", message="Không tìm thấy sinh viên.")

        # 1. Giải mã ảnh
        nparr = np.frombuffer(image_bytes, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
        if image is None:
            raise AttendanceException(status_code=400, error_code="INVALID_IMAGE", message="Không thể giải mã file ảnh tải lên.")

        # 2. Kiểm tra chất lượng chi tiết
        thresholds = read_ai_parameters()
        q = analyze_image_quality(image, blur_threshold=thresholds["registration_blur_threshold"],
                                  min_brightness=thresholds["min_brightness"],
                                  max_brightness=thresholds["max_brightness"])
        if not q["is_valid"]:
            raise AttendanceException(status_code=400, error_code="LOW_QUALITY", message=q["reason"])

        # 3. Phát hiện khuôn mặt
        det_status, face_info, det_err = self.detector.detect_faces(image)
        if det_status != "SUCCESS":
            raise AttendanceException(status_code=400, error_code=det_status, message=det_err)

        # 4. Trích xuất vector đặc trưng SFace
        embedding = self.embedder.extract_embedding(image, face_info)
        embedding_json = self.embedder.embedding_to_json(embedding)
        det_conf = round(float(face_info[-1]), 4) if face_info is not None and len(face_info) > 0 else None

        face_profile = self.db.query(FaceProfile).filter(FaceProfile.student_id == student.id).first()
        existing_refs = (
            self.db.query(FaceReferenceImage)
            .filter(FaceReferenceImage.student_id == student.id)
            .order_by(FaceReferenceImage.id.asc())
            .all()
        )

        # Nếu sinh viên đã có FaceProfile trước khi nâng cấp multi-photo và đang append, giữ lại ảnh cũ
        if append and face_profile and not existing_refs:
            seed_ref = FaceReferenceImage(
                student_id=student.id,
                image_reference=face_profile.image_reference,
                embedding=face_profile.embedding,
                source_type="legacy",
                registered_by=face_profile.registered_by,
            )
            self.db.add(seed_ref)
            self.db.flush()
            existing_refs = [seed_ref]

        if append and len(existing_refs) >= MAX_FACE_REFERENCES:
            raise AttendanceException(
                status_code=400,
                error_code="MAX_REFERENCES_REACHED",
                message=f"Mỗi sinh viên lưu tối đa {MAX_FACE_REFERENCES} ảnh tham chiếu. Vui lòng xóa bớt ảnh cũ nếu muốn thêm.",
            )

        # 5. Lưu ảnh gốc an toàn
        safe_filename = f"{student.id}_{uuid4().hex}.jpg"
        save_path = os.path.join(settings.UPLOAD_DIR, safe_filename)
        try:
            encoded, jpeg = cv2.imencode(".jpg", image)
            if not encoded:
                raise OSError("JPEG encode failed")
            Path(save_path).write_bytes(jpeg.tobytes())
        except (OSError, cv2.error) as exc:
            Path(save_path).unlink(missing_ok=True)
            raise AttendanceException(503, "FACE_STORAGE_ERROR", "Không thể lưu ảnh khuôn mặt.") from exc

        old_paths_to_clean: List[str] = []
        if not append:
            for old_ref in existing_refs:
                old_paths_to_clean.append(old_ref.image_reference)
                self.db.delete(old_ref)
            if face_profile and face_profile.image_reference:
                old_paths_to_clean.append(face_profile.image_reference)
            self.db.flush()
            existing_refs = []

        source_type = "webcam" if "webcam" in filename_prefix else "upload"
        new_ref = FaceReferenceImage(
            student_id=student.id,
            image_reference=save_path,
            embedding=embedding_json,
            sharpness=q["blur_score"],
            brightness=q["brightness"],
            det_confidence=det_conf,
            source_type=source_type,
            registered_by=registered_by_user_id,
        )
        self.db.add(new_ref)
        self.db.flush()

        all_refs = existing_refs + [new_ref]
        centroid_json = self._compute_centroid_embedding(all_refs)

        # 6. Lưu / cập nhật bảng face_profiles
        if not face_profile:
            face_profile = FaceProfile(
                student_id=student.id,
                image_reference=save_path,
                embedding=centroid_json,
                model_name="SFace",
                model_version="2021dec",
                registration_status="active",
                registered_by=registered_by_user_id,
            )
            self.db.add(face_profile)
        else:
            if not append:
                face_profile.image_reference = save_path
            face_profile.embedding = centroid_json
            face_profile.registration_status = "active"
            face_profile.registered_by = registered_by_user_id

        try:
            self.db.commit()
        except Exception:
            self.db.rollback()
            Path(save_path).unlink(missing_ok=True)
            raise
        self.db.refresh(face_profile)

        for p in old_paths_to_clean:
            if p != save_path:
                self._safe_remove_face_file(p)

        setattr(face_profile, "reference_count", len(all_refs))
        setattr(face_profile, "blur_score", q["blur_score"])
        setattr(face_profile, "brightness", q["brightness"])
        return face_profile

    def delete_face_reference(self, student_id: int, ref_id: int) -> Dict[str, Any]:
        student = self.get_student_by_id(student_id)
        if not student:
            raise AttendanceException(status_code=404, error_code="STUDENT_NOT_FOUND", message="Không tìm thấy sinh viên.")

        ref = (
            self.db.query(FaceReferenceImage)
            .filter(FaceReferenceImage.id == ref_id, FaceReferenceImage.student_id == student_id)
            .first()
        )
        if not ref:
            raise AttendanceException(status_code=404, error_code="FACE_REF_NOT_FOUND", message="Không tìm thấy ảnh khuôn mặt tham chiếu.")

        old_path = ref.image_reference
        self.db.delete(ref)
        self.db.flush()

        remaining = (
            self.db.query(FaceReferenceImage)
            .filter(FaceReferenceImage.student_id == student_id)
            .order_by(FaceReferenceImage.id.asc())
            .all()
        )
        face_profile = self.db.query(FaceProfile).filter(FaceProfile.student_id == student_id).first()
        if remaining and face_profile:
            face_profile.embedding = self._compute_centroid_embedding(remaining)
            face_profile.image_reference = remaining[0].image_reference
            has_profile = True
        elif face_profile:
            self.db.delete(face_profile)
            has_profile = False
        else:
            has_profile = False

        self.db.commit()
        self._safe_remove_face_file(old_path)
        return {
            "message": "Đã xóa ảnh khuôn mặt tham chiếu.",
            "has_profile": has_profile,
            "reference_count": len(remaining),
        }

    def delete_face_profile(self, student_id: int) -> Dict[str, Any]:
        student = self.get_student_by_id(student_id)
        if not student:
            raise AttendanceException(status_code=404, error_code="STUDENT_NOT_FOUND", message="Không tìm thấy sinh viên.")

        refs = self.db.query(FaceReferenceImage).filter(FaceReferenceImage.student_id == student_id).all()
        face_profile = self.db.query(FaceProfile).filter(FaceProfile.student_id == student_id).first()
        if not refs and not face_profile:
            raise AttendanceException(status_code=404, error_code="NO_FACE_PROFILE", message="Sinh viên chưa có dữ liệu khuôn mặt.")

        paths = [r.image_reference for r in refs if r.image_reference]
        if face_profile and face_profile.image_reference:
            paths.append(face_profile.image_reference)

        for r in refs:
            self.db.delete(r)
        if face_profile:
            self.db.delete(face_profile)
        self.db.commit()

        for p in set(paths):
            self._safe_remove_face_file(p)

        return {"message": "Đã xóa toàn bộ dữ liệu khuôn mặt của sinh viên.", "has_profile": False, "reference_count": 0}

    def get_reference_image_path(self, student_id: int, ref_id: int) -> str:
        ref = (
            self.db.query(FaceReferenceImage)
            .filter(FaceReferenceImage.id == ref_id, FaceReferenceImage.student_id == student_id)
            .first()
        )
        if not ref or not ref.image_reference or not os.path.isfile(ref.image_reference):
            raise AttendanceException(status_code=404, error_code="IMAGE_NOT_FOUND", message="Không tìm thấy file ảnh tham chiếu.")
        return ref.image_reference

    def get_primary_face_image_path(self, student_id: int) -> str:
        fp = self.db.query(FaceProfile).filter(FaceProfile.student_id == student_id).first()
        if fp and fp.image_reference and os.path.isfile(fp.image_reference):
            return fp.image_reference
        ref = (
            self.db.query(FaceReferenceImage)
            .filter(FaceReferenceImage.student_id == student_id)
            .order_by(FaceReferenceImage.id.asc())
            .first()
        )
        if ref and ref.image_reference and os.path.isfile(ref.image_reference):
            return ref.image_reference
        raise AttendanceException(status_code=404, error_code="IMAGE_NOT_FOUND", message="Sinh viên chưa có ảnh khuôn mặt lưu trên máy chủ.")
