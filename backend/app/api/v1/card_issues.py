"""Admin starts an issuance. The paired RC522 must reserve the UID and verify the write."""
import re
from datetime import timedelta
from pathlib import Path
from secrets import compare_digest
from uuid import uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import require_admin
from app.core.config import settings
from app.db.database import get_db
from app.models import CameraTest, CardIssue, Student
from app.schemas.student import CardUID
from app.services.session_service import local_now

router = APIRouter(prefix="/card-issues", tags=["Card issuance"])
KEY_FILE = Path(__file__).resolve().parents[3] / ".card-reader-key"
PENDING = ("waiting", "ready", "writing")


def reader_key():
    if settings.CARD_READER_KEY:
        return settings.CARD_READER_KEY
    try:
        return KEY_FILE.read_text(encoding="ascii").strip()
    except FileNotFoundError:
        return ""


def require_reader(response: Response, x_reader_code: str = Header(""), x_reader_key: str = Header("")) -> str:
    expected = reader_key()
    if not (x_reader_code and x_reader_code == settings.CARD_READER_CODE and expected
            and x_reader_key.isascii() and compare_digest(x_reader_key, expected)):
        raise HTTPException(403, "Đầu đọc chưa được ghép nối.", headers={"Cache-Control": "no-store"})
    response.headers["Cache-Control"] = "no-store"
    return x_reader_code


def reader_command(db, code):
    job = db.get(CardIssue, code)
    if not job or job.status not in ("waiting", "ready") or job.expires_at <= local_now():
        return {}
    if job.status == "waiting":
        updated = db.query(CardIssue).filter_by(request_id=job.request_id, status="waiting").update(
            {"status": "ready"})
        db.commit()
        if not updated:
            return {}
    return {"issue_id": job.request_id, "issue_mssv": job.mssv}


def describe(job):
    now = local_now()
    remaining = max(0, int((job.expires_at - now).total_seconds()))
    expired = job.status in PENDING and job.expires_at <= now
    return {
        "request_id": job.request_id, "reader": job.reader, "student_id": job.student_id,
        "status": "expired" if expired else job.status, "remaining": remaining,
        "message": "Yêu cầu cấp thẻ đã hết hạn." if expired else job.message,
        "card_uid": job.card_uid if job.status == "completed" else None,
    }


def lookup(db, request_id):
    job = db.query(CardIssue).filter_by(request_id=request_id).with_for_update().first()
    if not job:
        raise HTTPException(404, "Yêu cầu cấp thẻ không còn tồn tại.")
    return job


@router.post("/students/{student_id}", dependencies=[Depends(require_admin)])
def start_issue(student_id: int, db: Session = Depends(get_db)):
    student = db.get(Student, student_id)
    if not student:
        raise HTTPException(404, "Không tìm thấy sinh viên.")
    if student.card_uid:
        raise HTTPException(409, "Sinh viên đã có thẻ. Hãy tải lại danh sách.")
    if not re.fullmatch(r"[a-zA-Z0-9_-]{4,16}", student.mssv):
        raise HTTPException(400, "MSSV phải có từ 4 đến 16 ký tự ASCII để ghi vào thẻ.")
    if not reader_key():
        raise HTTPException(503, "Hãy biên dịch và nạp firmware cấp thẻ cho ESP32 trước.")
    now = local_now()
    reader = settings.CARD_READER_CODE
    test = db.get(CameraTest, reader)
    if test and test.expires_at > now:
        raise HTTPException(409, "Hãy dừng Test ảnh trên Dashboard trước khi cấp thẻ.")
    existing = db.get(CardIssue, reader, with_for_update=True)
    if existing and existing.status in PENDING and existing.expires_at > now:
        if existing.student_id == student.id:
            return describe(existing)
        raise HTTPException(409, "RC522 đang cấp thẻ cho sinh viên khác.")
    if existing:
        db.delete(existing)
        db.flush()
    job = CardIssue(reader=reader, request_id=uuid4().hex, student_id=student.id,
                    mssv=student.mssv, status="waiting", expires_at=now + timedelta(seconds=90))
    db.add(job)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Đầu đọc đang bận. Vui lòng thử lại.")
    return describe(job)


@router.get("/{request_id}", dependencies=[Depends(require_admin)])
def get_issue(request_id: str, db: Session = Depends(get_db)):
    return describe(lookup(db, request_id))


@router.delete("/{request_id}", dependencies=[Depends(require_admin)])
def cancel_issue(request_id: str, db: Session = Depends(get_db)):
    job = lookup(db, request_id)
    if job.status == "writing" and job.expires_at > local_now():
        raise HTTPException(409, "Đầu đọc đang ghi thẻ. Vui lòng giữ nguyên thẻ.")
    if job.status in ("waiting", "ready"):
        db.query(CardIssue).filter(CardIssue.request_id == request_id,
                                   CardIssue.status.in_(("waiting", "ready"))).update({"status": "cancelled"})
        db.commit()
    return describe(job)


class CardScan(BaseModel):
    card_uid: CardUID


class WriteResult(CardScan):
    readback: str = Field(default="", max_length=16)
    error: str = Field(default="", max_length=200)


@router.post("/{request_id}/reserve", dependencies=[Depends(require_reader)])
def reserve(request_id: str, scan: CardScan, db: Session = Depends(get_db)):
    job = lookup(db, request_id)
    if not scan.card_uid or job.status != "ready" or job.expires_at <= local_now():
        raise HTTPException(409, "Yêu cầu không còn hiệu lực.")
    student = db.get(Student, job.student_id)
    if not student or student.card_uid or student.mssv != job.mssv:
        raise HTTPException(409, "Hồ sơ sinh viên đã thay đổi.")
    if db.query(Student).filter_by(card_uid=scan.card_uid).first():
        job.status = "failed"
        job.message = "UID thẻ đã được đăng ký cho sinh viên khác."
        db.commit()
        raise HTTPException(409, job.message)
    changed = db.query(CardIssue).filter_by(request_id=request_id, status="ready").filter(
        CardIssue.expires_at > local_now()).update({
            "status": "writing", "card_uid": scan.card_uid,
            "expires_at": local_now() + timedelta(seconds=60),
        })
    if not changed:
        raise HTTPException(409, "Yêu cầu cấp thẻ đã bị hủy.")
    db.commit()
    return {"mssv": job.mssv}


@router.post("/{request_id}/result", dependencies=[Depends(require_reader)])
def finish_issue(request_id: str, result: WriteResult, db: Session = Depends(get_db)):
    job = lookup(db, request_id)
    if job.status == "completed" and job.card_uid == result.card_uid and job.mssv == result.readback:
        return describe(job)  # Retry after a lost HTTP response.
    if job.status not in ("ready", "writing") or job.expires_at <= local_now():
        raise HTTPException(409, "Yêu cầu cấp thẻ đã kết thúc.")
    if job.status == "writing" and result.card_uid != job.card_uid:
        raise HTTPException(409, "UID không khớp với thẻ đang ghi.")
    if result.error:
        job.status, job.message = "failed", result.error
    elif job.status != "writing" or not result.card_uid or result.readback != job.mssv:
        raise HTTPException(409, "Chưa xác nhận được MSSV đọc lại từ thẻ.")
    else:
        try:
            changed = db.query(Student).filter_by(id=job.student_id, mssv=job.mssv, card_uid=None).update(
                {"card_uid": result.card_uid})
        except IntegrityError as exc:
            db.rollback()
            raise HTTPException(409, "UID đã được dùng cho sinh viên khác.") from exc
        if not changed:
            raise HTTPException(409, "Hồ sơ sinh viên đã thay đổi.")
        job.status = "completed"
    db.commit()
    return describe(job)
