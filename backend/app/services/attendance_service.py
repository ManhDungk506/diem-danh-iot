import time
import base64
import logging
import cv2
import numpy as np
from datetime import datetime
from typing import Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.core.exceptions import AttendanceException
from app.models.student import Student
from app.models.face_profile import FaceProfile
from app.models.attendance_session import AttendanceSession
from app.models.attendance import AttendanceRecord
from app.schemas.student import normalize_uid
from app.services.session_service import roster, session_status, open_now, local_now
from app.models.device import Device
from app.models.verification_log import VerificationLog
from app.ai.face_verifier import FaceVerifier
from app.services.qr_service import QRService
from app.device.lcd_simulator import LCDSimulator
from app.schemas.attendance import (
    AttendanceVerifyRequest, AttendanceVerifyResponse, DeviceSimulatorState
)

logger = logging.getLogger(__name__)

# Quản lý số lần xác minh thất bại liên tiếp trong bộ nhớ: {(student_id, session_id): {"fails": count, "locked_until": timestamp}}
VERIFICATION_ATTEMPTS: Dict[Tuple[int, int], Dict[str, Any]] = {}

class AttendanceService:
    def __init__(self, db: Session, verifier: Optional[FaceVerifier] = None):
        self.db = db
        self.verifier = verifier

    def check_lockout(self, student_id: int, session_id: int) -> Tuple[bool, int, int]:
        """
        Kiểm tra trạng thái khóa tạm thời do sai khuôn mặt quá số lần quy định.
        Trả về: (is_locked, remaining_seconds, remaining_attempts)
        """
        key = (student_id, session_id)
        record = VERIFICATION_ATTEMPTS.get(key, {"fails": 0, "locked_until": 0})
        now_ts = time.time()
        
        # Đang trong thời gian khóa
        if record["locked_until"] > now_ts:
            rem_sec = int(record["locked_until"] - now_ts)
            return True, rem_sec, 0
            
        remaining_attempts = max(0, settings.MAX_VERIFICATION_ATTEMPTS - record["fails"])
        return False, 0, remaining_attempts

    def register_failure(self, student_id: int, session_id: int) -> Tuple[bool, int, int]:
        """Ghi nhận 1 lần xác minh thất bại. Nếu chạm ngưỡng 3 lần, khóa 30 giây."""
        key = (student_id, session_id)
        record = VERIFICATION_ATTEMPTS.get(key, {"fails": 0, "locked_until": 0})
        record["fails"] += 1
        
        if record["fails"] >= settings.MAX_VERIFICATION_ATTEMPTS:
            record["locked_until"] = time.time() + settings.LOCKOUT_DURATION_SECONDS
            record["fails"] = 0 # Reset đếm để sau khi hết khóa có thể thử lại
            VERIFICATION_ATTEMPTS[key] = record
            return True, settings.LOCKOUT_DURATION_SECONDS, 0
            
        VERIFICATION_ATTEMPTS[key] = record
        remaining = settings.MAX_VERIFICATION_ATTEMPTS - record["fails"]
        return False, 0, remaining

    def reset_attempts(self, student_id: int, session_id: int):
        """Reset bộ đếm thất bại khi xác minh thành công."""
        key = (student_id, session_id)
        if key in VERIFICATION_ATTEMPTS:
            del VERIFICATION_ATTEMPTS[key]

    def validate_qr_for_session(self, raw_mssv: str, session_id: Optional[int] = None) -> Dict[str, Any]:
        """
        Kiểm tra và chuẩn hóa MSSV từ QR, tra cứu DB và điều kiện tham gia buổi học.
        """
        # 1. Chuẩn hóa chuỗi QR
        is_valid_format, cleaned_mssv, format_err = QRService.clean_and_validate_mssv(raw_mssv)
        if not is_valid_format:
            return {
                "is_valid": False,
                "mssv": raw_mssv,
                "message": format_err or "Mã QR không đúng định dạng MSSV."
            }
            
        # 2. Tra cứu sinh viên trong database
        student = self.db.query(Student).filter(Student.mssv == cleaned_mssv).first()
        if not student:
            return {
                "is_valid": False,
                "mssv": cleaned_mssv,
                "message": f"Không tìm thấy sinh viên có MSSV {cleaned_mssv} trong hệ thống."
            }
            
        if student.status != "active":
            return {
                "is_valid": False,
                "mssv": cleaned_mssv,
                "student_name": student.full_name,
                "message": f"Tài khoản sinh viên đang ở trạng thái '{student.status}', không thể điểm danh."
            }
            
        has_face = student.face_profile is not None and student.face_profile.registration_status == "active"
        is_already_attended = False
        class_name = student.student_class.class_name if student.student_class else None
        
        # 3. Kiểm tra thông tin buổi học nếu có session_id
        if session_id:
            session = self.db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
            if not session:
                return {
                    "is_valid": False,
                    "mssv": cleaned_mssv,
                    "student_name": student.full_name,
                    "message": "Không tìm thấy buổi học tương ứng."
                }
                
            if session_status(session, local_now()) != "active":
                return {
                    "is_valid": False,
                    "mssv": cleaned_mssv,
                    "student_name": student.full_name,
                    "message": f"Buổi học hiện tại không mở điểm danh (trạng thái: {session_status(session, local_now())})."
                }
                
            if not roster(self.db, session).filter(Student.id == student.id).first():
                return {
                    "is_valid": False,
                    "mssv": cleaned_mssv,
                    "student_name": student.full_name,
                    "message": f"Sinh viên không thuộc danh sách lớp/học phần của buổi học {session.session_code}."
                }
                
            # Kiểm tra đã điểm danh chưa
            att_record = self.db.query(AttendanceRecord).filter(
                AttendanceRecord.session_id == session_id,
                AttendanceRecord.student_id == student.id
            ).first()
            if att_record:
                is_already_attended = True
                return {
                    "is_valid": False,
                    "mssv": cleaned_mssv,
                    "student_id": student.id,
                    "student_name": student.full_name,
                    "class_name": class_name,
                    "has_face_profile": has_face,
                    "is_already_attended": True,
                    "message": f"Sinh viên đã được điểm danh vào lúc {att_record.attendance_time.strftime('%H:%M:%S %d/%m/%Y')}."
                }
                
        return {
            "is_valid": True,
            "mssv": cleaned_mssv,
            "student_id": student.id,
            "student_name": student.full_name,
            "class_name": class_name,
            "has_face_profile": has_face,
            "is_already_attended": is_already_attended,
            "message": "Mã sinh viên hợp lệ. Sẵn sàng xác minh khuôn mặt."
        }

    def get_active_session(self, session_id=None, student=None):
        query = self.db.query(AttendanceSession).filter(open_now(local_now()))
        if session_id is not None:
            return query.filter_by(id=session_id).first()
        # Simultaneous classes share the reader. Resolve the class before face verification.
        sessions = query.order_by(AttendanceSession.id).all()
        if student:
            for session in sessions:
                if roster(self.db, session).filter(Student.id == student.id).first():
                    return session
        return sessions[0] if sessions else None

    @staticmethod
    def _decode_image_bytes(img_bytes: bytes) -> Optional[np.ndarray]:
        if not img_bytes:
            return None
        nparr = np.frombuffer(img_bytes, np.uint8)
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    @staticmethod
    def _encode_attendance_photo(image: np.ndarray) -> bytes:
        # Giữ toàn bộ khung hình đã xác minh và giới hạn dung lượng ảnh từ webcam.
        edge = max(image.shape[:2])
        if edge > 1280:
            scale = 1280 / edge
            image = cv2.resize(image, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)
        ok, jpeg = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if not ok:
            raise AttendanceException(500, "PHOTO_STORAGE", "Không thể lưu ảnh điểm danh.")
        return jpeg.tobytes()

    @staticmethod
    def map_result_code_to_esp32_status(result_code: str) -> str:
        mapping = {
            "MATCH": "success",
            "STUDENT_NOT_FOUND": "invalid_student",
            "INVALID_QR_OR_STUDENT": "invalid_student",
            "STUDENT_INACTIVE": "student_inactive",
            "SESSION_CLOSED": "session_closed",
            "NOT_IN_CLASS": "not_in_class",
            "ALREADY_ATTENDED": "already_attended",
            "NO_FACE_PROFILE": "no_face_profile",
            "RATE_LIMITED": "rate_limited",
            "INVALID_IMAGE": "invalid_image",
            "NO_MATCH": "face_mismatch",
            "UNCERTAIN": "uncertain",
            "NO_FACE": "no_face",
            "MULTIPLE_FACES": "multiple_faces",
            "LOW_QUALITY": "low_quality",
            "MODEL_ERROR": "model_error",
        }
        return mapping.get(result_code, "error")

    def verify_attendance(self, request: AttendanceVerifyRequest) -> AttendanceVerifyResponse:
        """Xác minh điểm danh từ JSON Base64 (Webcam Web Frontend)."""
        overall_start = time.perf_counter()
        query_img = None
        try:
            img_b64 = request.image_base64
            if "," in img_b64:
                img_b64 = img_b64.split(",")[1]
            img_bytes = base64.b64decode(img_b64)
            query_img = self._decode_image_bytes(img_bytes)
        except Exception:
            query_img = None

        return self.verify_attendance_from_image(
            raw_mssv=request.mssv,
            session_id=request.session_id,
            query_img=query_img,
            device_code=request.device_code or "DEV_WEBCAM_01",
            request_id=request.request_id,
            verification_method="QR_AND_FACE_AI",
            overall_start=overall_start,
        )

    def verify_esp32_attendance(
        self,
        raw_mssv: str,
        image_bytes: bytes,
        session_id: Optional[int] = None,
        device_code: str = "DEV_ESP32_S3",
        request_id: Optional[str] = None,
        card_uid: str = "",
    ) -> AttendanceVerifyResponse:
        """Xác minh điểm danh từ ESP32-S3 gửi MSSV + ảnh JPEG multipart."""
        overall_start = time.perf_counter()
        try:
            query_img = self._decode_image_bytes(image_bytes)
        except cv2.error:
            query_img = None
        if query_img is None:
            raise AttendanceException(400, "INVALID_IMAGE", "Không đọc được ảnh JPEG từ camera.")
        try:
            uid = normalize_uid(card_uid)
        except ValueError:
            uid = None
            raw_mssv = ""
        bound = self.db.query(Student).filter_by(card_uid=uid).first() if uid else None
        if bound:
            raw_mssv = bound.mssv
        else:
            # Legacy cards may use block 4 only while the student has no assigned UID.
            legacy = self.db.query(Student).filter_by(mssv=raw_mssv.strip()).first()
            if legacy and legacy.card_uid:
                raw_mssv = ""
        req_id = request_id or f"ESP32_{int(time.time() * 1000)}"
        return self.verify_attendance_from_image(
            raw_mssv=raw_mssv,
            session_id=session_id,
            query_img=query_img,
            device_code=device_code,
            request_id=req_id,
            verification_method="RFID_AND_FACE_AI",
            overall_start=overall_start,
        )

    def verify_attendance_from_image(
        self,
        raw_mssv: str,
        session_id: Optional[int],
        query_img: Optional[np.ndarray],
        device_code: str,
        request_id: str,
        verification_method: str = "QR_AND_FACE_AI",
        overall_start: Optional[float] = None,
    ) -> AttendanceVerifyResponse:
        """
        LUỒNG ĐIỂM DANH CỐT LÕI (CORE ATTENDANCE WORKFLOW):
        1. Chuẩn hóa MSSV, tra cứu sinh viên & buổi học
        2. Kiểm tra điều kiện buổi học, chống điểm danh trùng & hồ sơ khuôn mặt
        3. Kiểm tra giới hạn số lần thử (lockout)
        4. AI Face Verification (YuNet + SFace)
        5. Transaction DB chống điểm danh trùng (UNIQUE constraint)
        6. Cập nhật nhật ký verification_logs
        7. Trả về kết quả và trạng thái hiển thị thiết bị
        """
        if overall_start is None:
            overall_start = time.perf_counter()

        clean_mssv = raw_mssv.strip()

        # 1. Tra cứu MSSV và Session
        student = self.db.query(Student).filter(Student.mssv == clean_mssv).first()
        session = self.get_active_session(session_id, student)
        device = self.db.query(Device).filter(Device.device_code == device_code).first()
        device_id = device.id if device else None

        if device:
            device.status = "online"
            device.last_seen_at = datetime.now()
        
        if not student:
            dev_state = LCDSimulator.render_state(clean_mssv, "N/A", "STUDENT_NOT_FOUND")
            return AttendanceVerifyResponse(
                success=False,
                result_code="STUDENT_NOT_FOUND",
                mssv=clean_mssv,
                failure_reason=(f"Không tìm thấy sinh viên có MSSV: {clean_mssv}" if clean_mssv
                                else "UID thẻ chưa đăng ký hoặc không khớp với hồ sơ."),
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS
            )
            
        student_name = student.full_name

        if student.status != "active":
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "STUDENT_INACTIVE")
            return AttendanceVerifyResponse(
                success=False,
                result_code="STUDENT_INACTIVE",
                mssv=clean_mssv,
                student_name=student_name,
                failure_reason=f"Hồ sơ sinh viên đang ở trạng thái '{student.status}'.",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS
            )
        
        if not session or session_status(session, local_now()) != "active":
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "SESSION_CLOSED")
            return AttendanceVerifyResponse(
                success=False,
                result_code="SESSION_CLOSED",
                mssv=clean_mssv,
                student_name=student_name,
                failure_reason="Buổi học chưa mở hoặc đã kết thúc.",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS
            )
            
        if not roster(self.db, session).filter(Student.id == student.id).first():
            return AttendanceVerifyResponse(
                success=False, result_code="NOT_IN_CLASS", mssv=clean_mssv,
                student_name=student_name, session_code=session.session_code,
                failure_reason="Sinh viên không thuộc lớp của buổi học này.",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=LCDSimulator.render_state(clean_mssv, student_name, "NOT_IN_CLASS"),
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS
            )

        # Kiểm tra đã điểm danh trước đó chưa
        existing_att = self.db.query(AttendanceRecord).filter(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.student_id == student.id
        ).first()
        if existing_att:
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "ALREADY_ATTENDED")
            return AttendanceVerifyResponse(
                success=False,
                result_code="ALREADY_ATTENDED",
                mssv=clean_mssv,
                student_name=student_name,
                session_code=session.session_code,
                failure_reason=f"Sinh viên đã điểm danh lúc {existing_att.attendance_time.strftime('%H:%M:%S')}.",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS
            )
            
        # Kiểm tra hồ sơ khuôn mặt tham chiếu
        face_profile = self.db.query(FaceProfile).filter(FaceProfile.student_id == student.id).first()
        if not face_profile or not face_profile.embedding:
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "NO_FACE_PROFILE")
            return AttendanceVerifyResponse(
                success=False,
                result_code="NO_FACE_PROFILE",
                mssv=clean_mssv,
                student_name=student_name,
                session_code=session.session_code,
                failure_reason="Sinh viên chưa đăng ký ảnh khuôn mặt tham chiếu trên hệ thống.",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS
            )
            
        # 2. Kiểm tra giới hạn số lần thử (Lockout Policy)
        is_locked, rem_seconds, rem_attempts = self.check_lockout(student.id, session.id)
        if is_locked:
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "RATE_LIMITED")
            return AttendanceVerifyResponse(
                success=False,
                result_code="RATE_LIMITED",
                mssv=clean_mssv,
                student_name=student_name,
                session_code=session.session_code,
                failure_reason=f"Đã sai quá {settings.MAX_VERIFICATION_ATTEMPTS} lần liên tiếp. Tạm khóa trong {rem_seconds} giây.",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=0
            )
            
        # 3. Kiểm tra ảnh đầu vào
        if query_img is None:
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "INVALID_IMAGE")
            return AttendanceVerifyResponse(
                success=False,
                result_code="INVALID_IMAGE",
                mssv=clean_mssv,
                student_name=student_name,
                session_code=session.session_code,
                failure_reason="Dữ liệu ảnh camera không hợp lệ hoặc bị hỏng.",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=rem_attempts
            )
            
        # 4. Gọi Module AI Face Verifier
        self.verifier = self.verifier or FaceVerifier()
        ai_res = self.verifier.verify(
            query_img, face_profile.embedding,
            esp32_camera=verification_method == "RFID_AND_FACE_AI",
        )
        result_code = ai_res["result_code"]
        score = ai_res["score"]
        is_match = ai_res["is_match"]
        failure_reason = ai_res.get("failure_reason")
        
        # 5. Xử lý kết quả xác minh
        if not is_match:
            # Ghi nhận vi phạm số lần thử nếu là NO_MATCH hoặc UNCERTAIN
            if result_code in ["NO_MATCH", "UNCERTAIN"]:
                is_now_locked, lock_sec, rem_attempts = self.register_failure(student.id, session.id)
            
            # Ghi log xác minh thất bại
            total_time_ms = (time.perf_counter() - overall_start) * 1000
            log = VerificationLog(
                session_id=session.id,
                student_id=student.id,
                device_id=device_id,
                request_id=request_id,
                result_code=result_code,
                verification_score=score,
                processing_time_ms=round(total_time_ms, 2),
                failure_reason=failure_reason
            )
            self.db.add(log)
            self.db.commit()
            
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, result_code, failure_reason)
            return AttendanceVerifyResponse(
                success=False,
                result_code=result_code,
                mssv=clean_mssv,
                student_name=student_name,
                session_code=session.session_code,
                verification_score=score,
                failure_reason=failure_reason,
                processing_time_ms=round(total_time_ms, 2),
                device_state=dev_state,
                remaining_attempts=rem_attempts
            )
            
        # 6. Xác minh THÀNH CÔNG -> Ghi nhận điểm danh trong Transaction với ràng buộc UNIQUE
        # Re-check after inference in case the lecturer closed attendance during the scan.
        self.db.refresh(session, with_for_update=True)
        now_dt = local_now()
        if session_status(session, now_dt) != "active":
            return AttendanceVerifyResponse(
                success=False, result_code="SESSION_CLOSED", mssv=clean_mssv,
                student_name=student_name, failure_reason="Buổi học đã đóng điểm danh.",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=LCDSimulator.render_state(clean_mssv, student_name, "SESSION_CLOSED"),
                remaining_attempts=rem_attempts
            )
        try:
            attendance_record = AttendanceRecord(
                session_id=session.id,
                student_id=student.id,
                attendance_time=now_dt,
                status="present",
                attendance_photo=self._encode_attendance_photo(query_img),
                verification_method=verification_method,
                verification_score=score,
                device_id=device_id
            )
            self.db.add(attendance_record)
            
            # Reset bộ đếm số lần sai
            self.reset_attempts(student.id, session.id)
            
            total_time_ms = (time.perf_counter() - overall_start) * 1000
            
            # Ghi nhật ký thành công
            log = VerificationLog(
                session_id=session.id,
                student_id=student.id,
                device_id=device_id,
                request_id=request_id,
                result_code="MATCH",
                verification_score=score,
                processing_time_ms=round(total_time_ms, 2),
                failure_reason=None
            )
            self.db.add(log)
            self.db.commit()
            
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "MATCH")
            return AttendanceVerifyResponse(
                success=True,
                result_code="MATCH",
                mssv=clean_mssv,
                student_name=student_name,
                session_code=session.session_code,
                verification_score=score,
                failure_reason=None,
                attendance_time=now_dt,
                processing_time_ms=round(total_time_ms, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS
            )
            
        except IntegrityError:
            # Bắt trường hợp va chạm đồng thời do 2 request ghi cùng lúc (Chống trùng tuyệt đối)
            self.db.rollback()
            total_time_ms = (time.perf_counter() - overall_start) * 1000
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "ALREADY_ATTENDED")
            return AttendanceVerifyResponse(
                success=False,
                result_code="ALREADY_ATTENDED",
                mssv=clean_mssv,
                student_name=student_name,
                session_code=session.session_code,
                verification_score=score,
                failure_reason="Phát hiện yêu cầu điểm danh trùng lặp đồng thời.",
                processing_time_ms=round(total_time_ms, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS
            )
