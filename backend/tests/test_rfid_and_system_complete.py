import io
from pathlib import Path
import json
from datetime import datetime, timedelta
from unittest.mock import patch

import numpy as np
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token, get_password_hash
from app.db.base import Base
from app.db.database import get_db
from app.main import app
from app.models.attendance import AttendanceRecord
from app.models.attendance_session import AttendanceSession
from app.models.class_model import ClassModel
from app.models.device import Device
from app.models.face_profile import FaceProfile
from app.models.rfid_card import RfidCard
from app.models.student import Student
from app.models.subject import Subject
from app.models.user import User


@pytest.fixture
def sys_env():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def _enable_fk(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()

    cls = ClassModel(class_code="CNTT01", class_name="Cong nghe thong tin 01", academic_year="2026")
    subj = Subject(subject_code="IOT101", subject_name="He thong IoT")
    db.add_all([cls, subj])
    db.commit()

    s1 = Student(mssv="SV001", full_name="Nguyen Van A", email="sv001@test.edu.vn", class_id=cls.id, status="active")
    s2 = Student(mssv="SV002", full_name="Tran Thi B", email="sv002@test.edu.vn", class_id=cls.id, status="active")
    db.add_all([s1, s2])
    db.commit()

    emb = json.dumps([1.0] + [0.0] * 127)
    db.add_all([
        FaceProfile(student_id=s1.id, image_reference="faces/sv001.jpg", embedding=emb, model_name="SFace", registration_status="active"),
        FaceProfile(student_id=s2.id, image_reference="faces/sv002.jpg", embedding=emb, model_name="SFace", registration_status="active"),
    ])
    db.commit()

    admin = User(username="admin_t", email="admin_t@test.edu.vn", password_hash=get_password_hash("secret"), full_name="Admin", role="admin", is_active=True)
    lec1 = User(username="lec1", email="lec1@test.edu.vn", password_hash=get_password_hash("secret"), full_name="Lec 1", role="lecturer", is_active=True)
    lec2 = User(username="lec2", email="lec2@test.edu.vn", password_hash=get_password_hash("secret"), full_name="Lec 2", role="lecturer", is_active=True)
    stu_user = User(username="sv001", email="sv001@test.edu.vn", password_hash=get_password_hash("secret"), full_name="Nguyen Van A", role="student", student_id=s1.id, is_active=True)
    db.add_all([admin, lec1, lec2, stu_user])
    db.commit()

    dev = Device(
        device_code="DEV_ESP32_S3",
        device_name="ESP32 Test Station",
        device_type="esp32_hardware",
        status="online",
        last_seen_at=datetime.now(),
    )
    db.add(dev)
    db.commit()

    now = datetime.now()
    ses = AttendanceSession(
        session_code="SES_IOT_01",
        class_id=cls.id,
        subject_id=subj.id,
        lecturer_id=lec1.id,
        device_id=dev.id,
        late_after_minutes=15,
        start_time=now - timedelta(minutes=2),
        end_time=now + timedelta(hours=2),
        status="active",
    )
    db.add(ses)
    db.commit()
    dev.current_session_id = ses.id
    db.commit()

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield {
            "client": client,
            "db": db,
            "admin_hdr": {"Authorization": f"Bearer {create_access_token(subject=admin.username, role='admin')}"},
            "lec1_hdr": {"Authorization": f"Bearer {create_access_token(subject=lec1.username, role='lecturer')}"},
            "lec2_hdr": {"Authorization": f"Bearer {create_access_token(subject=lec2.username, role='lecturer')}"},
            "stu_hdr": {"Authorization": f"Bearer {create_access_token(subject=stu_user.username, role='student')}"},
            "s1": s1,
            "s2": s2,
            "dev": dev,
            "ses": ses,
        }
    app.dependency_overrides.clear()
    db.close()


def _fake_jpeg():
    return io.BytesIO(b"\xff\xd8\xff\xe0" + b"\x00" * 128 + b"\xff\xd9")


def test_rbac_enforcement_and_student_login_removed(sys_env):
    c = sys_env["client"]
    active_url = "/api/v1/sessions?status=active"
    assert c.get(active_url).status_code == 401
    for role in ("admin_hdr", "lec1_hdr", "lec2_hdr"):
        response = c.get(active_url, headers=sys_env[role])
        assert response.status_code == 200
        expected_ids = [] if role == "lec2_hdr" else [sys_env["ses"].id]
        assert [session["id"] for session in response.json()] == expected_ids

    # Unauthenticated protected endpoint -> 401
    r_unauth = c.get("/api/v1/rfid/cards")
    assert r_unauth.status_code == 401
    assert r_unauth.json()["detail"]["error_code"] == "UNAUTHORIZED"

    # Student blocked from staff endpoints -> 403
    r_stu_block = c.get("/api/v1/rfid/cards", headers=sys_env["stu_hdr"])
    assert r_stu_block.status_code == 401
    assert r_stu_block.json()["detail"]["error_code"] == "ACCOUNT_INACTIVE"

    # Lecturer blocked from admin-only endpoints (create device, issue card) -> 403
    r_lec_block = c.post(
        "/api/v1/rfid/jobs",
        json={"student_id": sys_env["s1"].id, "device_id": sys_env["dev"].id, "action_type": "issue_new"},
        headers=sys_env["lec1_hdr"],
    )
    assert r_lec_block.status_code == 403

    # Lecturer 2 cannot close Lecturer 1's session -> 403
    r_other_lec = c.patch(
        f"/api/v1/sessions/{sys_env['ses'].id}/status",
        json={"status": "closed"},
        headers=sys_env["lec2_hdr"],
    )
    assert r_other_lec.status_code == 404

    # Student portal and simulator endpoints are no longer exposed.
    r_my = c.get("/api/v1/attendance/my", headers=sys_env["stu_hdr"])
    assert r_my.status_code == 404
    assert c.post("/api/v1/attendance/verify", json={}).status_code == 404
    assert c.post("/api/v1/auth/login", json={"username": "sv001", "password": "student123"}).status_code in (401, 403)
    assert c.get("/api/v1/reports/export").status_code == 401


def test_device_api_key_disabled_and_events(sys_env):
    c = sys_env["client"]
    dev = sys_env["dev"]

    # Admin rotates X-Device-Key
    r_key = c.post(f"/api/v1/devices/{dev.id}/api-key", headers=sys_env["admin_hdr"])
    assert r_key.status_code == 200
    api_key = r_key.json()["api_key"]
    assert api_key.startswith("iot_")

    # Missing or wrong key -> 401
    r_bad = c.get("/api/v1/rfid/esp32/pending-job", params={"device_code": dev.device_code})
    assert r_bad.status_code == 401
    r_wrong = c.get(
        "/api/v1/rfid/esp32/pending-job",
        params={"device_code": dev.device_code},
        headers={"X-Device-Key": "wrong_key"},
    )
    assert r_wrong.status_code == 401

    # Valid key -> 200
    r_ok = c.get(
        "/api/v1/rfid/esp32/pending-job",
        params={"device_code": dev.device_code},
        headers={"X-Device-Key": api_key},
    )
    assert r_ok.status_code == 200
    assert r_ok.json()["has_job"] is False

    # Device event reporting + logs query
    r_evt = c.post(
        "/api/v1/devices/events",
        json={"device_code": dev.device_code, "event_type": "RC522_UID_RETRY", "severity": "warning", "message": "Retry UID"},
        headers={"X-Device-Key": api_key},
    )
    assert r_evt.status_code == 200
    r_logs = c.get("/api/v1/devices/logs", params={"severity": "warning"}, headers=sys_env["admin_hdr"])
    assert r_logs.status_code == 200
    assert any(item["event_type"] == "RC522_UID_RETRY" for item in r_logs.json())

    # Disable device -> 403 on ESP32 calls
    r_dis = c.patch(f"/api/v1/devices/{dev.id}/status", json={"status": "disabled"}, headers=sys_env["admin_hdr"])
    assert r_dis.status_code == 200
    r_blocked = c.get(
        "/api/v1/rfid/esp32/pending-job",
        params={"device_code": dev.device_code},
        headers={"X-Device-Key": api_key},
    )
    assert r_blocked.status_code == 403
    assert r_blocked.json()["detail"]["error_code"] == "DEVICE_DISABLED"


def test_rfid_full_issuance_conflict_reissue_lock_revoke_and_attendance(sys_env):
    c = sys_env["client"]
    db = sys_env["db"]
    s1, s2, dev = sys_env["s1"], sys_env["s2"], sys_env["dev"]

    # 1. Create issue_new job for SV001
    r_job = c.post(
        "/api/v1/rfid/jobs",
        json={"student_id": s1.id, "device_id": dev.id, "action_type": "issue_new", "expires_in_seconds": 90},
        headers=sys_env["admin_hdr"],
    )
    assert r_job.status_code == 200
    job = r_job.json()
    job_code = job["job_code"]
    assert job["status"] == "pending"

    # 2. Concurrent job on same device rejected -> 409 ISSUANCE_IN_PROGRESS
    r_conflict = c.post(
        "/api/v1/rfid/jobs",
        json={"student_id": s2.id, "device_id": dev.id, "action_type": "issue_new"},
        headers=sys_env["admin_hdr"],
    )
    assert r_conflict.status_code == 409
    assert r_conflict.json()["detail"]["error_code"] == "ISSUANCE_IN_PROGRESS"

    # 3. esp32/status exposes pending_issuance_job
    r_status = c.get("/api/v1/attendance/esp32/status", params={"device_code": dev.device_code})
    assert r_status.status_code == 200
    assert r_status.json()["pending_issuance_job"]["job_code"] == job_code

    # 4. ESP32 claims job -> in_progress
    r_claim = c.post(f"/api/v1/rfid/esp32/jobs/{job_code}/claim", params={"device_code": dev.device_code})
    assert r_claim.status_code == 200
    assert r_claim.json()["status"] == "in_progress"

    # 5. Simulate an existing card belonging to s2 -> check-card MUST refuse overwrite
    db.add(RfidCard(card_uid="DEADBEEF", student_id=s2.id, status="active"))
    db.commit()
    r_chk_other = c.post(
        f"/api/v1/rfid/esp32/jobs/{job_code}/check-card",
        json={"device_code": dev.device_code, "card_uid": "DEADBEEF", "current_block_mssv": "SV002"},
    )
    assert r_chk_other.status_code == 200
    assert r_chk_other.json()["allowed"] is False
    assert r_chk_other.json()["error_code"] == "CARD_OWNED_BY_OTHER_STUDENT"

    # 6. Blank card UID 77951696 passes pre-write check
    r_chk_ok = c.post(
        f"/api/v1/rfid/esp32/jobs/{job_code}/check-card",
        json={"device_code": dev.device_code, "card_uid": "77951696", "current_block_mssv": ""},
    )
    assert r_chk_ok.status_code == 200
    assert r_chk_ok.json()["allowed"] is True

    # 7. ESP32 reports success + duplicate idempotent report replay
    report_payload = {
        "device_code": dev.device_code,
        "success": True,
        "card_uid": "77951696",
        "mssv_written": "SV001",
        "request_id": "REQ_WRITE_01",
    }
    r_rep1 = c.post(f"/api/v1/rfid/esp32/jobs/{job_code}/report", json=report_payload)
    assert r_rep1.status_code == 200
    assert r_rep1.json()["status"] == "completed"
    r_rep2 = c.post(f"/api/v1/rfid/esp32/jobs/{job_code}/report", json=report_payload)
    assert r_rep2.status_code == 200
    assert r_rep2.json()["status"] == "completed"

    # 8. Issue_new again for SV001 rejected because SV001 already has active card
    r_dup_card = c.post(
        "/api/v1/rfid/jobs",
        json={"student_id": s1.id, "device_id": dev.id, "action_type": "issue_new"},
        headers=sys_env["admin_hdr"],
    )
    assert r_dup_card.status_code == 409
    assert r_dup_card.json()["detail"]["error_code"] == "STUDENT_ALREADY_HAS_ACTIVE_CARD"

    # 9. Lock card -> precheck rejects with CARD_LOCKED; Unlock -> precheck passes
    cards_s1 = c.get(f"/api/v1/rfid/students/{s1.id}/cards", headers=sys_env["admin_hdr"]).json()
    card_id = cards_s1[0]["id"]
    c.post(f"/api/v1/rfid/cards/{card_id}/lock", json={"reason": "Lost check"}, headers=sys_env["admin_hdr"])
    r_pre_locked = c.post(
        "/api/v1/attendance/esp32/precheck",
        json={"mssv": "SV001", "card_uid": "77951696", "device_code": dev.device_code},
    )
    assert r_pre_locked.json()["valid"] is False
    assert r_pre_locked.json()["result_code"] == "CARD_LOCKED"

    c.post(f"/api/v1/rfid/cards/{card_id}/unlock", json={"reason": "Found"}, headers=sys_env["admin_hdr"])
    r_pre_ok = c.post(
        "/api/v1/attendance/esp32/precheck",
        json={"mssv": "SV001", "card_uid": "77951696", "device_code": dev.device_code},
    )
    assert r_pre_ok.json()["valid"] is True

    # 10. UID belongs to SV002 ("DEADBEEF") while MSSV is SV001 -> CARD_UID_MISMATCH
    r_mismatch_uid = c.post(
        "/api/v1/attendance/esp32/precheck",
        json={"mssv": "SV001", "card_uid": "DEADBEEF", "device_code": dev.device_code},
    )
    assert r_mismatch_uid.json()["valid"] is False
    assert r_mismatch_uid.json()["result_code"] == "CARD_UID_MISMATCH"

    # 11. Unregistered UID -> CARD_NOT_REGISTERED
    r_blank = c.post(
        "/api/v1/attendance/esp32/precheck",
        json={"mssv": "SV001", "card_uid": "99887766", "device_code": dev.device_code},
    )
    assert r_blank.json()["valid"] is False
    assert r_blank.json()["result_code"] == "CARD_NOT_REGISTERED"

    # 12. Reissue card -> old card becomes 'lost', new card becomes 'active'
    r_re = c.post(
        "/api/v1/rfid/jobs",
        json={"student_id": s1.id, "device_id": dev.id, "action_type": "reissue"},
        headers=sys_env["admin_hdr"],
    )
    re_code = r_re.json()["job_code"]
    c.post(f"/api/v1/rfid/esp32/jobs/{re_code}/claim", params={"device_code": dev.device_code})
    reserved = c.post(f"/api/v1/rfid/esp32/jobs/{re_code}/check-card",
                      json={"device_code": dev.device_code, "card_uid": "AABB1122"})
    assert reserved.json()["allowed"] is True
    completed = c.post(
        f"/api/v1/rfid/esp32/jobs/{re_code}/report",
        json={"device_code": dev.device_code, "success": True, "card_uid": "AABB1122", "mssv_written": "SV001", "request_id": "REQ_REISSUE_01"},
    )
    assert completed.status_code == 200
    all_s1_cards = c.get(f"/api/v1/rfid/students/{s1.id}/cards", headers=sys_env["admin_hdr"]).json()
    by_uid = {item["card_uid"]: item["status"] for item in all_s1_cards}
    assert by_uid["77951696"] == "lost"
    assert by_uid["AABB1122"] == "active"

    # 13. Revoke new card -> CARD_REVOKED
    new_card_id = next(item["id"] for item in all_s1_cards if item["card_uid"] == "AABB1122")
    c.post(f"/api/v1/rfid/cards/{new_card_id}/revoke", json={"reason": "Graduated", "mark_lost": False}, headers=sys_env["admin_hdr"])
    r_rev = c.post(
        "/api/v1/attendance/esp32/precheck",
        json={"mssv": "SV001", "card_uid": "AABB1122", "device_code": dev.device_code},
    )
    assert r_rev.json()["valid"] is False
    assert r_rev.json()["result_code"] == "CARD_REVOKED"


def test_esp32_attendance_idempotency_late_rate_limit_and_validation(sys_env):
    c = sys_env["client"]
    db = sys_env["db"]
    s1, s2, dev, ses = sys_env["s1"], sys_env["s2"], sys_env["dev"], sys_env["ses"]

    db.add_all([
        RfidCard(card_uid="CARD0001", student_id=s1.id, status="active"),
        RfidCard(card_uid="CARD0002", student_id=s2.id, status="active"),
    ])
    db.commit()

    # Global 422 validation envelope check
    r_422 = c.post("/api/v1/rfid/jobs", json={"student_id": "bad_int"}, headers=sys_env["admin_hdr"])
    assert r_422.status_code == 422
    assert r_422.json()["detail"]["error_code"] == "VALIDATION_ERROR"

    # Match SV001 with request_id -> idempotent replay after simulated ESP32 timeout
    with patch("app.services.attendance_service.cv2.imdecode", return_value=np.zeros((100, 100, 3), dtype=np.uint8)), \
         patch("app.ai.face_verifier.FaceVerifier.verify", return_value={"result_code": "MATCH", "is_match": True, "score": 0.91, "processing_time_ms": 12.0}):
        r_ok = c.post(
            "/api/v1/attendance/esp32/verify",
            data={"mssv": "SV001", "card_uid": "CARD0001", "device_code": dev.device_code, "request_id": "REQ_ATT_SV001"},
            files={"image": ("face.jpg", _fake_jpeg(), "image/jpeg")},
        )
        assert r_ok.status_code == 200
        assert r_ok.json()["success"] is True
        assert r_ok.json()["status"] == "success"

        # Retry with SAME request_id -> idempotent replay (NOT ALREADY_ATTENDED)
        r_replay = c.post(
            "/api/v1/attendance/esp32/verify",
            data={"mssv": "SV001", "card_uid": "CARD0001", "device_code": dev.device_code, "request_id": "REQ_ATT_SV001"},
            files={"image": ("face.jpg", _fake_jpeg(), "image/jpeg")},
        )
        assert r_replay.status_code == 200
        assert r_replay.json()["success"] is True

        # New scan with different request_id -> ALREADY_ATTENDED
        r_dup = c.post(
            "/api/v1/attendance/esp32/verify",
            data={"mssv": "SV001", "card_uid": "CARD0001", "device_code": dev.device_code, "request_id": "REQ_ATT_SV001_2"},
            files={"image": ("face.jpg", _fake_jpeg(), "image/jpeg")},
        )
        assert r_dup.json()["status"] == "already_attended"

        # Shift start_time backward by 30m so SV002 is 'late'
        ses.start_time = datetime.now() - timedelta(minutes=30)
        db.commit()
        r_late = c.post(
            "/api/v1/attendance/esp32/verify",
            data={"mssv": "SV002", "card_uid": "CARD0002", "device_code": dev.device_code, "request_id": "REQ_ATT_SV002"},
            files={"image": ("face.jpg", _fake_jpeg(), "image/jpeg")},
        )
        assert r_late.status_code == 200
        assert r_late.json()["success"] is True
        assert r_late.json()["status"] == "late"
        rec2 = db.query(AttendanceRecord).filter(AttendanceRecord.student_id == s2.id, AttendanceRecord.session_id == ses.id).first()
        assert rec2.status == "late"

    # Simulate SV003 failing 3 times -> RATE_LIMITED on 4th
    s3 = Student(mssv="SV003", full_name="Le Van C", email="sv003@test.edu.vn", class_id=s1.class_id, status="active")
    db.add(s3)
    db.commit()
    db.add(FaceProfile(student_id=s3.id, image_reference="faces/sv003.jpg", embedding=json.dumps([1.0] + [0.0] * 127), model_name="SFace", registration_status="active"))
    db.add(RfidCard(card_uid="CARD0003", student_id=s3.id, status="active"))
    db.commit()

    with patch("app.services.attendance_service.cv2.imdecode", return_value=np.zeros((100, 100, 3), dtype=np.uint8)), \
         patch("app.ai.face_verifier.FaceVerifier.verify", return_value={"result_code": "NO_MATCH", "is_match": False, "score": 0.25, "processing_time_ms": 11.0, "failure_reason": "Mismatch"}):
        for i in range(3):
            rf = c.post(
                "/api/v1/attendance/esp32/verify",
                data={"mssv": "SV003", "card_uid": "CARD0003", "device_code": dev.device_code, "request_id": f"FAIL_{i}"},
                files={"image": ("face.jpg", _fake_jpeg(), "image/jpeg")},
            )
            assert rf.json()["result_code"] == "NO_MATCH"
        rf_locked = c.post(
            "/api/v1/attendance/esp32/verify",
            data={"mssv": "SV003", "card_uid": "CARD0003", "device_code": dev.device_code, "request_id": "FAIL_3"},
            files={"image": ("face.jpg", _fake_jpeg(), "image/jpeg")},
        )
        assert rf_locked.json()["result_code"] == "RATE_LIMITED"

    # Expired end_time -> SESSION_CLOSED
    ses.end_time = datetime.now() - timedelta(minutes=1)
    db.commit()
    r_exp = c.post(
        "/api/v1/attendance/esp32/precheck",
        json={"mssv": "SV001", "card_uid": "CARD0001", "device_code": dev.device_code},
    )
    assert r_exp.json()["valid"] is False
    assert r_exp.json()["result_code"] == "SESSION_CLOSED"


def test_camera_quality_retryable_and_debug_image_security(sys_env, tmp_path):
    from app.ai.image_quality import analyze_image_quality
    from app.core.config import settings

    # 1. Verify blur threshold stays 40.0 and classifies BLUR / TOO_DARK / TOO_BRIGHT
    flat_img = np.full((480, 640, 3), 120, dtype=np.uint8)
    q_blur = analyze_image_quality(flat_img)
    assert q_blur["is_valid"] is False
    assert q_blur["quality_issue"] == "BLUR"
    assert q_blur["blur_score"] < 40.0

    # Sharp checkerboard-like high-frequency noise for >40 Laplacian, but too dark (<35)
    rng = np.random.default_rng(42)
    dark_sharp = rng.integers(0, 30, size=(480, 640, 3), dtype=np.uint8)
    q_dark = analyze_image_quality(dark_sharp)
    assert q_dark["is_valid"] is False
    assert q_dark["quality_issue"] == "TOO_DARK"

    bright_sharp = rng.integers(240, 256, size=(480, 640, 3), dtype=np.uint8)
    q_bright = analyze_image_quality(bright_sharp)
    assert q_bright["is_valid"] is False
    assert q_bright["quality_issue"] == "TOO_BRIGHT"

    # 2. Verify LOW_QUALITY / NO_FACE returns retryable=True without triggering lockout + saves debug image securely
    c = sys_env["client"]
    db = sys_env["db"]
    s1, dev = sys_env["s1"], sys_env["dev"]
    db.add(RfidCard(card_uid="CAFE0001", student_id=s1.id, status="active"))
    db.commit()

    orig_dir = settings.DEBUG_CAPTURE_DIR
    settings.DEBUG_CAPTURE_DIR = str(tmp_path)
    try:
        with patch("app.services.attendance_service.cv2.imdecode", return_value=flat_img):
            for i in range(4):
                r_low = c.post(
                    "/api/v1/attendance/esp32/verify",
                    data={"mssv": "SV001", "card_uid": "CAFE0001", "device_code": dev.device_code, "request_id": f"RETRY_LOW_{i}"},
                    files={"image": ("face.jpg", _fake_jpeg(), "image/jpeg")},
                )
                assert r_low.status_code == 200
                body = r_low.json()
                assert body["result_code"] == "LOW_QUALITY"
                assert body["retryable"] is True
                assert body["quality_issue"] == "BLUR"
                assert body["remaining_attempts"] == 3  # Does NOT count toward wrong-face lockout

        # Student or unauthenticated user blocked from debug-image
        assert c.get(f"/api/v1/devices/{dev.device_code}/debug-image").status_code == 401
        assert c.get(f"/api/v1/devices/{dev.device_code}/debug-image", headers=sys_env["stu_hdr"]).status_code == 401

        # Staff can inspect debug meta, fetch JPEG, and delete it
        r_meta = c.get(f"/api/v1/devices/{dev.device_code}/debug-image/meta", headers=sys_env["admin_hdr"])
        assert r_meta.status_code == 200
        assert r_meta.json()["exists"] is True
        assert r_meta.json()["quality_issue"] == "BLUR"

        r_img = c.get(f"/api/v1/devices/{dev.device_code}/debug-image", headers=sys_env["admin_hdr"])
        assert r_img.status_code == 200
        assert r_img.headers["content-type"] == "image/jpeg"

        r_del = c.delete(f"/api/v1/devices/{dev.device_code}/debug-image", headers=sys_env["admin_hdr"])
        assert r_del.status_code == 200
        assert c.get(f"/api/v1/devices/{dev.device_code}/debug-image/meta", headers=sys_env["admin_hdr"]).json()["exists"] is False
    finally:
        settings.DEBUG_CAPTURE_DIR = orig_dir


def test_dashboard_summary_system_config_and_multi_face_management(sys_env, tmp_path):
    from app.core.config import settings
    from app.models.face_reference_image import FaceReferenceImage

    c = sys_env["client"]
    db = sys_env["db"]
    s1 = sys_env["s1"]

    # 1. Dashboard summary (regression test for ReportService 500 error) & system config
    r_sum = c.get("/api/v1/reports/attendance-summary", headers=sys_env["admin_hdr"])
    assert r_sum.status_code == 200
    sum_body = r_sum.json()
    assert sum_body["total_students"] >= 2
    assert sum_body["total_classes"] >= 1
    assert "total_courses" in sum_body

    assert c.get("/api/v1/reports/system-config").status_code == 401
    assert c.get("/api/v1/reports/system-config", headers=sys_env["stu_hdr"]).status_code == 401
    r_cfg = c.get("/api/v1/reports/system-config", headers=sys_env["admin_hdr"])
    assert r_cfg.status_code == 200
    assert r_cfg.json()["ai"]["face_match_threshold"] == settings.FACE_MATCH_THRESHOLD
    assert r_cfg.json()["ai"]["blur_threshold"] == 40.0

    # 2. Student management + enrolled courses + biometric auth protection
    assert c.get("/api/v1/students").status_code == 401
    assert c.get(f"/api/v1/students/{s1.id}", headers=sys_env["stu_hdr"]).status_code == 401
    assert c.get(f"/api/v1/students/{s1.id}/face-profile/status", headers=sys_env["stu_hdr"]).status_code == 401

    # Create a Course & enroll s1 via DB so enrolled_courses is non-empty
    from app.models.course import Course
    from app.models.enrollment import Enrollment
    lec1_user = db.query(User).filter(User.username == "lec1").first()
    course = Course(
        course_code="CS_IOT_01",
        course_name="IoT Architecture",
        subject_id=sys_env["ses"].subject_id,
        class_id=s1.class_id,
        lecturer_id=lec1_user.id,
        semester="HK1 2026-2027",
    )
    db.add(course)
    db.commit()
    db.add(Enrollment(student_id=s1.id, course_id=course.id, class_id=s1.class_id, subject_id=sys_env["ses"].subject_id))
    db.commit()

    r_det = c.get(f"/api/v1/students/{s1.id}", headers=sys_env["admin_hdr"])
    assert r_det.status_code == 200
    assert len(r_det.json()["enrolled_courses"]) >= 1

    r_upd = c.put(
        f"/api/v1/students/{s1.id}",
        headers=sys_env["admin_hdr"],
        json={"full_name": "Nguyen Van A Updated"},
    )
    assert r_upd.status_code == 200
    assert r_upd.json()["full_name"] == "Nguyen Van A Updated"

    # 3. Face preview quality + multi-reference centroid registration + deletion
    import cv2
    rng = np.random.default_rng(7)
    sharp_img = rng.integers(60, 200, size=(240, 240, 3), dtype=np.uint8)
    ok_jpg, enc = cv2.imencode(".jpg", sharp_img)
    assert ok_jpg
    jpg_bytes = enc.tobytes()

    flat_img = np.full((240, 240, 3), 120, dtype=np.uint8)
    _, flat_enc = cv2.imencode(".jpg", flat_img)

    # Preview blurry -> quality_ok=False
    r_prev_bad = c.post(
        f"/api/v1/students/{s1.id}/face-profile/preview",
        headers=sys_env["admin_hdr"],
        files={"file": ("blur.jpg", flat_enc.tobytes(), "image/jpeg")},
    )
    assert r_prev_bad.status_code == 200
    assert r_prev_bad.json()["quality_ok"] is False
    assert r_prev_bad.json()["issue_code"] == "BLUR"

    orig_upload = settings.UPLOAD_DIR
    settings.UPLOAD_DIR = str(tmp_path)
    try:
        emb1 = np.array([1.0, 0.0] + [0.0] * 126, dtype=np.float32)
        emb2 = np.array([0.0, 1.0] + [0.0] * 126, dtype=np.float32)
        fake_face = np.array([10, 10, 80, 80] + [0.0] * 10 + [0.95], dtype=np.float32)

        with patch("app.ai.face_detector.FaceDetector.detect_faces", return_value=("SUCCESS", fake_face, None)), \
             patch("app.ai.face_embedder.FaceEmbedder.extract_embedding", side_effect=[emb1, emb2]):
            r_prev_ok = c.post(
                f"/api/v1/students/{s1.id}/face-profile/preview",
                headers=sys_env["admin_hdr"],
                files={"file": ("ok.jpg", jpg_bytes, "image/jpeg")},
            )
            assert r_prev_ok.status_code == 200
            assert r_prev_ok.json()["quality_ok"] is True
            assert r_prev_ok.json()["face_ok"] is True

            # Save 1st photo (replace mode)
            r_reg1 = c.post(
                f"/api/v1/students/{s1.id}/face-profile",
                headers=sys_env["admin_hdr"],
                files={"file": ("p1.jpg", jpg_bytes, "image/jpeg")},
            )
            assert r_reg1.status_code == 200
            assert r_reg1.json()["reference_count"] == 1

            # Append 2nd angle photo -> centroid embedding updated
            r_reg2 = c.post(
                f"/api/v1/students/{s1.id}/face-profile?append=true",
                headers=sys_env["admin_hdr"],
                files={"file": ("p2.jpg", jpg_bytes, "image/jpeg")},
            )
            assert r_reg2.status_code == 200
            assert r_reg2.json()["reference_count"] == 2

        db.expire_all()
        fp = db.query(FaceProfile).filter(FaceProfile.student_id == s1.id).first()
        centroid = json.loads(fp.embedding)
        assert abs(centroid[0] - centroid[1]) < 1e-4  # Normalized mean of emb1 & emb2

        refs = db.query(FaceReferenceImage).filter(FaceReferenceImage.student_id == s1.id).all()
        assert len(refs) == 2

        # Staff can fetch protected reference image, student blocked
        assert c.get(f"/api/v1/students/{s1.id}/face-profile/references/{refs[0].id}/image").status_code == 401
        assert c.get(
            f"/api/v1/students/{s1.id}/face-profile/references/{refs[0].id}/image",
            headers=sys_env["stu_hdr"],
        ).status_code == 401
        r_ref_img = c.get(
            f"/api/v1/students/{s1.id}/face-profile/references/{refs[0].id}/image",
            headers=sys_env["admin_hdr"],
        )
        assert r_ref_img.status_code == 200
        assert c.get(f"/data/faces/{Path(refs[0].image_reference).name}").status_code == 404

        # Delete 1 reference -> reference_count drops to 1
        r_del_one = c.delete(
            f"/api/v1/students/{s1.id}/face-profile/references/{refs[0].id}",
            headers=sys_env["admin_hdr"],
        )
        assert r_del_one.status_code == 200
        assert r_del_one.json()["reference_count"] == 1

        # Delete entire face profile -> has_profile False
        r_del_all = c.delete(
            f"/api/v1/students/{s1.id}/face-profile",
            headers=sys_env["admin_hdr"],
        )
        assert r_del_all.status_code == 200
        assert r_del_all.json()["has_profile"] is False
    finally:
        settings.UPLOAD_DIR = orig_upload


def test_ai_pipeline_inspector_multi_attempt_and_retention(sys_env, tmp_path):
    import cv2
    import os
    import time
    from app.core.config import settings
    from app.services.debug_capture_service import DebugCaptureService

    c = sys_env["client"]
    db = sys_env["db"]
    s1, dev = sys_env["s1"], sys_env["dev"]
    db.add(RfidCard(card_uid="CAFE9999", student_id=s1.id, status="active"))
    db.commit()

    flat_img = np.full((240, 240, 3), 120, dtype=np.uint8)
    _, flat_enc = cv2.imencode(".jpg", flat_img)
    rng = np.random.default_rng(11)
    sharp_img = rng.integers(70, 190, size=(240, 240, 3), dtype=np.uint8)
    _, sharp_enc = cv2.imencode(".jpg", sharp_img)

    # 15-element YuNet row [x,y,w,h, 5 landmarks..., conf]
    fake_face = np.array([20, 20, 100, 100, 50, 55, 90, 55, 70, 75, 55, 95, 85, 95, 0.94], dtype=np.float32)

    orig_dir = settings.DEBUG_CAPTURE_DIR
    settings.DEBUG_CAPTURE_DIR = str(tmp_path)
    try:
        tx_id = "DEV_ESP32_S3_TX_1001"
        # Attempt 1/3: Blurry image -> stopped at quality_check, pending steps have null timings/score
        r1 = c.post(
            "/api/v1/attendance/esp32/verify",
            data={
                "mssv": "SV001",
                "card_uid": "CAFE9999",
                "device_code": dev.device_code,
                "request_id": "TX_ATT_1",
                "transaction_id": tx_id,
                "attempt": "1",
            },
            files={"image": ("a1.jpg", flat_enc.tobytes(), "image/jpeg")},
        )
        assert r1.status_code == 200
        assert r1.json()["result_code"] == "LOW_QUALITY"

        # Attempt 2/3: Sharp image with detected YuNet face + landmarks -> NO_MATCH, annotated JPEG created
        with patch("app.ai.face_detector.FaceDetector.detect_faces", return_value=("SUCCESS", fake_face, None)), \
             patch("app.ai.face_embedder.FaceEmbedder.extract_embedding", return_value=np.array([0.0, 1.0] + [0.0] * 126, dtype=np.float32)):
            r2 = c.post(
                "/api/v1/attendance/esp32/verify",
                data={
                    "mssv": "SV001",
                    "card_uid": "CAFE9999",
                    "device_code": dev.device_code,
                    "request_id": "TX_ATT_2",
                    "transaction_id": tx_id,
                    "attempt": "2",
                },
                files={"image": ("a2.jpg", sharp_enc.tobytes(), "image/jpeg")},
            )
        assert r2.status_code == 200
        assert r2.json()["result_code"] == "NO_MATCH"

        # Inspect latest summary -> holds BOTH 1/3 and 2/3 under same transaction_id
        r_meta = c.get(f"/api/v1/devices/{dev.device_code}/debug-image/meta", headers=sys_env["admin_hdr"])
        assert r_meta.status_code == 200
        meta = r_meta.json()
        assert meta["exists"] is True
        assert meta["transaction_id"] == tx_id
        assert len(meta["latest_transaction_captures"]) == 2
        c1, c2 = meta["latest_transaction_captures"]
        assert c1["attempt"] == 1
        assert c1["stopped_stage"] == "quality_check"
        assert c1["score"] is None
        assert c1["annotated_image_url"] is None
        assert any(s["status"] == "pending" and s["detail"].startswith("Chưa thực hiện") for s in c1["pipeline_steps"])

        assert c2["attempt"] == 2
        assert c2["stopped_stage"] == "face_matching"
        assert c2["det_confidence"] == pytest.approx(0.94, abs=1e-3)
        assert c2["bbox"]["width"] == 100.0
        assert len(c2["landmarks"]) == 5
        assert c2["annotated_image_url"] is not None

        # Fetch annotated JPEG with staff token, blocked for student
        assert c.get(c2["annotated_image_url"]).status_code == 401
        assert c.get(c2["annotated_image_url"], headers=sys_env["stu_hdr"]).status_code == 401
        r_ann = c.get(c2["annotated_image_url"], headers=sys_env["lec1_hdr"])
        assert r_ann.status_code == 200
        assert r_ann.headers["content-type"] == "image/jpeg"

        # Verification logs endpoint links both attempts by transaction_id with full analysis snapshot
        r_logs = c.get(f"/api/v1/attendance/logs?transaction_id={tx_id}", headers=sys_env["lec1_hdr"])
        assert r_logs.status_code == 200
        tx_logs = r_logs.json()
        assert len(tx_logs) == 2
        assert tx_logs[0]["analysis"] is not None

        # Turn OFF debug saving -> 3rd attempt creates log but saves NO new JPEG file
        r_cfg_off = c.patch("/api/v1/devices/debug-config", headers=sys_env["admin_hdr"], json={"enabled": False})
        assert r_cfg_off.status_code == 200
        assert r_cfg_off.json()["enabled"] is False
        c.post(
            "/api/v1/attendance/esp32/verify",
            data={
                "mssv": "SV001",
                "card_uid": "CAFE9999",
                "device_code": dev.device_code,
                "request_id": "TX_ATT_3",
                "transaction_id": tx_id,
                "attempt": "3",
            },
            files={"image": ("a3.jpg", flat_enc.tobytes(), "image/jpeg")},
        )
        assert len(c.get(f"/api/v1/devices/{dev.device_code}/debug-captures", headers=sys_env["admin_hdr"]).json()["captures"]) == 2
        assert len(c.get(f"/api/v1/attendance/logs?transaction_id={tx_id}", headers=sys_env["lec1_hdr"]).json()) == 3

        # Turn back ON and verify old (>24h) auto-pruning removes expired capture files
        c.patch("/api/v1/devices/debug-config", headers=sys_env["admin_hdr"], json={"enabled": True})
        old_meta = os.path.join(str(tmp_path), f"{dev.device_code}__{c1['capture_id']}__meta.json")
        old_ts = time.time() - 25 * 3600
        os.utime(old_meta, (old_ts, old_ts))
        remaining_caps = DebugCaptureService(str(tmp_path)).list_captures(dev.device_code)
        assert len(remaining_caps) == 1
        assert remaining_caps[0]["capture_id"] == c2["capture_id"]
    finally:
        settings.DEBUG_CAPTURE_DIR = orig_dir


def test_ai_diagnostic_mode_and_esp32_blur_threshold(sys_env):
    import cv2
    from app.core.config import settings
    from app.models.attendance import AttendanceRecord

    c = sys_env["client"]
    db = sys_env["db"]
    s1, dev, ses = sys_env["s1"], sys_env["dev"], sys_env["ses"]
    db.add(RfidCard(card_uid="DIAG0001", student_id=s1.id, status="active"))
    db.commit()

    # 1. Admin configures ESP32_BLUR_THRESHOLD=15.0 and AI_DIAGNOSTIC_MODE=True; webcam=40.0 & SFace=0.48 unchanged
    r_upd = c.patch(
        "/api/v1/reports/system-config",
        headers=sys_env["admin_hdr"],
        json={"esp32_blur_threshold": 15.0, "ai_diagnostic_mode": True, "debug_esp32_capture": True},
    )
    assert r_upd.status_code == 200
    ai_cfg = r_upd.json()["ai"]
    assert ai_cfg["esp32_blur_threshold"] == 15.0
    assert ai_cfg["blur_threshold"] == 40.0
    assert ai_cfg["face_match_threshold"] == settings.FACE_MATCH_THRESHOLD
    assert ai_cfg["ai_diagnostic_mode"] is True

    # Student/Lecturer cannot patch system-config (admin only)
    assert c.patch("/api/v1/reports/system-config", headers=sys_env["lec1_hdr"], json={"esp32_blur_threshold": 12.0}).status_code == 403

    # 2. Flat image fails quality (<15.0), yet AI Diagnostic runs YuNet + SFace without recording attendance
    flat_img = np.full((240, 240, 3), 120, dtype=np.uint8)
    _, flat_enc = cv2.imencode(".jpg", flat_img)
    fake_face = np.array([20, 20, 100, 100, 50, 55, 90, 55, 70, 75, 55, 95, 85, 95, 0.92], dtype=np.float32)
    aligned_crop = np.full((112, 112, 3), 128, dtype=np.uint8)
    match_emb = np.array([1.0] + [0.0] * 127, dtype=np.float32)

    with patch("app.ai.face_detector.FaceDetector.detect_faces", return_value=("SUCCESS", fake_face, None)), \
         patch("app.ai.face_embedder.FaceEmbedder.align_and_crop", return_value=aligned_crop), \
         patch("app.ai.face_embedder.FaceEmbedder.extract_embedding", return_value=match_emb):
        r_diag = c.post(
            "/api/v1/attendance/esp32/verify",
            data={
                "mssv": "SV001",
                "card_uid": "DIAG0001",
                "device_code": dev.device_code,
                "request_id": "DIAG_REQ_1",
                "transaction_id": "TX_DIAG_1",
                "attempt": "1",
            },
            files={"image": ("diag.jpg", flat_enc.tobytes(), "image/jpeg")},
        )

    assert r_diag.status_code == 200
    body = r_diag.json()
    # CRITICAL: Diagnostic MUST NOT mark attendance as success when quality fails
    assert body["success"] is False
    assert body["result_code"] == "LOW_QUALITY"
    assert db.query(AttendanceRecord).filter(AttendanceRecord.student_id == s1.id, AttendanceRecord.session_id == ses.id).count() == 0

    meta = c.get(f"/api/v1/devices/{dev.device_code}/debug-image/meta", headers=sys_env["admin_hdr"]).json()
    assert meta["exists"] is True
    assert meta["blur_threshold"] == 15.0
    assert meta["face_blur_score"] is not None
    assert meta["threshold_eval"]["15"]["full_pass"] is False
    assert meta["diagnostic"]["ran"] is True
    assert meta["diagnostic"]["cosine_score"] == pytest.approx(1.0, abs=1e-3)
    assert meta["diagnostic"]["would_match_at_048"] is True
    assert meta["aligned_image_url"] is not None

    r_al = c.get(meta["aligned_image_url"], headers=sys_env["lec1_hdr"])
    assert r_al.status_code == 200
    assert r_al.headers["content-type"] == "image/jpeg"


def test_closed_session_adjustment_preserves_audit_and_roster(sys_env):
    from app.models.operations import SystemAuditLog

    c, db, ses, student = (sys_env[key] for key in ("client", "db", "ses", "s1"))
    owner = sys_env["lec1_hdr"]
    url = f"/api/v1/sessions/{ses.id}/roster/{student.id}"
    assert c.patch(url, json={"status": "excused", "reason": "Có giấy xác nhận"}, headers=owner).status_code == 409
    assert c.patch(f"/api/v1/sessions/{ses.id}/status", json={"status": "closed"}, headers=owner).status_code == 200
    assert c.patch(url, json={"status": "excused", "reason": "   "}, headers=owner).status_code == 422
    assert c.patch(url, json={"status": "excused", "reason": "Có giấy xác nhận"}, headers=sys_env["lec2_hdr"]).status_code == 404
    response = c.patch(url, json={"status": "excused", "reason": "Có giấy xác nhận"}, headers=owner)
    assert response.status_code == 200
    assert response.json()["summary"]["manual_count"] == 1
    assert response.json()["summary"]["on_time_count"] == 0
    entry = db.query(SystemAuditLog).filter_by(action="attendance_adjusted", target_id=ses.id).one()
    assert json.loads(entry.details) == {
        "student_id": student.id, "before": "absent", "after": "excused", "reason": "Có giấy xác nhận",
    }
    assert c.patch(f"/api/v1/sessions/{ses.id}/status", json={"status": "active"}, headers=owner).status_code == 409


def test_session_device_exclusivity_and_frozen_course_membership(sys_env):
    from app.models.course import Course
    from app.models.enrollment import Enrollment

    c, db, legacy, student, device = (sys_env[key] for key in ("client", "db", "ses", "s1", "dev"))
    owner = sys_env["lec1_hdr"]
    course = Course(course_name="Lớp kiểm thử", course_code="C-SNAPSHOT", subject_id=legacy.subject_id,
                    class_id=legacy.class_id, lecturer_id=legacy.lecturer_id, semester="HK1")
    db.add(course)
    db.flush()
    member = Enrollment(course_id=course.id, student_id=student.id, class_id=student.class_id, subject_id=legacy.subject_id)
    db.add(member)
    db.commit()
    payload = {"course_id": course.id, "device_id": device.id,
               "start_time": legacy.start_time.isoformat(), "end_time": legacy.end_time.isoformat()}
    first = c.post("/api/v1/sessions", json=payload, headers=owner)
    assert first.status_code == 200
    current = first.json()["id"]
    assert c.patch(f"/api/v1/sessions/{current}/status", json={"status": "active"}, headers=owner).status_code == 409
    db.rollback()
    assert c.patch(f"/api/v1/sessions/{legacy.id}/status", json={"status": "closed"}, headers=owner).status_code == 200
    assert c.patch(f"/api/v1/sessions/{current}/status", json={"status": "active"}, headers=owner).status_code == 200
    db.delete(member)
    db.commit()
    roster = c.get(f"/api/v1/sessions/{current}/roster", headers=owner)
    assert [row["student_id"] for row in roster.json()["students"]] == [student.id]


def test_device_recovers_saved_attendance_without_resending_image(sys_env):
    c, db, ses, student, dev = (sys_env[key] for key in ("client", "db", "ses", "s1", "dev"))
    db.add(RfidCard(card_uid="AABBEE99", student_id=student.id, status="active"))
    db.commit()
    payload = {"device_code": dev.device_code, "session_id": str(ses.id), "mssv": student.mssv,
               "card_uid": "AABBEE99", "request_id": "recover-test"}
    status_url = "/api/v1/attendance/esp32/verify-result/recover-test"
    assert c.get(status_url, params={"device_code": dev.device_code}).status_code == 404
    with patch("app.services.attendance_service.AttendanceService._decode_image_bytes", return_value=np.zeros((16, 16, 3))), \
         patch("app.ai.face_verifier.FaceVerifier.verify", return_value={"result_code": "MATCH", "is_match": True, "score": 0.8}):
        response = c.post("/api/v1/attendance/esp32/verify", data=payload,
                          files={"image": ("camera.jpg", b"test jpeg", "image/jpeg")})
    assert response.json()["success"]
    replay = c.get(status_url, params={"device_code": dev.device_code}).json()
    assert replay["replayed"] and replay["attendance_status"] == response.json()["attendance_status"]
    assert db.query(AttendanceRecord).filter_by(session_id=ses.id, student_id=student.id).count() == 1
    wrong = c.post("/api/v1/attendance/esp32/verify", data=payload,
                   files={"image": ("camera.jpg", b"different body", "image/jpeg")})
    assert wrong.status_code == 409
