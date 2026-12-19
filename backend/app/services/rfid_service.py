import json
import uuid
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import AttendanceException, RfidCardException
from app.models.card_issuance_job import CardIssuanceJob
from app.models.device import Device
from app.models.device_activity_log import DeviceActivityLog
from app.models.idempotency_record import ApiIdempotencyRecord
from app.models.rfid_card import RfidCard
from app.models.rfid_card_history import RfidCardHistory
from app.models.student import Student
from app.models.user import User


def normalize_card_uid(raw_uid: Optional[str]) -> str:
    if not raw_uid:
        return ""
    cleaned = "".join(ch for ch in raw_uid.strip().upper() if ch.isalnum())
    return cleaned


class RfidService:
    def __init__(self, db: Session):
        self.db = db

    def expire_stale_jobs(self) -> int:
        now = datetime.now()
        stale_jobs = (
            self.db.query(CardIssuanceJob)
            .filter(
                CardIssuanceJob.status.in_(["pending", "in_progress"]),
                CardIssuanceJob.expires_at < now,
            )
            .all()
        )
        count = 0
        for job in stale_jobs:
            job.status = "expired"
            job.failure_code = "JOB_EXPIRED"
            job.failure_reason = "Hết thời gian chờ đặt thẻ lên đầu đọc RC522."
            self.db.add(
                RfidCardHistory(
                    card_uid=job.card_uid,
                    student_id=job.student_id,
                    device_id=job.device_id,
                    job_id=job.id,
                    action="write_failed",
                    details=f"Lệnh cấp thẻ {job.job_code} đã hết hạn.",
                )
            )
            count += 1
        if count:
            self.db.commit()
        return count

    def _serialize_card(self, card: RfidCard) -> Dict[str, Any]:
        st = card.student
        cls_name = st.student_class.class_name if (st and st.student_class) else None
        return {
            "id": card.id,
            "card_uid": card.card_uid,
            "student_id": card.student_id,
            "mssv": st.mssv if st else None,
            "student_name": st.full_name if st else None,
            "class_name": cls_name,
            "status": card.status,
            "issued_at": card.issued_at,
            "locked_reason": card.locked_reason,
            "revoked_reason": card.revoked_reason,
            "revoked_at": card.revoked_at,
            "last_used_at": card.last_used_at,
        }

    def _serialize_job(self, job: CardIssuanceJob) -> Dict[str, Any]:
        return {
            "id": job.id,
            "job_code": job.job_code,
            "student_id": job.student_id,
            "mssv": job.target_mssv,
            "student_name": job.student.full_name if job.student else None,
            "device_id": job.device_id,
            "device_code": job.device.device_code if job.device else None,
            "device_name": job.device.device_name if job.device else None,
            "action_type": job.action_type,
            "status": job.status,
            "card_uid": job.card_uid,
            "failure_code": job.failure_code,
            "failure_reason": job.failure_reason,
            "expires_at": job.expires_at,
            "completed_at": job.completed_at,
            "created_at": job.created_at,
        }

    def list_cards(
        self,
        student_id: Optional[int] = None,
        status: Optional[str] = None,
        search: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        q = self.db.query(RfidCard).join(Student, RfidCard.student_id == Student.id)
        if student_id is not None:
            q = q.filter(RfidCard.student_id == student_id)
        if status:
            q = q.filter(RfidCard.status == status)
        if search:
            term = f"%{search.strip()}%"
            q = q.filter(
                (RfidCard.card_uid.ilike(term))
                | (Student.mssv.ilike(term))
                | (Student.full_name.ilike(term))
            )
        cards = q.order_by(RfidCard.id.desc()).all()
        return [self._serialize_card(c) for c in cards]

    def get_card_by_uid(self, raw_uid: str) -> Dict[str, Any]:
        uid = normalize_card_uid(raw_uid)
        if not uid:
            raise RfidCardException("INVALID_CARD_UID", "UID thẻ không hợp lệ.", 400)
        card = self.db.query(RfidCard).filter(RfidCard.card_uid == uid).first()
        if not card:
            raise RfidCardException("CARD_NOT_REGISTERED", f"Thẻ UID {uid} chưa được đăng ký trong hệ thống.", 404, {"card_uid": uid})
        return self._serialize_card(card)

    def lock_card(self, card_id: int, reason: Optional[str], performed_by: User) -> Dict[str, Any]:
        card = self.db.query(RfidCard).filter(RfidCard.id == card_id).first()
        if not card:
            raise RfidCardException("CARD_NOT_FOUND", "Không tìm thấy thông tin thẻ RFID.", 404)
        if card.status in ("revoked", "lost"):
            raise RfidCardException("CARD_ALREADY_REVOKED", "Thẻ đã bị thu hồi hoặc báo mất, không thể khóa.", 400)

        card.status = "locked"
        card.locked_reason = reason or "Quản trị viên tạm khóa thẻ"
        self.db.add(
            RfidCardHistory(
                card_id=card.id,
                card_uid=card.card_uid,
                student_id=card.student_id,
                action="locked",
                performed_by=performed_by.id,
                details=card.locked_reason,
            )
        )
        self.db.commit()
        self.db.refresh(card)
        return self._serialize_card(card)

    def unlock_card(self, card_id: int, reason: Optional[str], performed_by: User) -> Dict[str, Any]:
        card = self.db.query(RfidCard).filter(RfidCard.id == card_id).first()
        if not card:
            raise RfidCardException("CARD_NOT_FOUND", "Không tìm thấy thông tin thẻ RFID.", 404)
        if card.status != "locked":
            raise RfidCardException("CARD_NOT_LOCKED", f"Chỉ có thể mở khóa thẻ đang ở trạng thái 'locked' (hiện tại: {card.status}).", 400)

        other_active = (
            self.db.query(RfidCard)
            .filter(
                RfidCard.student_id == card.student_id,
                RfidCard.status == "active",
                RfidCard.id != card.id,
            )
            .first()
        )
        if other_active:
            raise RfidCardException(
                "STUDENT_ALREADY_HAS_ACTIVE_CARD",
                f"Sinh viên đã có thẻ đang hoạt động ({other_active.card_uid}). Hãy thu hồi thẻ đó trước khi mở khóa thẻ này.",
                409,
            )

        card.status = "active"
        card.locked_reason = None
        self.db.add(
            RfidCardHistory(
                card_id=card.id,
                card_uid=card.card_uid,
                student_id=card.student_id,
                action="unlocked",
                performed_by=performed_by.id,
                details=reason or "Mở khóa thẻ RFID",
            )
        )
        self.db.commit()
        self.db.refresh(card)
        return self._serialize_card(card)

    def revoke_card(
        self,
        card_id: int,
        reason: Optional[str],
        mark_lost: bool,
        performed_by: User,
    ) -> Dict[str, Any]:
        card = self.db.query(RfidCard).filter(RfidCard.id == card_id).first()
        if not card:
            raise RfidCardException("CARD_NOT_FOUND", "Không tìm thấy thông tin thẻ RFID.", 404)
        if card.status in ("revoked", "lost"):
            raise RfidCardException("CARD_ALREADY_REVOKED", "Thẻ đã bị thu hồi trước đó.", 400)

        new_status = "lost" if mark_lost else "revoked"
        card.status = new_status
        card.revoked_reason = reason or ("Báo mất thẻ" if mark_lost else "Thu hồi thẻ")
        card.revoked_at = datetime.now()
        self.db.add(
            RfidCardHistory(
                card_id=card.id,
                card_uid=card.card_uid,
                student_id=card.student_id,
                action="marked_lost" if mark_lost else "revoked",
                performed_by=performed_by.id,
                details=card.revoked_reason,
            )
        )
        self.db.commit()
        self.db.refresh(card)
        return self._serialize_card(card)

    def list_history(
        self,
        student_id: Optional[int] = None,
        card_uid: Optional[str] = None,
        limit: int = 100,
    ) -> List[Dict[str, Any]]:
        q = self.db.query(RfidCardHistory)
        if student_id is not None:
            q = q.filter(RfidCardHistory.student_id == student_id)
        if card_uid:
            q = q.filter(RfidCardHistory.card_uid == normalize_card_uid(card_uid))
        rows = q.order_by(RfidCardHistory.id.desc()).limit(limit).all()
        result = []
        for r in rows:
            result.append({
                "id": r.id,
                "card_id": r.card_id,
                "card_uid": r.card_uid,
                "student_id": r.student_id,
                "mssv": r.student.mssv if r.student else None,
                "student_name": r.student.full_name if r.student else None,
                "device_code": r.device.device_code if r.device else None,
                "action": r.action,
                "performed_by_name": r.performer.full_name if r.performer else None,
                "details": r.details,
                "created_at": r.created_at,
            })
        return result

    def create_issuance_job(
        self,
        student_id: int,
        device_id: int,
        action_type: str,
        expires_in_seconds: Optional[int],
        requested_by: User,
    ) -> Dict[str, Any]:
        self.expire_stale_jobs()

        if action_type not in ("issue_new", "reissue"):
            raise RfidCardException("INVALID_ACTION_TYPE", "action_type phải là 'issue_new' hoặc 'reissue'.", 400)

        student = self.db.query(Student).filter(Student.id == student_id).first()
        if not student:
            raise RfidCardException("STUDENT_NOT_FOUND", "Không tìm thấy sinh viên.", 404)
        if student.status != "active":
            raise RfidCardException("STUDENT_INACTIVE", f"Sinh viên {student.mssv} đang ở trạng thái '{student.status}', không thể cấp thẻ.", 400)

        device = self.db.query(Device).filter(Device.id == device_id).first()
        if not device:
            raise RfidCardException("DEVICE_NOT_FOUND", "Không tìm thấy thiết bị ESP32.", 404)
        if device.status == "disabled":
            raise RfidCardException("DEVICE_DISABLED", f"Thiết bị {device.device_code} đã bị vô hiệu hóa.", 403)
        if device.device_type != "esp32_hardware":
            raise RfidCardException("INVALID_DEVICE_TYPE", "Chỉ thiết bị ESP32 phần cứng mới hỗ trợ ghi thẻ RFID.", 400)
        if device.status != "online":
            raise RfidCardException(
                "DEVICE_OFFLINE",
                f"Thiết bị {device.device_code} hiện đang offline. Vui lòng bật ESP32 và chờ kết nối.",
                400,
            )

        # Kiểm tra không có 2 yêu cầu đồng thời trên cùng thiết bị
        busy_job = (
            self.db.query(CardIssuanceJob)
            .filter(
                CardIssuanceJob.device_id == device.id,
                CardIssuanceJob.status.in_(["pending", "in_progress"]),
            )
            .first()
        )
        if busy_job:
            raise RfidCardException(
                "ISSUANCE_IN_PROGRESS",
                f"Thiết bị {device.device_code} đang xử lý lệnh cấp thẻ {busy_job.job_code} cho MSSV {busy_job.target_mssv}.",
                409,
                {"busy_job_code": busy_job.job_code},
            )

        # Nếu cấp mới hoàn toàn mà SV đang có thẻ active -> yêu cầu chọn cấp lại (reissue)
        active_card = (
            self.db.query(RfidCard)
            .filter(RfidCard.student_id == student.id, RfidCard.status == "active")
            .first()
        )
        if action_type == "issue_new" and active_card:
            raise RfidCardException(
                "STUDENT_ALREADY_HAS_ACTIVE_CARD",
                f"Sinh viên {student.mssv} đã có thẻ hoạt động (UID: {active_card.card_uid}). Chọn 'Cấp lại thẻ' nếu bị mất/hỏng.",
                409,
                {"active_card_uid": active_card.card_uid},
            )

        ttl = expires_in_seconds or settings.CARD_ISSUANCE_TTL_SECONDS
        job_code = f"ISS_{uuid.uuid4().hex[:8].upper()}"
        job = CardIssuanceJob(
            job_code=job_code,
            student_id=student.id,
            device_id=device.id,
            requested_by=requested_by.id,
            action_type=action_type,
            target_mssv=student.mssv,
            status="pending",
            expires_at=datetime.now() + timedelta(seconds=ttl),
        )
        try:
            self.db.add(job)
            self.db.add(
                DeviceActivityLog(
                    device_id=device.id,
                    device_code=device.device_code,
                    event_type="card_issue_created",
                    severity="info",
                    message=f"Tạo lệnh {action_type} ({job_code}) cho MSSV {student.mssv}.",
                )
            )
            self.db.commit()
            self.db.refresh(job)
        except IntegrityError:
            self.db.rollback()
            raise RfidCardException(
                "ISSUANCE_IN_PROGRESS",
                f"Thiết bị {device.device_code} đang có lệnh cấp thẻ khác đang hoạt động.",
                409,
            )
        return self._serialize_job(job)

    def list_jobs(self, limit: int = 30, device_id: Optional[int] = None) -> List[Dict[str, Any]]:
        self.expire_stale_jobs()
        q = self.db.query(CardIssuanceJob)
        if device_id is not None:
            q = q.filter(CardIssuanceJob.device_id == device_id)
        jobs = q.order_by(CardIssuanceJob.id.desc()).limit(limit).all()
        return [self._serialize_job(j) for j in jobs]

    def get_job(self, job_code: str) -> Dict[str, Any]:
        self.expire_stale_jobs()
        job = self.db.query(CardIssuanceJob).filter(CardIssuanceJob.job_code == job_code).first()
        if not job:
            raise RfidCardException("JOB_NOT_FOUND", f"Không tìm thấy lệnh cấp thẻ {job_code}.", 404)
        return self._serialize_job(job)

    def cancel_job(self, job_code: str, performed_by: User) -> Dict[str, Any]:
        self.expire_stale_jobs()
        job = self.db.query(CardIssuanceJob).filter(CardIssuanceJob.job_code == job_code).first()
        if not job:
            raise RfidCardException("JOB_NOT_FOUND", f"Không tìm thấy lệnh cấp thẻ {job_code}.", 404)
        if job.status not in ("pending", "in_progress"):
            raise RfidCardException("JOB_NOT_CANCELLABLE", f"Lệnh đã kết thúc ({job.status}), không thể hủy.", 400)

        job.status = "cancelled"
        job.failure_code = "CANCELLED_BY_USER"
        job.failure_reason = f"Đã hủy bởi {performed_by.full_name}."
        self.db.add(
            DeviceActivityLog(
                device_id=job.device_id,
                device_code=job.device.device_code if job.device else "UNKNOWN",
                event_type="card_issue_cancelled",
                severity="warning",
                message=f"Lệnh cấp thẻ {job.job_code} đã bị hủy.",
            )
        )
        self.db.commit()
        self.db.refresh(job)
        return self._serialize_job(job)

    def get_pending_job_for_device(self, device: Optional[Device]) -> Dict[str, Any]:
        self.expire_stale_jobs()
        if not device:
            return {"has_job": False}

        job = (
            self.db.query(CardIssuanceJob)
            .filter(
                CardIssuanceJob.device_id == device.id,
                CardIssuanceJob.status.in_(["pending", "in_progress"]),
            )
            .order_by(CardIssuanceJob.id.asc())
            .first()
        )
        if not job:
            return {"has_job": False}

        rem = max(0, int((job.expires_at - datetime.now()).total_seconds()))
        return {
            "has_job": True,
            "job_code": job.job_code,
            "action_type": job.action_type,
            "student_id": job.student_id,
            "mssv": job.target_mssv,
            "student_name": job.student.full_name if job.student else None,
            "expires_in_seconds": rem,
        }

    def claim_job_for_device(self, job_code: str, device: Device) -> Dict[str, Any]:
        self.expire_stale_jobs()
        job = self.db.query(CardIssuanceJob).filter(CardIssuanceJob.job_code == job_code).first()
        if not job:
            raise RfidCardException("JOB_NOT_FOUND", "Không tìm thấy lệnh cấp thẻ.", 404)
        if job.device_id != device.id:
            raise RfidCardException("JOB_DEVICE_MISMATCH", "Lệnh cấp thẻ không thuộc thiết bị này.", 403)
        if job.status in ("cancelled", "expired", "completed", "failed"):
            raise RfidCardException("JOB_ALREADY_ENDED", f"Lệnh cấp thẻ đang ở trạng thái {job.status}.", 409)

        job.status = "in_progress"
        self.db.commit()
        self.db.refresh(job)
        return self._serialize_job(job)

    def check_card_before_write(
        self,
        job_code: str,
        device: Device,
        raw_card_uid: str,
        current_block_mssv: Optional[str] = None,
        *, reserve: bool = True,
        allow_expired: bool = False,
    ) -> Dict[str, Any]:
        self.expire_stale_jobs()
        job = self.db.query(CardIssuanceJob).filter(CardIssuanceJob.job_code == job_code).first()
        if not job or job.device_id != device.id:
            return {"allowed": False, "error_code": "JOB_NOT_FOUND", "message": "Lenh cap the khong ton tai hoac sai thiet bi."}
        if job.status in ("cancelled", "completed", "failed") or (job.status == "expired" and not allow_expired):
            return {"allowed": False, "error_code": "JOB_NOT_ACTIVE", "message": f"Lenh cap the da ket thuc ({job.status})."}

        uid = normalize_card_uid(raw_card_uid)
        if not uid:
            return {"allowed": False, "error_code": "INVALID_CARD_UID", "message": "UID the khong hop le."}

        existing = self.db.query(RfidCard).filter(RfidCard.card_uid == uid).first()
        if existing:
            if existing.student_id != job.student_id and existing.status in ("active", "locked"):
                other_mssv = existing.student.mssv if existing.student else str(existing.student_id)
                return {
                    "allowed": False,
                    "error_code": "CARD_OWNED_BY_OTHER_STUDENT",
                    "message": f"The UID {uid} dang gan cho SV {other_mssv}. Khong duoc ghi de!",
                }
            if existing.student_id != job.student_id and existing.status in ("revoked", "lost"):
                return {
                    "allowed": False,
                    "error_code": "CARD_REVOKED_OTHER_STUDENT",
                    "message": f"The UID {uid} thuoc lich su cua sinh vien khac.",
                }
            if existing.student_id == job.student_id and existing.status in ("revoked", "lost"):
                return {
                    "allowed": False,
                    "error_code": "CARD_PREVIOUSLY_REVOKED",
                    "message": f"The UID {uid} da bi thu hoi/bao mat truoc do.",
                }

        # Bảo vệ thêm nếu Block 4 đang chứa MSSV của sinh viên khác
        block_clean = (current_block_mssv or "").strip()
        if block_clean and block_clean != job.target_mssv:
            other_st = self.db.query(Student).filter(Student.mssv == block_clean).first()
            if other_st:
                return {
                    "allowed": False,
                    "error_code": "CARD_HAS_OTHER_MSSV",
                    "message": f"The dang chua MSSV {block_clean}. Hay dung the trang hoac the cua SV {job.target_mssv}.",
                }

        if job.card_uid and job.card_uid != uid:
            return {"allowed": False, "error_code": "JOB_CARD_CHANGED", "message": "Đặt lại đúng thẻ đã kiểm tra."}
        reserved = self.db.query(CardIssuanceJob.id).filter(
            CardIssuanceJob.id != job.id, CardIssuanceJob.card_uid == uid,
            CardIssuanceJob.status.in_(("pending", "in_progress")),
        ).first()
        if reserved:
            return {"allowed": False, "error_code": "CARD_RESERVED", "message": "Thẻ đang được xử lý bởi lệnh khác."}
        if reserve:
            job.card_uid = uid
            try:
                self.db.commit()
            except IntegrityError:
                self.db.rollback()
                return {"allowed": False, "error_code": "CARD_RESERVED", "message": "Thẻ đang được xử lý bởi lệnh khác."}
        return {"allowed": True, "error_code": None, "message": "Thẻ hợp lệ, sẵn sàng ghi Block 4."}

    def report_job_result(
        self,
        job_code: str,
        device: Device,
        success: bool,
        raw_card_uid: Optional[str],
        mssv_written: Optional[str],
        failure_code: Optional[str],
        failure_reason: Optional[str],
        request_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        # Kiểm tra idempotency nếu ESP32 retry report
        endpoint_key = f"rfid_report:{job_code}"
        if request_id:
            cached = (
                self.db.query(ApiIdempotencyRecord)
                .filter(
                    ApiIdempotencyRecord.request_id == request_id,
                    ApiIdempotencyRecord.endpoint == endpoint_key,
                )
                .first()
            )
            if cached:
                if cached.device_code != device.device_code:
                    raise RfidCardException("JOB_DEVICE_MISMATCH", "Lệnh không thuộc thiết bị này.", 403)
                return json.loads(cached.response_json)

        self.expire_stale_jobs()
        job = self.db.query(CardIssuanceJob).filter(CardIssuanceJob.job_code == job_code).first()
        if not job:
            raise RfidCardException("JOB_NOT_FOUND", f"Không tìm thấy lệnh cấp thẻ {job_code}.", 404)
        if job.device_id != device.id:
            raise RfidCardException("JOB_DEVICE_MISMATCH", "Lệnh cấp thẻ không thuộc thiết bị này.", 403)

        # Nếu lệnh đã hoàn thành trước đó với cùng UID (chống duplicate report)
        uid = normalize_card_uid(raw_card_uid)
        if job.status == "completed" and success:
            if uid != job.card_uid:
                raise RfidCardException("JOB_CARD_CHANGED", "UID không khớp lệnh đã hoàn thành.", 409)
            return self._serialize_job(job)
        if not success:
            if job.status in ("pending", "in_progress"):
                job.status = "expired" if failure_code == "TIMEOUT" else "failed"
                job.card_uid = uid or None
                job.failure_code = failure_code or "WRITE_FAILED"
                job.failure_reason = failure_reason or "Ghi thẻ trên RC522 thất bại."
                self.db.add(
                    RfidCardHistory(
                        card_uid=uid or None,
                        student_id=job.student_id,
                        device_id=device.id,
                        job_id=job.id,
                        action="write_failed",
                        performed_by=job.requested_by,
                        details=f"{job.failure_code}: {job.failure_reason}",
                    )
                )
                self.db.add(
                    DeviceActivityLog(
                        device_id=device.id,
                        device_code=device.device_code,
                        event_type="card_issue_fail",
                        severity="warning",
                        message=f"Lệnh {job.job_code} thất bại: {job.failure_reason}",
                    )
                )
                self.db.commit()
                self.db.refresh(job)
            resp = self._serialize_job(job)
            if request_id:
                self._save_idempotency(request_id, endpoint_key, device.device_code, resp)
            return resp

        # success == True -> Kiểm tra chống ghi đè / trùng UID rồi lưu trong Transaction
        if not uid:
            raise RfidCardException("INVALID_CARD_UID", "Thiếu UID thẻ khi báo cáo ghi thành công.", 400)
        if mssv_written and mssv_written.strip() != job.target_mssv:
            raise RfidCardException("MSSV_MISMATCH", "MSSV ghi vào thẻ không khớp với lệnh cấp thẻ.", 400)

        if job.card_uid != uid:
            raise RfidCardException("CARD_NOT_RESERVED", "UID chưa được kiểm tra cho lệnh cấp thẻ.", 409)
        if job.status == "expired" and self.db.query(RfidCard.id).filter(
            RfidCard.student_id == job.student_id, RfidCard.issued_at > job.created_at,
            RfidCard.card_uid != uid,
        ).first():
            raise RfidCardException("ISSUANCE_REVIEW_REQUIRED", "Đã có thẻ cấp mới hơn. Cần đối soát thẻ vừa ghi.", 409)
        check = self.check_card_before_write(job_code, device, uid, mssv_written, reserve=False, allow_expired=True)
        if not check["allowed"]:
            raise RfidCardException(check["error_code"] or "CARD_NOT_ALLOWED", check["message"], 409)

        now = datetime.now()
        try:
            # 1. Vô hiệu hóa các thẻ active/locked cũ của sinh viên nếu cấp mới/cấp lại
            old_cards = (
                self.db.query(RfidCard)
                .filter(
                    RfidCard.student_id == job.student_id,
                    RfidCard.status.in_(["active", "locked"]),
                    RfidCard.card_uid != uid,
                )
                .all()
            )
            for oc in old_cards:
                oc.status = "lost" if job.action_type == "reissue" else "revoked"
                oc.revoked_reason = (
                    f"Tự động báo mất/thay thế do cấp lại thẻ mới {uid}"
                    if job.action_type == "reissue"
                    else f"Thay thế bằng thẻ mới {uid}"
                )
                oc.revoked_at = now
                self.db.add(
                    RfidCardHistory(
                        card_id=oc.id,
                        card_uid=oc.card_uid,
                        student_id=job.student_id,
                        device_id=device.id,
                        job_id=job.id,
                        action="marked_lost" if job.action_type == "reissue" else "revoked",
                        performed_by=job.requested_by,
                        details=oc.revoked_reason,
                    )
                )

            # 2. Tạo hoặc kích hoạt lại thẻ với UID vừa ghi
            card = self.db.query(RfidCard).filter(RfidCard.card_uid == uid).first()
            if card:
                card.status = "active"
                card.issued_at = now
                card.issued_by = job.requested_by
                card.locked_reason = None
                card.revoked_reason = None
                card.revoked_at = None
            else:
                card = RfidCard(
                    card_uid=uid,
                    student_id=job.student_id,
                    status="active",
                    issued_at=now,
                    issued_by=job.requested_by,
                )
                self.db.add(card)
                self.db.flush()

            job.status = "completed"
            job.card_uid = uid
            job.completed_at = now
            job.failure_code = None
            job.failure_reason = None

            self.db.add(
                RfidCardHistory(
                    card_id=card.id,
                    card_uid=uid,
                    student_id=job.student_id,
                    device_id=device.id,
                    job_id=job.id,
                    action="reissued" if job.action_type == "reissue" else "issued",
                    performed_by=job.requested_by,
                    details=f"Ghi MSSV {job.target_mssv} vào Block 4 qua thiết bị {device.device_code}.",
                )
            )
            self.db.add(
                DeviceActivityLog(
                    device_id=device.id,
                    device_code=device.device_code,
                    event_type="card_issue_complete",
                    severity="info",
                    message=f"Cấp thẻ thành công UID={uid} cho MSSV {job.target_mssv}.",
                )
            )
            self.db.commit()
            self.db.refresh(job)
        except IntegrityError:
            self.db.rollback()
            raise RfidCardException(
                "CARD_BINDING_CONFLICT",
                "Xung đột ràng buộc dữ liệu khi liên kết thẻ RFID.",
                409,
            )

        resp = self._serialize_job(job)
        if request_id:
            self._save_idempotency(request_id, endpoint_key, device.device_code, resp)
        return resp

    def _save_idempotency(self, request_id: str, endpoint: str, device_code: str, payload: Dict[str, Any]):
        try:
            rec = ApiIdempotencyRecord(
                request_id=request_id,
                endpoint=endpoint,
                device_code=device_code,
                http_status=200,
                response_json=json.dumps(payload, default=str),
                expires_at=datetime.now() + timedelta(hours=settings.IDEMPOTENCY_TTL_HOURS),
            )
            self.db.add(rec)
            self.db.commit()
        except IntegrityError:
            self.db.rollback()
