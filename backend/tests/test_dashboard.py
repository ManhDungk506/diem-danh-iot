from datetime import datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.security import create_access_token
from app.db.database import get_db
from app.db.init_db import upgrade_schema
from app.main import app
from app.models import (Base, AttendanceRecord, AttendanceSession, ClassModel, Enrollment,
                        FaceProfile, Student, Subject, User)
from app.services import attendance_service, session_service
from app.api.v1 import attendance, schedules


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
    for module in (session_service, attendance_service, attendance, schedules):
        monkeypatch.setattr(module, "local_now", lambda: clock[0])
    app.dependency_overrides[get_db] = override
    client = TestClient(app, base_url="http://testserver/api/v1/", headers=headers("admin"))
    try:
        yield client, clock, factory
    finally:
        client.close()
        app.dependency_overrides.pop(get_db)
        engine.dispose()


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
        assert bool(client.get("attendance/esp32/status").json()["active_session_id"]) == expected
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


def test_parallel_classes_uid_and_roster(dashboard):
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
    assert client.get("attendance/esp32/status").json()["active_count"] == 2
    wrong_class = client.post("attendance/qr/validate", json={"session_id": 1, "mssv": "SV002"})
    assert not wrong_class.json()["is_valid"]
    files = {"image": ("cam.jpg", b"invalid", "image/jpeg")}
    card = {"card_uid": "11:22:33:02"}
    response = client.post("attendance/esp32/verify", data=card, files=files).json()
    assert response["mssv"] == "SV002" and response["session_code"] == "TKB-2-20261214"
    assert response["status"] == "no_face_profile"
    response = client.post("attendance/esp32/verify", data=dict(card, session_id=1), files=files)
    assert response.json()["status"] == "not_in_class"
    with factory() as db:
        db.add(AttendanceRecord(student_id=1, session_id=1, attendance_time=START))
        db.commit()
    assert client.patch("sessions/1/status", json={"status": "closed"}).status_code == 200
    assert client.get("attendance/esp32/status").json()["class_code"] == "C2"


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
        conn.execute(text("CREATE TABLE students (id INTEGER PRIMARY KEY)"))
        conn.execute(text("INSERT INTO students VALUES (42)"))
        conn.execute(text("CREATE TABLE attendance_sessions (id INTEGER PRIMARY KEY)"))
    Base.metadata.create_all(engine)
    upgrade_schema(engine)
    upgrade_schema(engine)
    with engine.connect() as conn:
        assert conn.execute(text("SELECT id, card_uid FROM students")).one() == (42, None)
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
        def verify(self, image, embedding):
            clock[0] += timedelta(minutes=1)
            return {"result_code": "MATCH", "score": 0.99, "is_match": True}

    with factory() as db:
        db.add(FaceProfile(student_id=1, image_reference="test.jpg", embedding="[]"))
        db.commit()
        service = attendance_service.AttendanceService(db, verifier=Verifier())
        result = service.verify_attendance_from_image("SV001", 1, object(), "TEST", "deadline")
        assert result.result_code == "SESSION_CLOSED"
        assert db.query(AttendanceRecord).count() == 0


def test_invalid_schedule_and_unknown_uid(dashboard):
    client, clock, _ = dashboard
    assert client.post("schedules", json=dict(COURSE, end_at="07:00")).status_code == 422
    assert client.post("schedules", json=dict(COURSE, weekday=7)).status_code == 422
    assert client.post("schedules", json=dict(COURSE, last_week="2026-12-07")).status_code == 422
    assert client.post("schedules", json=COURSE).status_code == 200
    clock[0] = START
    files = {"image": ("cam.jpg", b"invalid", "image/jpeg")}
    response = client.post("attendance/esp32/verify", data={"mssv": "SV001", "card_uid": "00001111"}, files=files)
    assert response.json()["status"] == "invalid_student"
    client.headers.pop("Authorization")
    assert client.get("students").status_code == 401
    assert client.patch("sessions/1/status", json={"status": "closed"}).status_code == 401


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
