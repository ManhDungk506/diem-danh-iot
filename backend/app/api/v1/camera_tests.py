from datetime import timedelta
from uuid import uuid4

import cv2
import numpy as np
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from sqlalchemy import func
from sqlalchemy.orm import Session, joinedload

from app.api.deps import require_admin
from app.api.v1.card_issues import PENDING, paired, reader_key, require_reader
from app.core.config import settings
from app.db.database import get_db
from app.models import CameraTest, CameraTestPhoto, CardIssue, Student
from app.schemas.student import normalize_uid
from app.services.session_service import local_now

router = APIRouter(prefix="/camera-tests", tags=["Camera tests"])
ADMIN = [Depends(require_admin)]
PAGE_SIZE = 6


def test_command(db, code, key):
    if not paired(code, key):
        return {}
    test = db.get(CameraTest, code)
    now = local_now()
    if not test or test.expires_at <= now:
        return {}
    test_id = test.test_id
    test.last_ping = now
    db.commit()
    return {"camera_test_id": test_id}


def state(test):
    now = local_now()
    active = bool(test and test.expires_at > now)
    return {
        "active": active,
        "remaining": max(0, int((test.expires_at - now).total_seconds())) if active else 0,
        "ready": bool(active and test.last_ping and now - test.last_ping < timedelta(seconds=12)),
    }


@router.post("/start", dependencies=ADMIN)
def start(db: Session = Depends(get_db)):
    reader = settings.CARD_READER_CODE
    if not reader_key():
        raise HTTPException(409, "Chưa ghép nối đầu đọc ESP32.")
    issue = db.get(CardIssue, reader)
    now = local_now()
    if issue and issue.status in PENDING and issue.expires_at > now:
        raise HTTPException(409, "Đang cấp thẻ. Hãy hoàn tất hoặc hủy cấp thẻ trước khi test.")
    test = db.get(CameraTest, reader)
    if not test:
        test = CameraTest(reader=reader)
        db.add(test)
    if not test.expires_at or test.expires_at <= now:
        test.test_id = uuid4().hex
        test.expires_at = now + timedelta(minutes=5)
        test.last_ping = None
        db.commit()
    return state(test)


@router.post("/stop", dependencies=ADMIN)
def stop(db: Session = Depends(get_db)):
    db.query(CameraTest).filter_by(reader=settings.CARD_READER_CODE).delete()
    db.commit()
    return state(None)


@router.get("", dependencies=ADMIN)
def history(before: int | None = Query(None, gt=0), db: Session = Depends(get_db)):
    total, latest_id = db.query(func.count(CameraTestPhoto.id), func.max(CameraTestPhoto.id)).one()
    query = db.query(CameraTestPhoto).options(joinedload(CameraTestPhoto.student))
    if before:
        query = query.filter(CameraTestPhoto.id < before)
    photos = query.order_by(CameraTestPhoto.id.desc()).limit(PAGE_SIZE + 1).all()
    return {
        **state(db.get(CameraTest, settings.CARD_READER_CODE)),
        "total": total,
        "latest_id": latest_id,
        "more": len(photos) > PAGE_SIZE,
        "photos": [{
            "id": p.id, "captured_at": p.captured_at, "sharpness": p.sharpness,
            "brightness": p.brightness, "mssv": p.student.mssv if p.student else None,
        } for p in photos[:PAGE_SIZE]],
    }


@router.post("/{test_id}/capture", dependencies=[Depends(require_reader)])
async def capture(test_id: str, request: Request, x_card_uid: str = Header(""),
                  db: Session = Depends(get_db)):
    data = bytearray()
    async for chunk in request.stream():
        if len(data) + len(chunk) > 1024 * 1024:
            raise HTTPException(413, "Ảnh test vượt quá 1 MB.")
        data.extend(chunk)
    test = db.get(CameraTest, settings.CARD_READER_CODE, with_for_update=True)
    now = local_now()
    if not test or test.test_id != test_id or test.expires_at <= now:
        raise HTTPException(409, "Đã dừng test ảnh.")
    try:
        uid = normalize_uid(x_card_uid)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if not uid or not data.startswith(b"\xff\xd8\xff"):
        raise HTTPException(400, "Cần UID thẻ và ảnh JPEG từ camera.")
    gray = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_GRAYSCALE)
    if gray is None:
        raise HTTPException(400, "Không đọc được ảnh JPEG.")
    student = db.query(Student).filter_by(card_uid=uid).first()
    # Giữ nguyên JPEG, kể cả khi không tìm thấy khuôn mặt hoặc ảnh bị mờ.
    photo = CameraTestPhoto(student=student, captured_at=now, photo=bytes(data),
                            sharpness=round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 1),
                            brightness=round(float(gray.mean()), 1))
    db.add(photo)
    db.commit()
    return {"saved": True}


@router.get("/photos/{photo_id}", dependencies=ADMIN)
def image(photo_id: int, db: Session = Depends(get_db)):
    photo = db.get(CameraTestPhoto, photo_id)
    if not photo:
        raise HTTPException(404, "Không tìm thấy ảnh test.")
    return Response(photo.photo, media_type="image/jpeg",
                    headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.delete("/photos", dependencies=ADMIN)
def clear_photos(through_id: int = Query(..., gt=0), db: Session = Depends(get_db)):
    # Giữ lại ảnh ESP32 gửi thêm trong lúc admin xác nhận xóa.
    deleted = db.query(CameraTestPhoto).filter(CameraTestPhoto.id <= through_id).delete()
    db.commit()
    return {"deleted": deleted}


@router.delete("/photos/{photo_id}", dependencies=ADMIN)
def remove(photo_id: int, db: Session = Depends(get_db)):
    deleted = db.query(CameraTestPhoto).filter_by(id=photo_id).delete()
    db.commit()
    return {"deleted": bool(deleted)}
