import json
import hashlib
import logging
import os
import re
import time
from datetime import datetime, timedelta
from typing import Any, Dict, Optional, Tuple

import cv2
import numpy as np
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai.face_verifier import FaceVerifier
from app.ai.image_quality import evaluate_blur_thresholds
from app.api.deps import verify_device_access
from app.core.config import settings
from app.core.ai_runtime import read_ai_parameters
from app.device.lcd_simulator import LCDSimulator
from app.models.attendance import AttendanceRecord
from app.models.attendance_session import AttendanceSession
from app.models.device import Device
from app.models.device_activity_log import DeviceActivityLog
from app.models.enrollment import Enrollment
from app.models.operations import SessionRosterMember
from app.models.card_issuance_job import CardIssuanceJob
from sqlalchemy import update
from app.core.exceptions import AttendanceException
from app.models.face_profile import FaceProfile
from app.models.idempotency_record import ApiIdempotencyRecord
from app.models.rfid_card import RfidCard
from app.models.rfid_card_history import RfidCardHistory
from app.models.student import Student
from app.models.verification_log import VerificationLog
from app.schemas.attendance import AttendanceVerifyResponse
from app.services.debug_capture_service import (
    DebugCaptureService,
    build_pipeline_steps,
    build_remediation_hint,
)
from app.services.qr_service import QRService
from app.services.rfid_service import normalize_card_uid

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

        remaining_attempts = max(0, read_ai_parameters()["max_verification_attempts"] - record["fails"])
        return False, 0, remaining_attempts

    def register_failure(self, student_id: int, session_id: int) -> Tuple[bool, int, int]:
        """Ghi nhận 1 lần xác minh thất bại. Nếu chạm ngưỡng 3 lần, khóa 30 giây."""
        key = (student_id, session_id)
        record = VERIFICATION_ATTEMPTS.get(key, {"fails": 0, "locked_until": 0})
        record["fails"] += 1

        if record["fails"] >= read_ai_parameters()["max_verification_attempts"]:
            record["locked_until"] = time.time() + settings.LOCKOUT_DURATION_SECONDS
            record["fails"] = 0
            VERIFICATION_ATTEMPTS[key] = record
            return True, settings.LOCKOUT_DURATION_SECONDS, 0

        VERIFICATION_ATTEMPTS[key] = record
        remaining = read_ai_parameters()["max_verification_attempts"] - record["fails"]
        return False, 0, remaining

    def reset_attempts(self, student_id: int, session_id: int):
        """Reset bộ đếm thất bại khi xác minh thành công."""
        key = (student_id, session_id)
        if key in VERIFICATION_ATTEMPTS:
            del VERIFICATION_ATTEMPTS[key]

    def _check_idempotency(self, request_id: Optional[str], endpoint: str, fingerprint=None) -> Optional[AttendanceVerifyResponse]:
        if not request_id:
            return None
        rec = (
            self.db.query(ApiIdempotencyRecord)
            .filter(
                ApiIdempotencyRecord.request_id == request_id,
                ApiIdempotencyRecord.endpoint == endpoint,
            )
            .first()
        )
        if not rec:
            return None
        if rec.request_fingerprint != fingerprint:
            raise AttendanceException(409, "REQUEST_ID_CONFLICT", "Mã yêu cầu đã được dùng cho giao dịch khác.")
        if rec.expires_at and rec.expires_at <= datetime.now():
            raise AttendanceException(409, "REQUEST_ID_EXPIRED", "Mã yêu cầu đã hết hiệu lực.")
        try:
            payload = json.loads(rec.response_json)
            payload["replayed"] = True
            return AttendanceVerifyResponse(**payload)
        except Exception:
            return None

    def _save_idempotency(
        self,
        request_id: Optional[str],
        endpoint: str,
        device_code: str,
        response: AttendanceVerifyResponse,
        fingerprint=None,
    ):
        if not request_id:
            return
        self.db.add(ApiIdempotencyRecord(
                request_id=request_id,
                endpoint=endpoint,
                device_code=device_code,
                http_status=200,
                response_json=response.model_dump_json(),
                request_fingerprint=fingerprint,
                expires_at=datetime.now() + timedelta(hours=settings.IDEMPOTENCY_TTL_HOURS),
        ))

    def _log_rejection(
        self,
        session_id: Optional[int],
        student_id: Optional[int],
        device: Optional[Device],
        device_code: str,
        request_id: str,
        result_code: str,
        reason: str,
        elapsed_ms: float,
        score: Optional[float] = None,
        transaction_id: Optional[str] = None,
        attempt_number: Optional[int] = None,
        capture_id: Optional[str] = None,
        analysis_dict: Optional[Dict[str, Any]] = None,
    ):
        try:
            self.db.add(
                VerificationLog(
                    session_id=session_id,
                    student_id=student_id,
                    device_id=device.id if device else None,
                    request_id=request_id,
                    transaction_id=transaction_id,
                    attempt_number=attempt_number,
                    capture_id=capture_id,
                    analysis_json=json.dumps(analysis_dict, ensure_ascii=False) if analysis_dict else None,
                    result_code=result_code,
                    verification_score=score,
                    processing_time_ms=round(elapsed_ms, 2),
                    failure_reason=reason,
                )
            )
            self.db.add(
                DeviceActivityLog(
                    device_id=device.id if device else None,
                    device_code=device_code or "UNKNOWN",
                    event_type="attendance_rejected",
                    severity="warning",
                    message=f"[{result_code}] {reason}",
                )
            )
            self.db.commit()
        except Exception:
            self.db.rollback()

    def _validate_rfid_card(
        self,
        card_uid: Optional[str],
        student: Optional[Student],
        device: Optional[Device],
    ) -> Tuple[Optional[RfidCard], Optional[str], Optional[str]]:
        """
        Kiểm tra tính hợp lệ của thẻ RFID nếu thiết bị gửi `card_uid`.
        - Nếu `card_uid` rỗng/None (luồng webcam QR hoặc unit test cũ): bỏ qua bước kiểm tra thẻ RFID.
        """
        uid = normalize_card_uid(card_uid)
        if not uid:
            return None, None, None

        card = self.db.query(RfidCard).filter(RfidCard.card_uid == uid).first()
        if not card:
            self.db.add(
                RfidCardHistory(
                    card_uid=uid,
                    student_id=student.id if student else None,
                    device_id=device.id if device else None,
                    action="rejected_tap",
                    details=f"Quẹt thẻ chưa đăng ký UID={uid}",
                )
            )
            self.db.commit()
            return None, "CARD_NOT_REGISTERED", f"Thẻ RFID ({uid}) chưa được cấp hoặc chưa đăng ký."

        if card.status == "locked":
            self.db.add(
                RfidCardHistory(
                    card_id=card.id,
                    card_uid=uid,
                    student_id=card.student_id,
                    device_id=device.id if device else None,
                    action="rejected_tap",
                    details=f"Quẹt thẻ đang bị khóa ({card.locked_reason or 'locked'})",
                )
            )
            self.db.commit()
            return None, "CARD_LOCKED", "Thẻ RFID này đang bị khóa. Vui lòng liên hệ Admin."

        if card.status in ("revoked", "lost"):
            self.db.add(
                RfidCardHistory(
                    card_id=card.id,
                    card_uid=uid,
                    student_id=card.student_id,
                    device_id=device.id if device else None,
                    action="rejected_tap",
                    details=f"Quẹt thẻ đã thu hồi/báo mất ({card.status})",
                )
            )
            self.db.commit()
            return None, "CARD_REVOKED", "Thẻ RFID đã bị thu hồi hoặc báo mất."

        if student and card.student_id != student.id:
            self.db.add(
                RfidCardHistory(
                    card_id=card.id,
                    card_uid=uid,
                    student_id=student.id,
                    device_id=device.id if device else None,
                    action="rejected_tap",
                    details=f"UID {uid} thuộc sinh viên ID={card.student_id} nhưng Block 4 ghi MSSV {student.mssv}",
                )
            )
            self.db.commit()
            return None, "CARD_UID_MISMATCH", "UID thẻ không khớp với MSSV của sinh viên trên hệ thống."

        return card, None, None

    def _is_student_enrolled_in_session(self, student: Student, session: AttendanceSession) -> bool:
        """Kiểm tra sinh viên có thuộc lớp học phần / môn học / lớp của buổi điểm danh hay không."""
        if session.roster_frozen:
            return self.db.get(SessionRosterMember, (session.id, student.id)) is not None
        if session.course_id:
            return self.db.query(Enrollment.id).filter_by(student_id=student.id, course_id=session.course_id).first() is not None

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

            if session.end_time and datetime.now() > session.end_time:
                return {
                    "is_valid": False,
                    "mssv": cleaned_mssv,
                    "student_name": student.full_name,
                    "message": f"Buổi học {session.session_code} đã quá giờ kết thúc.",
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
        now_dt = datetime.now()
        if session_id is not None:
            session = self.db.query(AttendanceSession).filter(AttendanceSession.id == session_id).first()
            if not session or session.status != "active":
                return None, "SESSION_CLOSED", "Buổi học chưa mở hoặc đã kết thúc."
            if device_code:
                device = self.db.query(Device).filter_by(device_code=device_code).first()
                if device and device.current_session_id != session.id:
                    resolved, _, _ = self.resolve_session_for_device(None, device_code)
                    if not resolved or resolved.id != session.id:
                        return None, "SESSION_CLOSED", "Thiết bị đã chuyển sang buổi học khác."
            if not (session.start_time <= now_dt < session.end_time):
                return None, "SESSION_CLOSED", f"Buổi học {session.session_code} đã hết thời gian điểm danh."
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
                if not (bound_session.start_time <= now_dt < bound_session.end_time):
                    return (
                        None,
                        "SESSION_CLOSED",
                        f"Buổi học {bound_session.session_code} đã hết thời gian điểm danh.",
                    )
                return bound_session, None, None

        active_sessions = (
            self.db.query(AttendanceSession)
            .filter(AttendanceSession.status == "active")
            .order_by(AttendanceSession.id.asc())
            .all()
        )
        valid_active = [s for s in active_sessions if s.start_time <= now_dt < s.end_time]
        if len(valid_active) == 0:
            return None, "SESSION_CLOSED", "Hiện chưa có buổi điểm danh nào đang mở hoặc đã hết giờ."
        if len(valid_active) == 1:
            return valid_active[0], None, None

        return (
            None,
            "AMBIGUOUS_SESSION",
            f"Có {len(valid_active)} buổi học đang mở cùng lúc. Vui lòng gán thiết bị vào đúng buổi học trên Dashboard.",
        )

    @staticmethod
    def _decode_image_bytes(img_bytes: bytes) -> Optional[np.ndarray]:
        if not img_bytes:
            return None
        nparr = np.frombuffer(img_bytes, np.uint8)
        return cv2.imdecode(nparr, cv2.IMREAD_COLOR)

    @staticmethod
    def map_result_code_to_esp32_status(result_code: str, attendance_status: Optional[str] = None) -> str:
        if result_code == "MATCH" and attendance_status == "late":
            return "late"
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
            "CARD_NOT_REGISTERED": "card_not_registered",
            "CARD_LOCKED": "card_locked",
            "CARD_REVOKED": "card_revoked",
            "CARD_UID_MISMATCH": "card_uid_mismatch",
            "DEVICE_DISABLED": "device_disabled",
            "DEVICE_UNAUTHORIZED": "device_unauthorized",
        }
        return mapping.get(result_code, "error")

    def _issuing_card(self, device):
        return self.db.query(CardIssuanceJob.id).filter(
            CardIssuanceJob.device_id == device.id,
            CardIssuanceJob.status == "in_progress",
            CardIssuanceJob.expires_at > datetime.now(),
        ).first() is not None

    def precheck_esp32_attendance(
        self,
        raw_mssv: str,
        card_uid: Optional[str] = None,
        session_id: Optional[int] = None,
        device_code: str = "DEV_ESP32_S3",
        x_device_key: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Bước pre-check sau khi quét thẻ RC522, trước khi chụp ảnh OV3660."""
        start_ts = time.perf_counter()
        device = verify_device_access(self.db, device_code, x_device_key, require_registered=True)
        if device:
            device.status = "online"
            device.last_seen_at = datetime.now()
            self.db.commit()

        if device and self._issuing_card(device):
            return {"valid": False, "result_code": "DEVICE_ISSUING_CARD", "status": "busy",
                    "message": "Thiết bị đang cấp thẻ. Vui lòng đợi lệnh cấp thẻ hoàn tất."}
        norm_uid = normalize_card_uid(card_uid)
        if not norm_uid:
            return {"valid": False, "result_code": "CARD_NOT_REGISTERED", "status": "card_not_registered",
                    "message": "Thiếu UID thẻ RFID hợp lệ."}
        is_valid_fmt, cleaned_mssv, fmt_err = QRService.clean_and_validate_mssv(raw_mssv)
        if not is_valid_fmt:
            msg = fmt_err or "MSSV tren the khong hop le."
            self._log_rejection(None, None, device, device_code, f"PRE_{int(time.time()*1000)}", "INVALID_QR_OR_STUDENT", msg, (time.perf_counter() - start_ts) * 1000)
            return {
                "valid": False,
                "result_code": "INVALID_QR_OR_STUDENT",
                "status": "invalid_student",
                "mssv": raw_mssv.strip(),
                "card_uid": norm_uid or None,
                "remaining_attempts": read_ai_parameters()["max_verification_attempts"],
                "message": msg,
            }

        student = self.db.query(Student).filter(Student.mssv == cleaned_mssv).first()

        # Kiểm tra thẻ RFID nếu có card_uid
        if norm_uid:
            _, card_err_code, card_err_msg = self._validate_rfid_card(norm_uid, student, device)
            if card_err_code:
                self._log_rejection(
                    None,
                    student.id if student else None,
                    device,
                    device_code,
                    f"PRE_{int(time.time()*1000)}",
                    card_err_code,
                    card_err_msg,
                    (time.perf_counter() - start_ts) * 1000,
                )
                return {
                    "valid": False,
                    "result_code": card_err_code,
                    "status": self.map_result_code_to_esp32_status(card_err_code),
                    "mssv": cleaned_mssv,
                    "student_name": student.full_name if student else None,
                    "card_uid": norm_uid,
                    "remaining_attempts": read_ai_parameters()["max_verification_attempts"],
                    "message": card_err_msg,
                }

        if not student:
            msg = f"Khong tim thay sinh vien co MSSV: {cleaned_mssv}"
            self._log_rejection(None, None, device, device_code, f"PRE_{int(time.time()*1000)}", "STUDENT_NOT_FOUND", msg, (time.perf_counter() - start_ts) * 1000)
            return {
                "valid": False,
                "result_code": "STUDENT_NOT_FOUND",
                "status": "invalid_student",
                "mssv": cleaned_mssv,
                "card_uid": norm_uid or None,
                "remaining_attempts": read_ai_parameters()["max_verification_attempts"],
                "message": msg,
            }

        class_name = student.student_class.class_name if student.student_class else None
        if student.status != "active":
            msg = f"Ho so sinh vien dang o trang thai '{student.status}'."
            self._log_rejection(None, student.id, device, device_code, f"PRE_{int(time.time()*1000)}", "STUDENT_INACTIVE", msg, (time.perf_counter() - start_ts) * 1000)
            return {
                "valid": False,
                "result_code": "STUDENT_INACTIVE",
                "status": "student_inactive",
                "mssv": cleaned_mssv,
                "student_name": student.full_name,
                "class_name": class_name,
                "card_uid": norm_uid or None,
                "remaining_attempts": read_ai_parameters()["max_verification_attempts"],
                "message": msg,
            }

        session, ses_err_code, ses_err_msg = self.resolve_session_for_device(session_id, device_code)
        if not session:
            code = ses_err_code or "SESSION_CLOSED"
            self._log_rejection(None, student.id, device, device_code, f"PRE_{int(time.time()*1000)}", code, ses_err_msg or "Chua co buoi hoc mo", (time.perf_counter() - start_ts) * 1000)
            return {
                "valid": False,
                "result_code": code,
                "status": self.map_result_code_to_esp32_status(code),
                "mssv": cleaned_mssv,
                "student_name": student.full_name,
                "class_name": class_name,
                "card_uid": norm_uid or None,
                "remaining_attempts": read_ai_parameters()["max_verification_attempts"],
                "message": ses_err_msg or "Buoi hoc chua mo hoac da ket thuc.",
            }

        subject_name = session.subject.subject_name if session.subject else None
        session_class_name = session.class_obj.class_name if session.class_obj else class_name

        if not self._is_student_enrolled_in_session(student, session):
            msg = f"Sinh vien khong thuoc lop/hoc phan {session.session_code}."
            self._log_rejection(session.id, student.id, device, device_code, f"PRE_{int(time.time()*1000)}", "NOT_IN_CLASS", msg, (time.perf_counter() - start_ts) * 1000)
            return {
                "valid": False,
                "result_code": "NOT_IN_CLASS",
                "status": "not_in_class",
                "mssv": cleaned_mssv,
                "student_name": student.full_name,
                "class_name": session_class_name,
                "subject_name": subject_name,
                "session_code": session.session_code,
                "card_uid": norm_uid or None,
                "remaining_attempts": read_ai_parameters()["max_verification_attempts"],
                "message": msg,
            }

        existing_att = self.db.query(AttendanceRecord).filter(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.student_id == student.id,
        ).first()
        if existing_att:
            msg = f"Sinh vien da diem danh luc {existing_att.attendance_time.strftime('%H:%M:%S')}."
            self._log_rejection(session.id, student.id, device, device_code, f"PRE_{int(time.time()*1000)}", "ALREADY_ATTENDED", msg, (time.perf_counter() - start_ts) * 1000)
            return {
                "valid": False,
                "result_code": "ALREADY_ATTENDED",
                "status": "already_attended",
                "mssv": cleaned_mssv,
                "student_name": student.full_name,
                "class_name": session_class_name,
                "subject_name": subject_name,
                "session_code": session.session_code,
                "card_uid": norm_uid or None,
                "remaining_attempts": read_ai_parameters()["max_verification_attempts"],
                "message": msg,
            }

        face_profile = self.db.query(FaceProfile).filter(FaceProfile.student_id == student.id).first()
        if not face_profile or not face_profile.embedding or face_profile.registration_status != "active":
            msg = "Sinh vien chua dang ky khuon mat tham chieu."
            self._log_rejection(session.id, student.id, device, device_code, f"PRE_{int(time.time()*1000)}", "NO_FACE_PROFILE", msg, (time.perf_counter() - start_ts) * 1000)
            return {
                "valid": False,
                "result_code": "NO_FACE_PROFILE",
                "status": "no_face_profile",
                "mssv": cleaned_mssv,
                "student_name": student.full_name,
                "class_name": session_class_name,
                "subject_name": subject_name,
                "session_code": session.session_code,
                "card_uid": norm_uid or None,
                "remaining_attempts": read_ai_parameters()["max_verification_attempts"],
                "message": msg,
            }

        is_locked, rem_seconds, rem_attempts = self.check_lockout(student.id, session.id)
        if is_locked:
            msg = f"Tam khoa {rem_seconds} giay do sai khuon mat qua so lan quy dinh."
            self._log_rejection(session.id, student.id, device, device_code, f"PRE_{int(time.time()*1000)}", "RATE_LIMITED", msg, (time.perf_counter() - start_ts) * 1000)
            return {
                "valid": False,
                "result_code": "RATE_LIMITED",
                "status": "rate_limited",
                "mssv": cleaned_mssv,
                "student_name": student.full_name,
                "class_name": session_class_name,
                "subject_name": subject_name,
                "session_code": session.session_code,
                "card_uid": norm_uid or None,
                "remaining_attempts": 0,
                "message": msg,
            }

        return {
            "valid": True,
            "result_code": "READY_FOR_FACE",
            "status": "ready_for_face",
            "mssv": cleaned_mssv,
            "student_name": student.full_name,
            "class_name": session_class_name,
            "subject_name": subject_name,
            "session_code": session.session_code,
            "session_id": session.id,
            "card_uid": norm_uid or None,
            "remaining_attempts": rem_attempts,
            "message": "Hop le! Vui long nhin thang vao camera.",
        }

    def _save_debug_esp32_capture(
        self,
        device_code: str,
        raw_jpeg_bytes: Optional[bytes],
        meta: Dict[str, Any],
        query_img: Optional[np.ndarray] = None,
        faces_raw: Optional[np.ndarray] = None,
        aligned_img: Optional[np.ndarray] = None,
    ) -> Optional[str]:
        try:
            return DebugCaptureService().save_capture(
                device_code=device_code,
                raw_jpeg_bytes=raw_jpeg_bytes,
                meta=meta,
                query_img=query_img,
                faces_raw=faces_raw,
                aligned_img=aligned_img,
            )
        except Exception as exc:
            logger.warning("Không thể lưu ảnh debug ESP32: %s", exc)
            return None

    def verify_esp32_attendance(
        self,
        raw_mssv: str,
        image_bytes: bytes,
        session_id: Optional[int] = None,
        device_code: str = "DEV_ESP32_S3",
        request_id: Optional[str] = None,
        card_uid: Optional[str] = None,
        x_device_key: Optional[str] = None,
        transaction_id: Optional[str] = None,
        attempt: Optional[int] = None,
    ) -> AttendanceVerifyResponse:
        """Xác minh điểm danh từ ESP32-S3 gửi MSSV (+ UID thẻ) + ảnh JPEG multipart."""
        overall_start = time.perf_counter()
        verify_device_access(self.db, device_code, x_device_key, require_registered=True)
        t_dec0 = time.perf_counter()
        try:
            query_img = self._decode_image_bytes(image_bytes)
        except cv2.error:
            query_img = None
        decode_ms = round((time.perf_counter() - t_dec0) * 1000, 2)
        req_id = request_id or f"ESP32_{int(time.time() * 1000)}"
        response = self.verify_attendance_from_image(
            raw_mssv=raw_mssv,
            session_id=session_id,
            query_img=query_img,
            device_code=device_code,
            request_id=req_id,
            verification_method="RFID_AND_FACE_AI",
            overall_start=overall_start,
            card_uid=card_uid,
            x_device_key=x_device_key,
            raw_jpeg_bytes=image_bytes,
            transaction_id=transaction_id,
            attempt_number=attempt,
            decode_ms=decode_ms,
        )
        if request_id and not response.success and not response.replayed:
            endpoint = f"verify:RFID_AND_FACE_AI:{device_code}"
            fingerprint = self._request_fingerprint(raw_mssv.strip(), normalize_card_uid(card_uid), session_id,
                                                    transaction_id, attempt, image_bytes)
            self._save_idempotency(request_id, endpoint, device_code, response, fingerprint)
            try:
                self.db.commit()
            except IntegrityError:
                self.db.rollback()
                return self._check_idempotency(request_id, endpoint, fingerprint) or response
        return response

    @staticmethod
    def _request_fingerprint(mssv, uid, session_id, transaction_id, attempt, image):
        image_digest = hashlib.sha256(image).hexdigest() if image else None
        return json.dumps([mssv, uid, session_id, transaction_id, attempt, image_digest])

    def verify_attendance_from_image(
        self,
        raw_mssv: str,
        session_id: Optional[int],
        query_img: Optional[np.ndarray],
        device_code: str,
        request_id: str,
        verification_method: str = "QR_AND_FACE_AI",
        overall_start: Optional[float] = None,
        card_uid: Optional[str] = None,
        x_device_key: Optional[str] = None,
        raw_jpeg_bytes: Optional[bytes] = None,
        transaction_id: Optional[str] = None,
        attempt_number: Optional[int] = None,
        decode_ms: Optional[float] = None,
    ) -> AttendanceVerifyResponse:
        """LUỒNG ĐIỂM DANH CỐT LÕI: Idempotency, Device Auth, Card check, SV, buổi học, học phần, chống trùng, AI & đúng giờ/muộn."""
        if overall_start is None:
            overall_start = time.perf_counter()

        is_hardware = verification_method == "RFID_AND_FACE_AI"
        device = verify_device_access(self.db, device_code, x_device_key, require_registered=is_hardware)
        clean_mssv = raw_mssv.strip()
        norm_uid = normalize_card_uid(card_uid)
        if is_hardware and not norm_uid:
            raise AttendanceException(422, "CARD_UID_REQUIRED", "Thiếu UID thẻ RFID hợp lệ.")

        endpoint_key = f"verify:{verification_method}:{device_code}"
        fingerprint = self._request_fingerprint(
            clean_mssv, norm_uid, session_id, transaction_id, attempt_number, raw_jpeg_bytes,
        )
        cached = self._check_idempotency(request_id, endpoint_key, fingerprint)
        if cached is not None:
            return cached

        device_id = device.id if device else None
        if device and is_hardware and self._issuing_card(device):
            raise AttendanceException(409, "DEVICE_ISSUING_CARD", "Thiết bị đang cấp thẻ.")
        if device:
            device.status = "online"
            device.last_seen_at = datetime.now()
            self.db.commit()

        # 1. Tra cứu MSSV & kiểm tra thẻ RFID (nếu có card_uid)
        student = self.db.query(Student).filter(Student.mssv == clean_mssv).first()

        rfid_card = None
        if norm_uid:
            rfid_card, card_err_code, card_err_msg = self._validate_rfid_card(norm_uid, student, device)
            if card_err_code:
                elapsed = (time.perf_counter() - overall_start) * 1000
                self._log_rejection(
                    session_id,
                    student.id if student else None,
                    device,
                    device_code,
                    request_id,
                    card_err_code,
                    card_err_msg,
                    elapsed,
                )
                dev_state = LCDSimulator.render_state(clean_mssv, student.full_name if student else "N/A", card_err_code, card_err_msg)
                return AttendanceVerifyResponse(
                    success=False,
                    result_code=card_err_code,
                    mssv=clean_mssv,
                    student_name=student.full_name if student else None,
                    card_uid=norm_uid,
                    request_id=request_id,
                    failure_reason=card_err_msg,
                    processing_time_ms=round(elapsed, 2),
                    device_state=dev_state,
                    remaining_attempts=read_ai_parameters()["max_verification_attempts"],
                )

        if not student:
            elapsed = (time.perf_counter() - overall_start) * 1000
            reason = f"Không tìm thấy sinh viên có MSSV: {clean_mssv}"
            self._log_rejection(session_id, None, device, device_code, request_id, "STUDENT_NOT_FOUND", reason, elapsed)
            dev_state = LCDSimulator.render_state(clean_mssv, "N/A", "STUDENT_NOT_FOUND")
            return AttendanceVerifyResponse(
                success=False,
                result_code="STUDENT_NOT_FOUND",
                mssv=clean_mssv,
                card_uid=norm_uid or None,
                request_id=request_id,
                failure_reason=reason,
                processing_time_ms=round(elapsed, 2),
                device_state=dev_state,
                remaining_attempts=read_ai_parameters()["max_verification_attempts"],
            )

        student_name = student.full_name
        student_class_name = student.student_class.class_name if student.student_class else None

        if student.status != "active":
            elapsed = (time.perf_counter() - overall_start) * 1000
            reason = f"Hồ sơ sinh viên đang ở trạng thái '{student.status}'."
            self._log_rejection(session_id, student.id, device, device_code, request_id, "STUDENT_INACTIVE", reason, elapsed)
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "STUDENT_INACTIVE")
            return AttendanceVerifyResponse(
                success=False,
                result_code="STUDENT_INACTIVE",
                mssv=clean_mssv,
                student_name=student_name,
                class_name=student_class_name,
                card_uid=norm_uid or None,
                request_id=request_id,
                failure_reason=reason,
                processing_time_ms=round(elapsed, 2),
                device_state=dev_state,
                remaining_attempts=read_ai_parameters()["max_verification_attempts"],
            )

        # 2. Xác định buổi học chính xác (không chọn tùy tiện nếu có nhiều buổi đang mở)
        session, ses_err_code, ses_err_msg = self.resolve_session_for_device(session_id, device_code)
        if not session:
            elapsed = (time.perf_counter() - overall_start) * 1000
            code = ses_err_code or "SESSION_CLOSED"
            self._log_rejection(session_id, student.id, device, device_code, request_id, code, ses_err_msg or "Buổi học không mở", elapsed)
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, code)
            return AttendanceVerifyResponse(
                success=False,
                result_code=code,
                mssv=clean_mssv,
                student_name=student_name,
                class_name=student_class_name,
                card_uid=norm_uid or None,
                request_id=request_id,
                failure_reason=ses_err_msg,
                processing_time_ms=round(elapsed, 2),
                device_state=dev_state,
                remaining_attempts=read_ai_parameters()["max_verification_attempts"],
            )

        subject_name = session.subject.subject_name if session.subject else None
        session_class_name = session.class_obj.class_name if session.class_obj else student_class_name

        # 3. Kiểm tra sinh viên có thuộc lớp / học phần của buổi học không
        if not self._is_student_enrolled_in_session(student, session):
            elapsed = (time.perf_counter() - overall_start) * 1000
            reason = f"Sinh viên không thuộc danh sách lớp/học phần của buổi {session.session_code}."
            self._log_rejection(session.id, student.id, device, device_code, request_id, "NOT_IN_CLASS", reason, elapsed)
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "NOT_IN_CLASS")
            return AttendanceVerifyResponse(
                success=False,
                result_code="NOT_IN_CLASS",
                mssv=clean_mssv,
                student_name=student_name,
                class_name=session_class_name,
                subject_name=subject_name,
                session_code=session.session_code,
                card_uid=norm_uid or None,
                request_id=request_id,
                failure_reason=reason,
                processing_time_ms=round(elapsed, 2),
                device_state=dev_state,
                remaining_attempts=read_ai_parameters()["max_verification_attempts"],
            )

        # 4. Kiểm tra đã điểm danh trước đó chưa
        existing_att = self.db.query(AttendanceRecord).filter(
            AttendanceRecord.session_id == session.id,
            AttendanceRecord.student_id == student.id,
        ).first()
        if existing_att:
            elapsed = (time.perf_counter() - overall_start) * 1000
            reason = f"Sinh viên đã điểm danh lúc {existing_att.attendance_time.strftime('%H:%M:%S')}."
            self._log_rejection(session.id, student.id, device, device_code, request_id, "ALREADY_ATTENDED", reason, elapsed)
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "ALREADY_ATTENDED")
            return AttendanceVerifyResponse(
                success=False,
                result_code="ALREADY_ATTENDED",
                attendance_status=existing_att.status,
                mssv=clean_mssv,
                student_name=student_name,
                class_name=session_class_name,
                subject_name=subject_name,
                session_code=session.session_code,
                card_uid=norm_uid or None,
                request_id=request_id,
                failure_reason=reason,
                attendance_time=existing_att.attendance_time,
                processing_time_ms=round(elapsed, 2),
                device_state=dev_state,
                remaining_attempts=read_ai_parameters()["max_verification_attempts"],
            )

        # 5. Kiểm tra hồ sơ khuôn mặt tham chiếu
        face_profile = self.db.query(FaceProfile).filter(FaceProfile.student_id == student.id).first()
        if not face_profile or not face_profile.embedding or face_profile.registration_status != "active":
            elapsed = (time.perf_counter() - overall_start) * 1000
            reason = "Sinh viên chưa đăng ký ảnh khuôn mặt tham chiếu trên hệ thống."
            self._log_rejection(session.id, student.id, device, device_code, request_id, "NO_FACE_PROFILE", reason, elapsed)
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "NO_FACE_PROFILE")
            return AttendanceVerifyResponse(
                success=False,
                result_code="NO_FACE_PROFILE",
                mssv=clean_mssv,
                student_name=student_name,
                class_name=session_class_name,
                subject_name=subject_name,
                session_code=session.session_code,
                card_uid=norm_uid or None,
                request_id=request_id,
                failure_reason=reason,
                processing_time_ms=round(elapsed, 2),
                device_state=dev_state,
                remaining_attempts=read_ai_parameters()["max_verification_attempts"],
            )

        # 6. Kiểm tra giới hạn số lần thử (Lockout Policy)
        is_locked, rem_seconds, rem_attempts = self.check_lockout(student.id, session.id)
        if is_locked:
            elapsed = (time.perf_counter() - overall_start) * 1000
            reason = f"Đã sai quá {read_ai_parameters()["max_verification_attempts"]} lần liên tiếp. Tạm khóa trong {rem_seconds} giây."
            self._log_rejection(session.id, student.id, device, device_code, request_id, "RATE_LIMITED", reason, elapsed)
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "RATE_LIMITED")
            return AttendanceVerifyResponse(
                success=False,
                result_code="RATE_LIMITED",
                mssv=clean_mssv,
                student_name=student_name,
                class_name=session_class_name,
                subject_name=subject_name,
                session_code=session.session_code,
                card_uid=norm_uid or None,
                request_id=request_id,
                failure_reason=reason,
                processing_time_ms=round(elapsed, 2),
                device_state=dev_state,
                remaining_attempts=0,
            )

        # 7. Kiểm tra ảnh đầu vào
        tx_id = (transaction_id or "").strip() or f"TX_{request_id}"
        att_no = attempt_number if (attempt_number and 1 <= attempt_number <= 3) else 1
        has_ref_img = bool(face_profile and face_profile.image_reference and os.path.isfile(face_profile.image_reference))
        jpeg_len = len(raw_jpeg_bytes) if raw_jpeg_bytes else 0
        capture_id: Optional[str] = None

        runtime_cfg = DebugCaptureService().get_config()
        if query_img is None:
            elapsed = (time.perf_counter() - overall_start) * 1000
            reason = "Dữ liệu ảnh camera không hợp lệ hoặc bị hỏng."
            logger.warning("[ESP32-AI] device=%s mssv=%s jpeg_bytes=%d INVALID_IMAGE", device_code, clean_mssv, jpeg_len)
            timings = {"decode_ms": decode_ms, "quality_ms": None, "detect_ms": None, "align_ms": None, "embed_ms": None, "match_ms": None}
            steps = build_pipeline_steps(
                jpeg_bytes=jpeg_len,
                width=0,
                height=0,
                decode_ok=False,
                blur_score=None,
                brightness=None,
                num_faces=None,
                det_confidence=None,
                score=None,
                result_code="INVALID_IMAGE",
                quality_issue="INVALID_JPEG",
                stopped_stage="decode_image",
                failure_reason=reason,
                step_timings_ms=timings,
                attendance_saved=False,
            )
            analysis_meta = {
                "capture_id": None,
                "transaction_id": tx_id,
                "attempt": att_no,
                "max_attempts": 3,
                "device_code": device_code,
                "session_id": session.id,
                "session_code": session.session_code,
                "student_id": student.id,
                "mssv": clean_mssv,
                "student_name": student_name,
                "has_reference_image": has_ref_img,
                "captured_at": datetime.now().isoformat(),
                "jpeg_bytes": jpeg_len,
                "width": 0,
                "height": 0,
                "blur_score": None,
                "blur_threshold": 40.0,
                "brightness": None,
                "min_brightness": runtime_cfg["min_brightness"],
                "max_brightness": runtime_cfg["max_brightness"],
                "num_faces": None,
                "det_confidence": None,
                "bbox": None,
                "landmarks": [],
                "result_code": "INVALID_IMAGE",
                "quality_issue": "INVALID_JPEG",
                "score": None,
                "match_threshold": runtime_cfg["sface_threshold"],
                "uncertain_lower": settings.FACE_UNCERTAIN_LOWER,
                "stopped_stage": "decode_image",
                "step_timings_ms": timings,
                "processing_time_ms": round(elapsed, 2),
                "failure_reason": reason,
                "remediation": build_remediation_hint("INVALID_IMAGE", "INVALID_JPEG"),
                "pipeline_steps": steps,
            }
            capture_id = self._save_debug_esp32_capture(device_code, raw_jpeg_bytes, analysis_meta)
            analysis_meta["capture_id"] = capture_id
            self._log_rejection(
                session.id,
                student.id,
                device,
                device_code,
                request_id,
                "INVALID_IMAGE",
                reason,
                elapsed,
                transaction_id=tx_id,
                attempt_number=att_no,
                capture_id=capture_id,
                analysis_dict=analysis_meta,
            )
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "INVALID_IMAGE")
            return AttendanceVerifyResponse(
                success=False,
                result_code="INVALID_IMAGE",
                mssv=clean_mssv,
                student_name=student_name,
                class_name=session_class_name,
                subject_name=subject_name,
                session_code=session.session_code,
                card_uid=norm_uid or None,
                request_id=request_id,
                failure_reason=reason,
                processing_time_ms=round(elapsed, 2),
                device_state=dev_state,
                remaining_attempts=rem_attempts,
                retryable=True,
                quality_issue="INVALID_JPEG",
            )

        # 8. Gọi Module AI Face Verifier (YuNet + SFace)
        is_esp32_flow = verification_method == "RFID_AND_FACE_AI"
        blur_threshold_used = float(runtime_cfg["esp32_blur_threshold"]) if is_esp32_flow else float(settings.BLUR_THRESHOLD)
        run_diag = bool(runtime_cfg["ai_diagnostic_mode"]) if is_esp32_flow else False

        ai_res = self.verifier.verify(
            query_img,
            face_profile.embedding,
            blur_threshold=blur_threshold_used,
            run_diagnostic_on_low_quality=run_diag,
        )
        result_code = ai_res["result_code"]
        score = ai_res.get("score")
        is_match = ai_res["is_match"]
        failure_reason = ai_res.get("failure_reason")
        quality_issue = ai_res.get("quality_issue")
        blur_score = ai_res.get("blur_score")
        face_blur_score = ai_res.get("face_blur_score")
        brightness = ai_res.get("brightness")
        img_w = ai_res.get("width") or int(query_img.shape[1])
        img_h = ai_res.get("height") or int(query_img.shape[0])
        num_faces = ai_res.get("num_faces")
        det_confidence = ai_res.get("det_confidence")
        bbox = ai_res.get("bbox")
        landmarks = ai_res.get("landmarks") or []
        faces_raw = ai_res.get("faces_raw")
        aligned_img = ai_res.get("aligned_img")
        stopped_stage = ai_res.get("stopped_stage")
        diagnostic = ai_res.get("diagnostic")
        timings = dict(ai_res.get("step_timings_ms") or {})
        timings["decode_ms"] = decode_ms

        ai_proc_ms = ai_res.get("processing_time_ms", 0.0)
        logger.info(
            "[ESP32-AI] device=%s mssv=%s tx=%s att=%d/3 jpeg_bytes=%d size=%dx%d blur=%s face_blur=%s thr=%.1f brightness=%s faces=%s result=%s issue=%s score=%.4f diag_score=%s ai_ms=%.2f",
            device_code, clean_mssv, tx_id, att_no, jpeg_len, img_w, img_h,
            blur_score, face_blur_score, blur_threshold_used, brightness, num_faces,
            result_code, quality_issue, float(score or 0.0),
            diagnostic.get("cosine_score") if diagnostic else None,
            float(ai_proc_ms or 0.0)
        )

        # Kiểm tra lại trạng thái phiên trước khi commit (phòng trường hợp phiên bị đóng trong lúc AI chạy)
        final_result_code = result_code
        final_reason = failure_reason
        final_stopped = stopped_stage
        attendance_saved = False
        session_closed_mid_flight = False

        if is_match:
            self.db.refresh(session)
            now_dt = datetime.now()
            if session.status != "active" or (session.end_time and now_dt > session.end_time):
                session_closed_mid_flight = True
                final_result_code = "SESSION_CLOSED"
                final_reason = f"Buổi học {session.session_code} đã đóng trong quá trình xác minh."
                final_stopped = "attendance_decision"
            else:
                attendance_saved = True

        steps = build_pipeline_steps(
            jpeg_bytes=jpeg_len,
            width=img_w,
            height=img_h,
            decode_ok=True,
            blur_score=blur_score,
            face_blur_score=face_blur_score,
            blur_threshold=blur_threshold_used,
            brightness=brightness,
            num_faces=num_faces,
            det_confidence=det_confidence,
            score=score,
            result_code=final_result_code,
            quality_issue=quality_issue,
            stopped_stage=final_stopped,
            failure_reason=final_reason,
            step_timings_ms=timings,
            attendance_saved=attendance_saved,
            diagnostic=diagnostic,
        )
        analysis_meta = {
            "capture_id": None,
            "transaction_id": tx_id,
            "attempt": att_no,
            "max_attempts": 3,
            "device_code": device_code,
            "session_id": session.id,
            "session_code": session.session_code,
            "student_id": student.id,
            "mssv": clean_mssv,
            "student_name": student_name,
            "has_reference_image": has_ref_img,
            "captured_at": datetime.now().isoformat(),
            "jpeg_bytes": jpeg_len,
            "width": img_w,
            "height": img_h,
            "blur_score": blur_score,
            "face_blur_score": face_blur_score,
            "blur_threshold": blur_threshold_used,
            "threshold_eval": evaluate_blur_thresholds(blur_score, face_blur_score),
            "brightness": brightness,
            "min_brightness": runtime_cfg["min_brightness"],
            "max_brightness": runtime_cfg["max_brightness"],
            "num_faces": num_faces,
            "det_confidence": det_confidence,
            "bbox": bbox,
            "landmarks": landmarks,
            "score": score,
            "match_threshold": runtime_cfg["sface_threshold"],
            "uncertain_lower": settings.FACE_UNCERTAIN_LOWER,
            "result_code": final_result_code,
            "quality_issue": quality_issue,
            "stopped_stage": final_stopped,
            "diagnostic": diagnostic,
            "step_timings_ms": timings,
            "processing_time_ms": ai_proc_ms,
            "failure_reason": final_reason,
            "remediation": build_remediation_hint(final_result_code, quality_issue),
            "pipeline_steps": steps,
        }
        if not attendance_saved:
            capture_id = self._save_debug_esp32_capture(
                device_code, raw_jpeg_bytes, analysis_meta,
                query_img=query_img, faces_raw=faces_raw, aligned_img=aligned_img,
            )
            analysis_meta["capture_id"] = capture_id

        if not is_match:
            if result_code in ["NO_MATCH", "UNCERTAIN"]:
                _, _, rem_attempts = self.register_failure(student.id, session.id)

            total_time_ms = (time.perf_counter() - overall_start) * 1000
            self._log_rejection(
                session.id,
                student.id,
                device,
                device_code,
                request_id,
                result_code,
                failure_reason or result_code,
                total_time_ms,
                score=score,
                transaction_id=tx_id,
                attempt_number=att_no,
                capture_id=capture_id,
                analysis_dict=analysis_meta,
            )
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, result_code, failure_reason)
            return AttendanceVerifyResponse(
                success=False,
                result_code=result_code,
                mssv=clean_mssv,
                student_name=student_name,
                class_name=session_class_name,
                subject_name=subject_name,
                session_code=session.session_code,
                card_uid=norm_uid or None,
                request_id=request_id,
                verification_score=score,
                failure_reason=failure_reason,
                processing_time_ms=round(total_time_ms, 2),
                device_state=dev_state,
                remaining_attempts=rem_attempts,
                retryable=(result_code in ("LOW_QUALITY", "NO_FACE")),
                quality_issue=quality_issue,
                blur_score=blur_score,
                brightness=brightness,
                num_faces=num_faces,
            )

        if session_closed_mid_flight:
            total_time_ms = (time.perf_counter() - overall_start) * 1000
            self._log_rejection(
                session.id,
                student.id,
                device,
                device_code,
                request_id,
                "SESSION_CLOSED",
                final_reason or "SESSION_CLOSED",
                total_time_ms,
                score=score,
                transaction_id=tx_id,
                attempt_number=att_no,
                capture_id=capture_id,
                analysis_dict=analysis_meta,
            )
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "SESSION_CLOSED")
            return AttendanceVerifyResponse(
                success=False,
                result_code="SESSION_CLOSED",
                mssv=clean_mssv,
                student_name=student_name,
                class_name=session_class_name,
                subject_name=subject_name,
                session_code=session.session_code,
                card_uid=norm_uid or None,
                request_id=request_id,
                verification_score=score,
                failure_reason=final_reason,
                processing_time_ms=round(total_time_ms, 2),
                device_state=dev_state,
                remaining_attempts=read_ai_parameters()["max_verification_attempts"],
                retryable=False,
                quality_issue=None,
                blur_score=blur_score,
                brightness=brightness,
                num_faces=num_faces,
            )

        # 9. Xác minh THÀNH CÔNG -> Xác định đúng giờ ('present') hay đi muộn ('late')
        late_minutes = session.late_after_minutes if session.late_after_minutes is not None else 15
        late_cutoff = session.start_time + timedelta(minutes=late_minutes)
        att_status = "late" if now_dt > late_cutoff else "present"

        try:
            # Giữ quyền ghi trên phiên đến khi bản ghi và kết quả retry đã commit.
            accepting = self.db.execute(update(AttendanceSession).where(
                AttendanceSession.id == session.id,
                AttendanceSession.status == "active",
                AttendanceSession.start_time <= now_dt,
                AttendanceSession.end_time > now_dt,
            ).values(status="active"))
            if accepting.rowcount != 1:
                self.db.rollback()
                raise AttendanceException(409, "SESSION_CLOSED", "Buổi học đã đóng trong lúc xác minh.")
            if device:
                self.db.refresh(device)
                if self._issuing_card(device):
                    self.db.rollback()
                    raise AttendanceException(409, "DEVICE_ISSUING_CARD", "Thiết bị đang cấp thẻ.")
                if device.status == "disabled" or device.current_session_id not in (None, session.id):
                    self.db.rollback()
                    raise AttendanceException(409, "SESSION_CLOSED", "Thiết bị không còn phục vụ buổi học này.")
            if rfid_card:
                self.db.refresh(rfid_card)
                if rfid_card.status != "active" or rfid_card.student_id != student.id:
                    self.db.rollback()
                    raise AttendanceException(409, "CARD_REVOKED", "Thẻ không còn hiệu lực trong lúc xác minh.")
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

            if rfid_card:
                rfid_card.last_used_at = now_dt

            total_time_ms = (time.perf_counter() - overall_start) * 1000
            verification_log = VerificationLog(
                    session_id=session.id,
                    student_id=student.id,
                    device_id=device_id,
                    request_id=request_id,
                    transaction_id=tx_id,
                    attempt_number=att_no,
                    capture_id=capture_id,
                    analysis_json=json.dumps(analysis_meta, ensure_ascii=False),
                    result_code="MATCH",
                    verification_score=score,
                    processing_time_ms=round(total_time_ms, 2),
                    failure_reason=None,
            )
            self.db.add(verification_log)
            self.db.add(
                DeviceActivityLog(
                    device_id=device_id,
                    device_code=device_code,
                    event_type="attendance_verify",
                    severity="info",
                    message=f"Điểm danh thành công ({att_status}) MSSV={clean_mssv} tại {session.session_code}.",
                )
            )

            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "MATCH")
            resp = AttendanceVerifyResponse(
                success=True,
                result_code="MATCH",
                attendance_status=att_status,
                mssv=clean_mssv,
                student_name=student_name,
                class_name=session_class_name,
                subject_name=subject_name,
                session_code=session.session_code,
                card_uid=norm_uid or None,
                request_id=request_id,
                replayed=False,
                verification_score=score,
                failure_reason=None if att_status == "present" else "Điểm danh thành công (Đi muộn).",
                attendance_time=now_dt,
                processing_time_ms=round(total_time_ms, 2),
                device_state=dev_state,
                remaining_attempts=read_ai_parameters()["max_verification_attempts"],
                retryable=False,
                quality_issue=None,
                blur_score=blur_score,
                brightness=brightness,
                num_faces=num_faces,
            )
            self._save_idempotency(request_id, endpoint_key, device_code, resp, fingerprint)
            self.db.commit()
            capture_id = self._save_debug_esp32_capture(
                device_code, raw_jpeg_bytes, analysis_meta,
                query_img=query_img, faces_raw=faces_raw, aligned_img=aligned_img,
            )
            if capture_id:
                try:
                    verification_log.capture_id = capture_id
                    analysis_meta["capture_id"] = capture_id
                    verification_log.analysis_json = json.dumps(analysis_meta, ensure_ascii=False)
                    self.db.commit()
                except Exception:
                    self.db.rollback()
                    logger.exception("Không thể gắn ảnh debug vào log điểm danh đã lưu.")
            return resp

        except IntegrityError:
            self.db.rollback()
            cached = self._check_idempotency(request_id, endpoint_key, fingerprint)
            if cached is not None:
                return cached
            if not self.db.query(AttendanceRecord.id).filter_by(session_id=session.id, student_id=student.id).first():
                raise
            total_time_ms = (time.perf_counter() - overall_start) * 1000
            dev_state = LCDSimulator.render_state(clean_mssv, student_name, "ALREADY_ATTENDED")
            return AttendanceVerifyResponse(
                success=False,
                result_code="ALREADY_ATTENDED",
                mssv=clean_mssv,
                student_name=student_name,
                class_name=session_class_name,
                subject_name=subject_name,
                session_code=session.session_code,
                card_uid=norm_uid or None,
                request_id=request_id,
                failure_reason="Phát hiện yêu cầu điểm danh trùng lặp đồng thời.",
                processing_time_ms=round(total_time_ms, 2),
                device_state=dev_state,
                remaining_attempts=read_ai_parameters()["max_verification_attempts"],
                retryable=False,
                quality_issue=None,
                blur_score=blur_score,
                brightness=brightness,
                num_faces=num_faces,
            )
