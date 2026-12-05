import time
import base64
import logging
import cv2
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.models.student import Student
from app.models.face_profile import FaceProfile
from app.models.attendance_session import AttendanceSession
from app.models.attendance import AttendanceRecord
from app.models.enrollment import Enrollment
from app.models.device import Device
from app.models.verification_log import VerificationLog
from app.ai.face_verifier import FaceVerifier
from app.services.qr_service import QRService
from app.device.lcd_simulator import LCDSimulator
from app.schemas.attendance import (
    AttendanceVerifyRequest, AttendanceVerifyResponse
)

logger = logging.getLogger(__name__)

# Quản lý số lần xác minh thất bại liên tiếp trong bộ nhớ: {(student_id, session_id): {"fails": count, "locked_until": timestamp}}
VERIFICATION_ATTEMPTS: Dict[Tuple[int, int], Dict[str, Any]] = {}


class AttendanceService:
    def __init__(self, db: Session, verifier: Optional[FaceVerifier] = None):
        self.db = db
        self.verifier = verifier or FaceVerifier()

    def check_lockout(self, student_id: int, session_id: int) -> Tuple[bool, int, int]:
        """Kiểm tra trạng thái khóa tạm thời do sai khuôn mặt quá số lần quy định."""
        key = (student_id, session_id)
        record = VERIFICATION_ATTEMPTS.get(key, {"fails": 0, "locked_until": 0})
        now_ts = time.time()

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
            record["fails"] = 0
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

    def _is_student_enrolled_in_session(self, student: Student, session: AttendanceSession) -> bool:
        """Kiểm tra sinh viên có thuộc lớp học phần / môn học / lớp của buổi điểm danh hay không."""
        if session.course_id:
            course_has_enrollments = (
                self.db.query(Enrollment)
                .filter(Enrollment.course_id == session.course_id)
                .first()
                is not None
            )
            if course_has_enrollments:
                enr = (
                    self.db.query(Enrollment)
                    .filter(
                        Enrollment.student_id == student.id,
                        Enrollment.course_id == session.course_id,
                    )
                    .first()
                )
                return enr is not None

        enr_legacy = (
            self.db.query(Enrollment)
            .filter(
                Enrollment.student_id == student.id,
                (Enrollment.subject_id == session.subject_id) | (Enrollment.class_id == session.class_id),
            )
            .first()
        )
        if enr_legacy:
            return True

        if session.class_id and student.class_id == session.class_id:
            return True

        if not session.course_id and not session.class_id:
            return True

        return False

    def validate_qr_for_session(self, raw_mssv: str, session_id: Optional[int] = None) -> Dict[str, Any]:
        """Kiểm tra và chuẩn hóa MSSV từ QR/Thẻ, tra cứu DB và điều kiện tham gia buổi học."""
        is_valid_format, cleaned_mssv, format_err = QRService.clean_and_validate_mssv(raw_mssv)
        if not is_valid_format:
            return {
                "is_valid": False,
                "mssv": raw_mssv,
                "message": format_err or "Mã QR không đúng định dạng MSSV.",
            }

        student = self.db.query(Student).filter(Student.mssv == cleaned_mssv).first()
        if not student:
            return {
                "is_valid": False,
                "mssv": cleaned_mssv,
                "message": f"Không tìm thấy sinh viên có MSSV {cleaned_mssv} trong hệ thống.",
            }

        if student.status != "active":
            return {
                "is_valid": False,
                "mssv": cleaned_mssv,
                "student_name": student.full_name,
                "message": f"Tài khoản sinh viên đang ở trạng thái '{student.status}', không thể điểm danh.",
            }

        has_face = student.face_profile is not None and student.face_profile.registration_status == "active"
        is_already_attended = False
        class_name = student.student_class.class_name if student.student_class else None

        if session_id:
            session = self.db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
            if not session:
                return {
                    "is_valid": False,
                    "mssv": cleaned_mssv,
                    "student_name": student.full_name,
                    "message": "Không tìm thấy buổi học tương ứng.",
                }

            if session.status != "active":
                return {
                    "is_valid": False,
                    "mssv": cleaned_mssv,
                    "student_name": student.full_name,
                    "message": f"Buổi học hiện tại không mở điểm danh (trạng thái: {session.status}).",
                }

            if not self._is_student_enrolled_in_session(student, session):
                return {
                    "is_valid": False,
                    "mssv": cleaned_mssv,
                    "student_name": student.full_name,
                    "message": f"Sinh viên không thuộc danh sách lớp/học phần của buổi học {session.session_code}.",
                }

            att_record = self.db.query(AttendanceRecord).filter(
                AttendanceRecord.session_id == session_id,
                AttendanceRecord.student_id == student.id,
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
                    "message": f"Sinh viên đã được điểm danh vào lúc {att_record.attendance_time.strftime('%H:%M:%S %d/%m/%Y')}.",
                }

        return {
            "is_valid": True,
            "mssv": cleaned_mssv,
            "student_id": student.id,
            "student_name": student.full_name,
            "class_name": class_name,
            "has_face_profile": has_face,
            "is_already_attended": is_already_attended,
            "message": "Mã sinh viên hợp lệ. Sẵn sàng xác minh khuôn mặt.",
        }

    def resolve_session_for_device(
        self,
        session_id: Optional[int] = None,
        device_code: Optional[str] = None,
    ) -> Tuple[Optional[AttendanceSession], Optional[str], Optional[str]]:
        """
        Xác định chính xác buổi học cho request từ thiết bị IoT / Web:
        1. Nếu truyền session_id -> lấy đúng buổi học đó.
        2. Nếu không truyền session_id:
           - Kiểm tra thiết bị (device_code) có đang gắn `current_session_id` hay không -> dùng đúng buổi đó.
           - Nếu thiết bị chưa gắn buổi học -> kiểm tra số buổi đang `active`:
             + 0 buổi -> báo SESSION_CLOSED.
             + 1 buổi duy nhất -> chọn buổi đó.
             + > 1 buổi -> TỪ CHỐI với AMBIGUOUS_SESSION (không chọn tùy tiện!).
        Trả về: (session, error_code, error_message)
        """
        if session_id is not None:
            session = self.db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
            if not session or session.status != "active":
                return None, "SESSION_CLOSED", "Buổi học chưa mở hoặc đã kết thúc."
            return session, None, None

        if device_code:
            device = self.db.query(Device).filter(Device.device_code == device_code).first()
            if device and device.current_session_id:
                bound_session = (
                    self.db.query(AttendanceSession)
                    .filter(AttendanceSession.id == device.current_session_id)
                    .first()
                )
                if not bound_session or bound_session.status != "active":
                    return (
                        None,
                        "SESSION_CLOSED",
                        f"Buổi học được gắn cho thiết bị {device_code} hiện không mở.",
                    )
                return bound_session, None, None

        # Kiểm tra các buổi học có device_id trùng hoặc toàn bộ buổi active
        active_sessions = (
            self.db.query(AttendanceSession)
            .filter(AttendanceSession.status == "active")
            .order_by(AttendanceSession.id.asc())
            .all()
        )
        if len(active_sessions) == 0:
            return None, "SESSION_CLOSED", "Hiện chưa có buổi điểm danh nào đang mở."
        if len(active_sessions) == 1:
            return active_sessions[0], None, None

        return (
            None,
            "AMBIGUOUS_SESSION",
            f"Có {len(active_sessions)} buổi học đang mở cùng lúc. Vui lòng gán thiết bị vào đúng buổi học trên Dashboard.",
        )

    @staticmethod
    def _decode_image_bytes(img_bytes: bytes) -> Optional[np.ndarray]:
        if not img_bytes:
            return None
        nparr = np.frombuffer(img_bytes, np.uint8)
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    @staticmethod
    def map_result_code_to_esp32_status(result_code: str) -> str:
        mapping = {
            "MATCH": "success",
            "STUDENT_NOT_FOUND": "invalid_student",
            "INVALID_QR_OR_STUDENT": "invalid_student",
            "STUDENT_INACTIVE": "student_inactive",
            "SESSION_CLOSED": "session_closed",
            "AMBIGUOUS_SESSION": "ambiguous_session",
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
    ) -> AttendanceVerifyResponse:
        """Xác minh điểm danh từ ESP32-S3 gửi MSSV + ảnh JPEG multipart."""
        overall_start = time.perf_counter()
        query_img = self._decode_image_bytes(image_bytes)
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
        """LUỒNG ĐIỂM DANH CỐT LÕI: Tra cứu SV, buổi học, học phần, chống trùng, AI & phân loại đúng giờ/muộn."""
        if overall_start is None:
            overall_start = time.perf_counter()

        clean_mssv = raw_mssv.strip()
        device = self.db.query(Device).filter(Device.device_code == device_code).first()
        device_id = device.id if device else None
        if device:
            device.status = "online"
            device.last_seen_at = datetime.now()

        # 1. Tra cứu MSSV & kiểm tra trạng thái sinh viên
        student = self.db.query(Student).filter(Student.mssv == clean_mssv).first()
        if not student:
            dev_state = LCDSimulator.render_state(clean_mssv, "N/A", "STUDENT_NOT_FOUND")
            return AttendanceVerifyResponse(
                success=False,
                result_code="STUDENT_NOT_FOUND",
                mssv=clean_mssv,
                failure_reason=f"Không tìm thấy sinh viên có MSSV: {clean_mssv}",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS,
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
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS,
            )

        # 2. Xác định buổi học chính xác (không chọn tùy tiện nếu có nhiều buổi đang mở)
        session, ses_err_code, ses_err_msg = self.resolve_session_for_device(session_id, device_code)
        if not session:
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, ses_err_code or "SESSION_CLOSED")
            return AttendanceVerifyResponse(
                success=False,
                result_code=ses_err_code or "SESSION_CLOSED",
                mssv=clean_mssv,
                student_name=student_name,
                failure_reason=ses_err_msg,
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS,
            )

        # 3. Kiểm tra sinh viên có thuộc lớp / học phần của buổi học không
        if not self._is_student_enrolled_in_session(student, session):
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "NOT_IN_CLASS")
            return AttendanceVerifyResponse(
                success=False,
                result_code="NOT_IN_CLASS",
                mssv=clean_mssv,
                student_name=student_name,
                session_code=session.session_code,
                failure_reason=f"Sinh viên không thuộc danh sách lớp/học phần của buổi {session.session_code}.",
                processing_time_ms=round((time.perf_counter() - overall_start) * 1000, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS,
            )

        # 4. Kiểm tra đã điểm danh trước đó chưa
        existing_att = self.db.query(AttendanceRecord).filter(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.student_id == student.id,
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
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS,
            )

        # 5. Kiểm tra hồ sơ khuôn mặt tham chiếu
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
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS,
            )

        # 6. Kiểm tra giới hạn số lần thử (Lockout Policy)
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
                remaining_attempts=0,
            )

        # 7. Kiểm tra ảnh đầu vào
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
                remaining_attempts=rem_attempts,
            )

        # 8. Gọi Module AI Face Verifier
        ai_res = self.verifier.verify(query_img, face_profile.embedding)
        result_code = ai_res["result_code"]
        score = ai_res["score"]
        is_match = ai_res["is_match"]
        failure_reason = ai_res.get("failure_reason")

        if not is_match:
            if result_code in ["NO_MATCH", "UNCERTAIN"]:
                _, _, rem_attempts = self.register_failure(student.id, session.id)

            total_time_ms = (time.perf_counter() - overall_start) * 1000
            log = VerificationLog(
                session_id=session.id,
                student_id=student.id,
                device_id=device_id,
                request_id=request_id,
                result_code=result_code,
                verification_score=score,
                processing_time_ms=round(total_time_ms, 2),
                failure_reason=failure_reason,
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
                remaining_attempts=rem_attempts,
            )

        # 9. Xác minh THÀNH CÔNG -> Xác định đúng giờ ('present') hay đi muộn ('late')
        now_dt = datetime.now()
        late_minutes = session.late_after_minutes if session.late_after_minutes is not None else 15
        late_cutoff = session.start_time + timedelta(minutes=late_minutes)
        att_status = "late" if now_dt > late_cutoff else "present"

        try:
            attendance_record = AttendanceRecord(
                session_id=session.id,
                student_id=student.id,
                attendance_time=now_dt,
                status=att_status,
                verification_method=verification_method,
                verification_score=score,
                device_id=device_id,
            )
            self.db.add(attendance_record)
            self.reset_attempts(student.id, session.id)

            total_time_ms = (time.perf_counter() - overall_start) * 1000
            log = VerificationLog(
                session_id=session.id,
                student_id=student.id,
                device_id=device_id,
                request_id=request_id,
                result_code="MATCH",
                verification_score=score,
                processing_time_ms=round(total_time_ms, 2),
                failure_reason=None,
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
                failure_reason=None if att_status == "present" else "Điểm danh thành công (Đi muộn).",
                attendance_time=now_dt,
                processing_time_ms=round(total_time_ms, 2),
                device_state=dev_state,
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS,
            )

        except IntegrityError:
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
                remaining_attempts=settings.MAX_VERIFICATION_ATTEMPTS,
            )
