from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.config import settings
from app.core.security import create_access_token
from app.db.database import get_db
from app.db.init_db import upgrade_schema
from app.main import app
from app.models import (Base, AttendanceRecord, AttendanceSession, CameraTestPhoto, CardIssue, ClassModel, Enrollment,
                        FaceProfile, Student, Subject, User)
from app.services import attendance_service, course_service, session_service, student_service
from app.api.v1 import attendance, schedules, card_issues, camera_tests


READER = {"X-Reader-Code": "TEST_RC522", "X-Reader-Key": "test-reader-key"}
STATUS = "attendance/esp32/status"
ISSUE = "card-issues/students/1"
START = datetime(2026, 12, 14, 9, 15)
COURSE = dict(semester="2026-1", subject_code="CS101", subject_name="Tin học",
              lecturer_id=2, class_id=1, first_week="2026-12-14", last_week="2026-12-28",
              weekday=0, start_at="09:15", end_at="11:00")


def headers(name):
    return {"Authorization": "Bearer " + create_access_token(name)}


@pytest.fixture
def dashboard(monkeypatch):
    engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, autoflush=False)
    with factory() as db:
        for name in ("admin", "gv1", "gv2"):
            db.add(User(username=name, password_hash="test", full_name=name, email=name + "@test.com",
                        role="admin" if name == "admin" else "lecturer"))
        for i in (1, 2):
            db.add(ClassModel(class_code=f"C{i}", class_name=f"Lớp {i}", academic_year="2026"))
            db.add(Student(mssv=f"SV00{i}", full_name=f"Sinh viên {i}", email=f"{i}@test.com",
                           class_id=i, card_uid=f"1122330{i}"))
        db.add(Enrollment(student_id=2, class_id=2, subject_id=1))
        db.commit()

    def override():
        with factory() as db:
            yield db

    clock = [START - timedelta(minutes=1)]
    for module in (session_service, attendance_service, student_service, course_service,
                   attendance, schedules, card_issues, camera_tests):
        monkeypatch.setattr(module, "local_now", lambda: clock[0])
    monkeypatch.setattr(settings, "CARD_READER_KEY", "test-reader-key")
    monkeypatch.setattr(settings, "CARD_READER_CODE", "TEST_RC522")
    app.dependency_overrides[get_db] = override
    client = TestClient(app, base_url="http://testserver/api/v1/", headers=headers("admin"))
    try:
        yield client, clock, factory
    finally:
        client.close()
        app.dependency_overrides.pop(get_db)
        engine.dispose()


def test_only_admin_can_schedule_courses_and_individual_sessions(dashboard):
    client, _, _ = dashboard
    lecturer = headers("gv1")
    assert client.post("schedules", json=COURSE, headers=lecturer).status_code == 403
    schedule = client.post("schedules", json=COURSE).json()
    assert client.get("schedules", headers=lecturer).json()["schedules"] == [schedule]
    assert client.get("schedules", headers=headers("gv2")).json()["schedules"] == []
    change = dict(COURSE, weekday=1)
    assert client.put("schedules/1", json=change, headers=lecturer).status_code == 403
    assert client.get("schedules").json()["schedules"] == [schedule]
    assert client.put("schedules/1", json=change).status_code == 200

    session = dict(session_code="EXTRA", subject_id=1, class_id=1, lecturer_id=2,
                   start_time=START.isoformat(), end_time=(START + timedelta(hours=1)).isoformat())
    assert client.post("sessions", json=session, headers=lecturer).status_code == 403
    assert client.post("sessions", json=session).status_code == 200


def test_timetable_window_and_early_close(dashboard):
    client, clock, factory = dashboard
    result = client.post("schedules", json=COURSE)
    assert result.status_code == 200, result.text
    rows = client.get("sessions").json()
    assert len(rows) == 3
    assert rows[0]["status"] == "pending"
    assert rows[0]["total_students"] == 1
    assert client.get("sessions?status=active").json() == []
    assert len(client.get("sessions?week=2026-12-18").json()) == 1
    for delta, expected in [(0, True), (1799, True), (1800, False)]:
        clock[0] = START + timedelta(seconds=delta)
        assert bool(client.get("sessions?status=active").json()) == expected
        assert bool(client.get(STATUS, headers=READER).json()["active_session_id"]) == expected
        qr = client.post("attendance/qr/validate", json={"session_id": 1, "mssv": "SV001"})
        assert qr.json()["is_valid"] == expected
    clock[0] = START + timedelta(weeks=1)
    assert client.get("sessions/2/roster").json()[0]["attendance_time"] is None
    path = "sessions/2/status"
    close = {"status": "closed"}
    assert client.patch(path, json=close, headers=headers("gv2")).status_code == 403
    response = client.patch(path, json=close, headers=headers("gv1"))
    assert response.status_code == 409 and response.json()["detail"]["error_code"] == "INCOMPLETE"
    close["confirm_incomplete"] = True
    assert client.patch(path, json=close, headers=headers("gv1")).json()["status"] == "closed"
    assert client.patch(path, json={"status": "active"}).status_code == 422
    assert not client.get("sessions?status=active").json()
    edited = dict(COURSE, start_at="10:00", lecturer_id=3, subject_code="CS102", subject_name="Máy tính")
    assert client.put("schedules/1", json=edited).status_code == 200
    rows = client.get("sessions").json()
    assert len(rows) == 3 and rows[1]["status"] == "closed" and rows[1]["lecturer_id"] == 2
    assert rows[2]["start_time"] == "2026-12-28T10:00:00" and rows[2]["subject_code"] == "CS102"


@pytest.mark.parametrize("actor", ["admin", "gv1"])
def test_open_early_for_web_and_esp32(dashboard, actor):
    client, clock, _ = dashboard
    clock[0] = START - timedelta(hours=2)
    assert client.post("schedules", json=COURSE).status_code == 200
    path = "sessions/1/open-early"
    assert client.post(path, headers=headers("gv2")).status_code == 403
    assert not client.get("sessions?status=active").json()
    response = client.post(path, headers=headers(actor))
    assert response.status_code == 200, response.text
    row = response.json()
    assert row["status"] == "active"
    assert row["start_time"] == START.isoformat()
    assert row["closes_at"] == (START + timedelta(minutes=30)).isoformat()
    assert [r["id"] for r in client.get("sessions?status=pending").json()] == [2, 3]
    assert client.get("sessions?status=active").json() == [row]
    assert client.get(STATUS, headers=READER).json()["active_session_id"] == 1
    qr = {"session_id": 1, "mssv": "SV001"}
    assert client.post("attendance/qr/validate", json=qr).json()["is_valid"]
    assert client.post(path).status_code == 409
    assert client.put("schedules/1", json=dict(COURSE, start_at="10:00")).status_code == 200
    assert client.get("sessions/1").json() == row
    clock[0] = START + timedelta(minutes=30)
    assert not client.post("attendance/qr/validate", json=qr).json()["is_valid"]
    assert not client.get(STATUS, headers=READER).json()["active_session_id"]
    assert client.post(path).status_code == 409


def test_open_early_cannot_reopen_or_overlap_same_class(dashboard):
    client, clock, _ = dashboard
    clock[0] = START - timedelta(hours=1)
    assert client.post("schedules", json=COURSE).status_code == 200
    assert client.post("sessions/1/open-early").status_code == 200
    assert client.post("sessions/2/open-early").status_code == 409
    earlier = dict(COURSE, start_at="08:30", end_at="09:00", last_week=COURSE["first_week"])
    assert client.post("schedules", json=earlier).status_code == 409
    close = {"status": "closed", "confirm_incomplete": True}
    assert client.patch("sessions/1/status", json=close).status_code == 200
    assert client.post("sessions/1/open-early").status_code == 409
    clock[0] = START
    assert client.get("sessions/1").json()["status"] == "closed"
    assert client.post("sessions/999/open-early").status_code == 404
    client.headers.pop("Authorization")
    assert client.post("sessions/2/open-early").status_code == 401


def test_parallel_classes_uid_and_roster(dashboard, camera_jpeg):
    client, clock, factory = dashboard
    assert client.post("schedules", json=COURSE).status_code == 200
    assert client.post("schedules", json=dict(COURSE, class_id=2)).status_code == 409
    assert client.post("schedules", json=dict(COURSE, lecturer_id=3)).status_code == 409
    assert client.post("schedules", json=dict(COURSE, class_id=2, lecturer_id=3)).status_code == 200
    assert len(client.get("schedules", headers=headers("gv1")).json()["schedules"]) == 1
    assert client.put("schedules/1", json=dict(COURSE, lecturer_id=3)).status_code == 409
    with factory() as db:
        assert db.query(Subject).count() == 1
        assert db.query(AttendanceSession).count() == 6
    clock[0] = START
    assert client.get(STATUS, headers=READER).json()["active_count"] == 2
    wrong_class = client.post("attendance/qr/validate", json={"session_id": 1, "mssv": "SV002"})
    assert not wrong_class.json()["is_valid"]
    files = {"image": ("cam.jpg", camera_jpeg, "image/jpeg")}
    card = {"card_uid": "11:22:33:02"}
    response = client.post("attendance/esp32/verify", headers=READER, data=card, files=files).json()
    assert response["mssv"] == "SV002" and response["session_code"] == "TKB-2-20261214"
    assert response["status"] == "no_face_profile"
    response = client.post("attendance/esp32/verify", headers=READER, data=dict(card, session_id=1), files=files)
    assert response.json()["status"] == "not_in_class"
    with factory() as db:
        db.add(AttendanceRecord(student_id=1, session_id=1, attendance_time=START))
        db.commit()
    assert client.patch("sessions/1/status", json={"status": "closed"}).status_code == 200
    assert client.get(STATUS, headers=READER).json()["class_code"] == "C2"


def test_esp32_camera_thresholds_only_apply_to_card_scans(dashboard, monkeypatch):
    import base64
    from unittest.mock import Mock
    import cv2
    import numpy as np

    client, clock, factory = dashboard
    assert client.post("schedules", json=COURSE).status_code == 200
    clock[0] = START
    with factory() as db:
        db.add(FaceProfile(student_id=1, image_reference="test.jpg", embedding="[1,0]"))
        db.commit()

    # Ảnh thử có độ nét khoảng 6, nằm giữa hai ngưỡng của ESP32 và webcam.
    frame = np.tile(np.repeat([120, 125], 8), (480, 40)).astype(np.uint8)
    jpeg = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 100])[1].tobytes()
    detector, embedder = Mock(), Mock()
    detector.detect_faces.return_value = ("SUCCESS", None, None)
    verifier = attendance_service.FaceVerifier(detector, embedder)
    verifier.compute_similarity = Mock(return_value=0.44)
    monkeypatch.setattr(attendance_service, "FaceVerifier", lambda: verifier)

    webcam = dict(session_id=1, mssv="SV001", image_base64=base64.b64encode(jpeg).decode(),
                  request_id="webcam", device_code="DEV_ESP32_S3")
    assert client.post("attendance/verify", json=webcam).json()["result_code"] == "LOW_QUALITY"
    detector.detect_faces.assert_not_called()
    response = client.post("attendance/esp32/verify", headers=READER, data={"card_uid": "11223301"},
                           files={"image": ("cam.jpg", jpeg, "image/jpeg")})
    assert response.json()["success"] is True
    with factory() as db:
        record = db.query(AttendanceRecord).one()
        assert record.verification_method == "RFID_AND_FACE_AI"
        assert "attendance_photo" in inspect(record).unloaded
        photo_id = record.id
    assert client.get("sessions/1/roster").json()[0]["photo_record_id"] == photo_id
    assert client.get("attendance/sessions/1").json()[0]["has_photo"]
    assert client.get("attendance").json()[0]["has_photo"]
    route = f"attendance/{photo_id}/photo"
    photo = client.get(route)
    assert photo.headers["content-type"] == "image/jpeg"
    assert "no-store" in photo.headers["cache-control"]
    decoded = cv2.imdecode(np.frombuffer(photo.content, np.uint8), cv2.IMREAD_GRAYSCALE)
    assert decoded.shape == frame.shape and np.abs(decoded.astype(float) - frame).mean() < 2
    other = cv2.imencode(".jpg", 255 - frame)[1].tobytes()
    again = client.post("attendance/esp32/verify", headers=READER, data={"card_uid": "11223301"},
                        files={"image": ("other.jpg", other, "image/jpeg")})
    assert again.json()["result_code"] == "ALREADY_ATTENDED"
    assert client.get(route, headers=headers("gv1")).content == photo.content
    assert client.get(route, headers=headers("gv2")).status_code == 403
    assert client.get("attendance", headers=headers("gv2")).json() == []
    client.headers.pop("Authorization")
    assert client.get(route).status_code == 401


def test_old_attendance_has_no_photo(dashboard):
    client, clock, factory = dashboard
    assert client.post("schedules", json=COURSE).status_code == 200
    with factory() as db:
        db.add(AttendanceRecord(student_id=1, session_id=1, attendance_time=START))
        db.commit()
    assert client.get("sessions/1/roster").json()[0]["photo_record_id"] is None
    assert client.get("attendance").json()[0]["has_photo"] is False
    assert client.get("attendance/1/photo").status_code == 404


def test_webcam_photo_only_saved_on_success_and_deleted_with_student(dashboard, monkeypatch, tmp_path):
    import base64
    from unittest.mock import Mock
    import cv2
    import numpy as np

    client, clock, factory = dashboard
    assert client.post("schedules", json=COURSE).status_code == 200
    clock[0] = START
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    with factory() as db:
        db.add(FaceProfile(student_id=1, image_reference=str(tmp_path / "ref.jpg"), embedding="[1,0]"))
        db.commit()
    verifier = Mock()
    verifier.verify.side_effect = [
        dict(result_code="NO_FACE", score=0, is_match=False),
        dict(result_code="MATCH", score=.95, is_match=True),
    ]
    monkeypatch.setattr(attendance_service, "FaceVerifier", lambda: verifier)
    frame = np.full((960, 1600, 3), (35, 112, 195), dtype=np.uint8)
    image = base64.b64encode(cv2.imencode(".png", frame)[1]).decode()
    data = dict(session_id=1, mssv="SV001", image_base64=image, request_id="failed")
    assert not client.post("attendance/verify", json=data).json()["success"]
    assert client.get("attendance").json() == []
    assert client.post("attendance/verify", json=dict(data, request_id="ok")).json()["success"]
    photo = client.get("attendance/1/photo")
    saved = cv2.imdecode(np.frombuffer(photo.content, np.uint8), cv2.IMREAD_COLOR)
    assert saved.shape == (768, 1280, 3)
    np.testing.assert_allclose(saved[0, 0], frame[0, 0], atol=2)
    assert client.delete("students/1").is_success
    assert client.get("attendance/1/photo").status_code == 404


def test_student_admin_crud(dashboard):
    client, _, factory = dashboard
    payload = dict(full_name="Sinh viên mới", mssv="SV003", email="new@test.com", class_id=1, card_uid="AA:BB:CC:DD")
    assert client.post("students", json=payload, headers=headers("gv1")).status_code == 403
    assert client.post("students", json=payload).json()["card_uid"] == "AABBCCDD"
    assert client.put("students/3", json={"card_uid": "11223301"}).status_code == 409
    assert client.put("students/3", json={"mssv": "SV001"}).status_code == 409
    updated = client.put("students/3", json={"mssv": "TEST3", "card_uid": "", "full_name": "Mới"})
    assert updated.json()["card_uid"] is None and updated.json()["mssv"] == "TEST3"
    with factory() as db:
        db.add(FaceProfile(student_id=3, image_reference="test.jpg", embedding="[]"))
        db.commit()
    assert client.get("students/3").json()["has_face_registered"]
    assert client.delete("students/3").status_code == 200
    assert len(client.get("students?class_id=1").json()) == 1


def test_legacy_schema_is_upgraded_in_place():
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE subjects (id INTEGER PRIMARY KEY)"))
        conn.execute(text("INSERT INTO subjects VALUES (1)"))
        conn.execute(text("CREATE TABLE students (id INTEGER PRIMARY KEY)"))
        conn.execute(text("INSERT INTO students VALUES (42)"))
        conn.execute(text("CREATE TABLE attendance_sessions (id INTEGER PRIMARY KEY)"))
        conn.execute(text("CREATE TABLE attendance_records (id INTEGER PRIMARY KEY)"))
        conn.execute(text("INSERT INTO attendance_records VALUES (7)"))
    Base.metadata.create_all(engine)
    upgrade_schema(engine)
    upgrade_schema(engine)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT is_archived FROM subjects")).scalar() == 0
        assert conn.execute(text("SELECT id, card_uid FROM students")).one() == (42, None)
        assert conn.execute(text("SELECT id, attendance_photo FROM attendance_records")).one() == (7, None)
        assert "schedule_id" in {c["name"] for c in inspect(conn).get_columns("attendance_sessions")}


def test_short_session_and_verify_after_close(dashboard):
    client, clock, factory = dashboard
    assert client.post("schedules", json=dict(COURSE, end_at="09:25")).status_code == 200
    clock[0] = START + timedelta(minutes=10)
    assert client.get("sessions/1").json()["status"] == "closed"
    request = dict(session_id=1, mssv="SV001", image_base64="", request_id="scan")
    assert client.post("attendance/verify", json=request).json()["result_code"] == "SESSION_CLOSED"
    with factory() as db:
        assert db.query(AttendanceRecord).count() == 0


def test_face_processing_cannot_extend_window(dashboard):
    client, clock, factory = dashboard
    assert client.post("schedules", json=COURSE).status_code == 200
    clock[0] = START + timedelta(minutes=29)

    class Verifier:
        def verify(self, image, embedding, *, esp32_camera):
            assert not esp32_camera
            clock[0] += timedelta(minutes=1)
            return {"result_code": "MATCH", "score": 0.99, "is_match": True}

    with factory() as db:
        db.add(FaceProfile(student_id=1, image_reference="test.jpg", embedding="[]"))
        db.commit()
        service = attendance_service.AttendanceService(db, verifier=Verifier())
        result = service.verify_attendance_from_image("SV001", 1, object(), "TEST", "deadline")
        assert result.result_code == "SESSION_CLOSED"
        assert db.query(AttendanceRecord).count() == 0


def test_invalid_schedule_and_unknown_uid(dashboard, camera_jpeg):
    client, clock, _ = dashboard
    assert client.post("schedules", json=dict(COURSE, end_at="07:00")).status_code == 422
    assert client.post("schedules", json=dict(COURSE, weekday=7)).status_code == 422
    assert client.post("schedules", json=dict(COURSE, last_week="2026-12-07")).status_code == 422
    assert client.post("schedules", json=COURSE).status_code == 200
    clock[0] = START
    files = {"image": ("cam.jpg", camera_jpeg, "image/jpeg")}
    response = client.post("attendance/esp32/verify", headers=READER, data={"mssv": "SV001", "card_uid": "00001111"}, files=files)
    assert response.json()["status"] == "invalid_student"
    client.headers.pop("Authorization")
    assert client.get("students").status_code == 401
    assert client.patch("sessions/1/status", json={"status": "closed"}).status_code == 401


def test_admin_removes_one_schedule_or_the_whole_subject(dashboard):
    client, _, _ = dashboard
    for data in (COURSE, dict(COURSE, lecturer_id=3, class_id=2),
                 dict(COURSE, semester="2026-2", first_week="2027-01-04", last_week="2027-01-11")):
        assert client.post("schedules", json=data).json()["subject_id"] == 1
    for route in ("subjects/1", "schedules/1"):
        assert client.delete(route, headers=headers("gv1")).status_code == 403
    assert client.delete("schedules/1").json() == {"deleted_schedules": 1, "deleted_sessions": 3}
    assert client.delete("schedules/1").status_code == 404
    assert len(client.get("sessions").json()) == 5
    assert len(client.get("subjects").json()) == 1
    assert client.delete("subjects/1").json() == {"deleted_schedules": 2, "deleted_sessions": 5}
    assert not client.get("schedules").json()["schedules"]
    assert not client.get("sessions").json()
    assert not client.get("subjects").json()
    assert client.delete("subjects/1").status_code == 404
    client.headers.pop("Authorization")
    assert client.delete("subjects/1").status_code == 401
    assert client.delete("schedules/1").status_code == 401


def test_subject_removal_preserves_history_and_open_sessions(dashboard):
    client, clock, factory = dashboard
    assert client.post("schedules", json=COURSE).is_success
    clock[0] = START + timedelta(days=1)
    assert client.post("sessions/2/open-early").is_success
    extra = dict(session_code="EXTRA", subject_id=1, class_id=2, lecturer_id=3,
                 start_time="2027-05-01T09:00", end_time="2027-05-01T10:00")
    assert client.post("sessions", json=extra).is_success
    with factory() as db:
        db.add(AttendanceRecord(student_id=1, session_id=1, attendance_time=START, attendance_photo=b"photo"))
        db.commit()
    assert client.delete("subjects/1").json() == {"deleted_schedules": 1, "deleted_sessions": 2}
    assert not client.get("subjects").json()
    assert client.post("sessions", json=extra).status_code == 400
    history = client.get("sessions").json()
    assert [s["status"] for s in history] == ["closed", "active"]
    assert history[0]["subject_name"] == COURSE["subject_name"]
    assert client.get("attendance/1/photo").content == b"photo"
    with factory() as db:
        assert db.query(AttendanceSession).filter(AttendanceSession.schedule_id.is_not(None)).count() == 0
        assert db.query(Enrollment).count() == 1
    later = dict(COURSE, first_week="2027-02-01", last_week="2027-02-08")
    assert client.post("schedules", json=later).is_success
    assert len(client.get("subjects").json()) == 1
    assert len(client.get("sessions").json()) == 4


def test_delete_unscheduled_subject_does_not_affect_other_subjects(dashboard):
    client, _, factory = dashboard
    assert client.post("schedules", json=COURSE).is_success
    unused = client.post("subjects", json={"subject_code": "CS999", "subject_name": "Demo"}).json()
    assert client.delete(f"subjects/{unused['id']}").json() == {"deleted_schedules": 0, "deleted_sessions": 0}
    with factory() as db:
        assert db.get(Subject, unused["id"]) is None
    assert len(client.get("sessions").json()) == 3
    assert len(client.get("subjects").json()) == 1


def test_reused_schedule_id_does_not_conflict_with_retained_session_code(dashboard):
    client, clock, _ = dashboard
    assert client.post("schedules", json=COURSE).is_success
    clock[0] = START + timedelta(minutes=5)
    assert client.delete("schedules/1").is_success
    assert client.post("schedules", json=dict(COURSE, start_at="13:00", end_at="15:00")).is_success
    rows = client.get("sessions").json()
    assert len({s["session_code"] for s in rows}) == len(rows) == 4


def test_edit_future_course_code_and_name(dashboard):
    client, _, factory = dashboard
    assert client.post("schedules", json=COURSE).status_code == 200
    changed = dict(COURSE, subject_code="CS107", subject_name="Tin học mới", weekday=2, lecturer_id=3)
    response = client.put("schedules/1", json=changed)
    assert response.status_code == 200, response.text
    assert response.json()["subject_code"] == "CS107"
    assert len(client.get("subjects").json()) == 1
    rows = client.get("sessions").json()
    assert len(rows) == 3
    assert rows[0]["subject_name"] == "Tin học mới" and rows[0]["lecturer_id"] == 3
    assert rows[0]["start_time"] == "2026-12-16T09:15:00"


def test_camera_test_gallery_is_private_and_independent(dashboard):
    import cv2
    import numpy as np
    client, clock, factory = dashboard
    base = "camera-tests"
    for method, url in (("GET", base), ("POST", base + "/start"), ("POST", base + "/stop")):
        assert client.request(method, url, headers=headers("gv1")).status_code == 403
    assert client.post(base + "/start").json()["active"]
    assert not client.get(STATUS, headers=READER).json()["camera_test_id"]
    assert client.get(STATUS, headers={"X-Camera-Test": "1"}).status_code == 403
    command = client.get(STATUS, headers={**READER, "X-Camera-Test": "1"}).json()
    assert not command["active_session_id"] and command["camera_test_id"]
    assert client.get(base).json()["ready"]
    path = base + "/" + command["camera_test_id"] + "/capture"
    reader = {**READER, "X-Card-UID": "11223301", "Content-Type": "image/jpeg"}
    assert client.post(path, content=b"fake").status_code == 403
    assert client.post(path, content=b"fake", headers=reader).status_code == 400
    for level in range(7):
        jpeg = cv2.imencode(".jpg", np.full((240, 320, 3), level, np.uint8))[1].tobytes()
        assert client.post(path, content=jpeg, headers=reader).json()["saved"]
    data = client.get(base).json()
    assert data["more"] and len(data["photos"]) == 6
    latest = data["photos"][0]
    assert latest["mssv"] == "SV001" and latest["sharpness"] == 0 and latest["brightness"] == 6
    older = client.get(base, params={"before": data["photos"][-1]["id"]}).json()
    assert len(older["photos"]) == 1 and not older["more"]
    url = f"{base}/photos/{latest['id']}"
    assert client.get(url, headers=headers("gv2")).status_code == 403
    assert client.delete(url, headers=headers("gv2")).status_code == 403
    assert client.get(url).content == jpeg
    assert client.post(base + "/stop").json()["active"] is False
    assert client.post(path, content=jpeg, headers=reader).status_code == 409
    assert client.get(url).content == jpeg
    assert client.delete(url).json()["deleted"] is True
    assert client.delete(url).json()["deleted"] is False
    assert client.get(base).json()["total"] == 6
    assert client.get(url).status_code == 404
    with factory() as db:
        assert db.query(AttendanceRecord).count() == db.query(FaceProfile).count() == 0
    assert client.delete("students/1").is_success
    assert not client.get(base).json()["photos"]
    client.headers.pop("Authorization")
    assert client.get(base).status_code == 401


def test_clear_camera_photos_only_deletes_confirmed_history(dashboard):
    client, _, factory = dashboard
    assert client.post("schedules", json=COURSE).is_success
    assert client.post("camera-tests/start").json()["active"]

    def photo():
        return CameraTestPhoto(student_id=1, captured_at=START, sharpness=1, brightness=2, photo=b"test")

    with factory() as db:
        db.add_all([photo() for _ in range(7)])
        db.add(AttendanceRecord(student_id=1, session_id=1, attendance_photo=b"attendance"))
        db.add(FaceProfile(student_id=1, image_reference="ref.jpg", embedding="[]"))
        db.commit()

    older = client.get("camera-tests?before=2").json()
    assert len(older["photos"]) == 1 and older["total"] == 7 and older["latest_id"] == 7
    route = "camera-tests/photos"
    params = {"through_id": older["latest_id"]}
    assert client.delete(route, params=params, headers=headers("gv1")).status_code == 403
    assert client.delete(route).status_code == 422
    assert client.delete(route, params={"through_id": 0}).status_code == 422
    with factory() as db:
        db.add(photo())
        db.commit()
    assert client.delete(route, params=params).json() == {"deleted": 7}
    history = client.get("camera-tests").json()
    assert history["active"] and history["total"] == 1 and history["photos"][0]["id"] == 8
    assert client.delete(route, params={"through_id": 8}).json() == {"deleted": 1}
    empty = client.get("camera-tests").json()
    assert empty["total"] == 0 and empty["latest_id"] is None and not empty["photos"]
    with factory() as db:
        assert db.query(AttendanceRecord).one().attendance_photo == b"attendance"
        assert db.query(FaceProfile).one().image_reference == "ref.jpg"
    client.headers.pop("Authorization")
    assert client.delete(route, params=params).status_code == 401


def test_camera_test_expiry_does_not_interfere_with_card_issuance(dashboard):
    client, clock, _ = dashboard
    assert client.put("students/1", json={"card_uid": None}).is_success
    assert client.post("camera-tests/start").is_success
    assert client.post(ISSUE).status_code == 409
    clock[0] += timedelta(minutes=5)
    assert not client.get("camera-tests").json()["active"]
    assert not client.get(STATUS, headers={**READER, "X-Camera-Test": "1"}).json()["camera_test_id"]
    assert client.post(ISSUE).is_success
    assert client.post("camera-tests/start").status_code == 409


def prepare_card(client):
    assert client.put("students/1", json={"card_uid": None}).status_code == 200
    result = client.post(ISSUE)
    assert result.status_code == 200, result.text
    assert result.json()["status"] == "waiting"
    request_id = result.json()["request_id"]
    assert client.get(STATUS).status_code == 403
    command = client.get(STATUS, headers=READER).json()
    assert command["issue_id"] == request_id and command["issue_mssv"] == "SV001"
    assert command["active_session_id"] is None
    path = "card-issues/" + request_id
    assert client.get(path).json()["status"] == "ready"
    return path


def test_issue_card_requires_paired_reader_and_readback(dashboard):
    client, _, _ = dashboard
    assert client.post(ISSUE, headers=headers("gv1")).status_code == 403
    assert client.post(ISSUE).status_code == 409
    path = prepare_card(client)
    assert client.post(ISSUE).json()["request_id"] == path.split("/")[-1]
    uid = {"card_uid": "A1:B2:C3:D4"}
    assert client.post(path + "/reserve", json=uid).status_code == 403
    assert client.post(path + "/result", headers=READER, json=dict(uid, readback="SV001")).status_code == 409
    assert client.post(path + "/reserve", json=uid, headers=READER).json()["mssv"] == "SV001"
    assert client.get(path).json()["status"] == "writing"
    assert client.delete(path).status_code == 409
    assert client.put("students/1", json={"mssv": "SV003"}).status_code == 409
    assert client.put("students/2", json=uid).status_code == 409
    assert client.post(path + "/result", headers=READER, json=dict(uid, readback="SV002")).status_code == 409
    assert client.get("students/1").json()["card_uid"] is None
    for _ in range(2):
        result = client.post(path + "/result", headers=READER, json=dict(uid, readback="SV001"))
        assert result.json()["status"] == "completed"
    assert client.get("students/1").json()["card_uid"] == "A1B2C3D4"
    assert not client.get(STATUS, headers=READER).json()["issue_id"]


def test_busy_reader_cancel_expire_and_delete(dashboard):
    client, clock, factory = dashboard
    assert client.put("students/2", json={"card_uid": None}).status_code == 200
    path = prepare_card(client)
    assert client.post("card-issues/students/2").status_code == 409
    assert client.delete(path).json()["status"] == "cancelled"
    assert client.post(path + "/reserve", headers=READER, json={"card_uid": "00112233"}).status_code == 409
    path = prepare_card(client)
    clock[0] += timedelta(seconds=91)
    assert client.get(path).json()["status"] == "expired"
    assert not client.get(STATUS, headers=READER).json()["issue_id"]
    path = prepare_card(client)
    assert client.delete("students/1").status_code == 200
    assert client.get(path).status_code == 404
    assert client.post(path + "/result", headers=READER,
                       json={"card_uid": "11223344", "readback": "SV001"}).status_code == 404
    with factory() as db:
        assert db.query(CardIssue).count() == 0


def test_duplicate_or_nonblank_card_never_assigned(dashboard):
    client, _, _ = dashboard
    path = prepare_card(client)
    assert client.post(path + "/reserve", headers=READER, json={"card_uid": "11223302"}).status_code == 409
    assert client.get(path).json()["status"] == "failed"
    path = prepare_card(client)
    result = client.post(path + "/result", headers=READER,
                         json={"card_uid": "12345678", "error": "Thẻ không trắng"})
    assert result.json()["status"] == "failed"
    assert client.get("students/1").json()["card_uid"] is None


def test_upload_replace_and_delete_face_and_uid(dashboard, monkeypatch, tmp_path):
    import cv2
    import numpy as np
    from pathlib import Path
    from unittest.mock import Mock

    client, _, factory = dashboard
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path))
    detector, embedder = Mock(), Mock()
    detector.detect_faces.return_value = ("SUCCESS", None, None)
    embedder.embedding_to_json.return_value = "[0.1]"
    monkeypatch.setattr(student_service, "FaceDetector", lambda: detector)
    monkeypatch.setattr(student_service, "FaceEmbedder", lambda: embedder)
    data = np.random.default_rng(0).integers(0, 255, (160, 160, 3), dtype=np.uint8)
    files = {"file": ("photo.jpg", cv2.imencode(".jpg", data)[1].tobytes(), "image/jpeg")}
    route = "students/1/face-profile"
    assert client.post(route, files=files, headers=headers("gv1")).status_code == 403
    assert client.post(route, files={"file": ("empty.jpg", b"", "image/jpeg")}).status_code == 400
    old = Path(client.post(route, files=files).json()["image_reference"])
    assert old.is_file()
    old_photo = old.read_bytes()
    photo = route + "/photo"
    for name in ("admin", "gv1"):
        response = client.get(photo, headers=headers(name))
        assert response.content == old_photo
        assert response.headers["content-type"] == "image/jpeg"
        assert "no-store" in response.headers["cache-control"]
    files["file"] = ("new.jpg", cv2.imencode(".jpg", 255 - data)[1].tobytes(), "image/jpeg")
    new = Path(client.post(route, files=files).json()["image_reference"])
    assert new.is_file() and not old.exists()
    assert new.read_bytes() != old_photo
    assert client.get(photo, headers=headers("gv1")).content == new.read_bytes()
    assert client.get("students?class_id=1").json()[0]["has_face_registered"]
    legacy = tmp_path / "SV001_1234567890.jpg"
    legacy.write_bytes(b"old")
    other = tmp_path / "SV002_1234567890.jpg"
    other.write_bytes(b"keep")
    assert client.delete("students/1").status_code == 200
    assert client.get(photo).status_code == 404
    assert not new.exists() and not legacy.exists() and other.exists()
    with factory() as db:
        assert db.query(Student).filter_by(card_uid="11223301").count() == 0
        assert db.query(FaceProfile).filter_by(student_id=1).count() == 0


def test_face_photo_requires_authorized_user_and_active_local_file(dashboard, monkeypatch, tmp_path):
    client, _, factory = dashboard
    root = tmp_path / "faces"
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(root))
    route = "students/1/face-profile/photo"
    assert client.get(route).status_code == 404
    local = root / "portrait.jpg"
    local.write_bytes(b"photo")
    outside = tmp_path / "outside.jpg"
    outside.write_bytes(b"private")
    with factory() as db:
        profile = FaceProfile(student_id=1, image_reference=str(local), embedding="[]", registration_status="inactive")
        db.add(profile)
        db.commit()
        assert client.get(route).status_code == 404
        profile.registration_status = "active"
        for path in (outside, root / "missing.jpg"):
            profile.image_reference = str(path)
            db.commit()
            assert client.get(route).status_code == 404
        profile.image_reference = str(local)
        db.get(User, 3).role = "guest"
        db.commit()
    assert client.get(route, headers=headers("gv2")).status_code == 403
    client.headers.pop("Authorization")
    assert client.get(route).status_code == 401
    assert client.get("http://testserver/data/faces/.gitkeep").status_code == 404
