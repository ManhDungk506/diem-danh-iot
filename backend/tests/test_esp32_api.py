from unittest.mock import Mock
import pytest
from datetime import timedelta
from app.services.session_service import local_now
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.core.config import settings
from app.services.attendance_service import AttendanceService
from app.db.base import Base
from app.db.database import get_db
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.student import Student
from app.models.attendance_session import AttendanceSession


READER = {"X-Reader-Code": "DEV_ESP32_S3", "X-Reader-Key": "test-only"}
STATUS = "/api/v1/attendance/esp32/status"
VERIFY = "/api/v1/attendance/esp32/verify"


@pytest.fixture
def esp32_client(monkeypatch):
    monkeypatch.setattr(settings, "CARD_READER_KEY", READER["X-Reader-Key"])
    monkeypatch.setattr(settings, "CARD_READER_CODE", READER["X-Reader-Code"])
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()

    cls = ClassModel(class_code="CNTT01", class_name="CNTT 01", academic_year="2026")
    sub = Subject(subject_code="IOT101", subject_name="IoT")
    db.add_all([cls, sub])
    db.commit()

    st = Student(
        mssv="SV001",
        full_name="Nguyễn Văn A",
        email="sv001@test.edu.vn",
        class_id=cls.id,
        status="active",
    )
    db.add(st)
    db.commit()

    now = local_now()
    ses = AttendanceSession(
        session_code="SES_ESP32_TEST",
        class_id=cls.id,
        subject_id=sub.id,
        lecturer_id=1,
        start_time=now - timedelta(minutes=5),
        end_time=now + timedelta(hours=2),
        status="active",
    )
    db.add(ses)
    db.commit()

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    # Do not run the application lifespan against the configured production DB.
    client = TestClient(app)
    try:
        yield client
    finally:
        client.close()
        app.dependency_overrides.pop(get_db)
        db.close()
        engine.dispose()


def test_esp32_status_returns_active_session(esp32_client):
    res = esp32_client.get(STATUS, headers=READER)
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-store"
    data = res.json()
    assert data["online"] is True
    assert data["active_session_code"] == "SES_ESP32_TEST"


def test_esp32_verify_invalid_student(esp32_client, camera_jpeg):
    res = esp32_client.post(
        VERIFY, headers=READER,
        data={"mssv": "UNKNOWN_999", "device_code": "DEV_ESP32_S3"},
        files={"image": ("face.jpg", camera_jpeg, "image/jpeg")},
    )
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-store"
    data = res.json()
    assert data["success"] is False
    assert data["status"] == "invalid_student"
    assert data["result_code"] == "STUDENT_NOT_FOUND"


def test_esp32_verify_no_face_profile(esp32_client, camera_jpeg):
    res = esp32_client.post(
        VERIFY, headers=READER,
        data={"mssv": "SV001", "device_code": "DEV_ESP32_S3"},
        files={"image": ("face.jpg", camera_jpeg, "image/jpeg")},
    )
    assert res.status_code == 200
    assert res.headers["cache-control"] == "no-store"
    data = res.json()
    assert data["success"] is False
    assert data["status"] == "no_face_profile"


@pytest.mark.parametrize("headers", [
    {},
    {"X-Reader-Code": READER["X-Reader-Code"]},
    {**READER, "X-Reader-Code": "ANOTHER_READER"},
    {**READER, "X-Reader-Key": "wrong"},
])
def test_reject_unpaired_reader_before_verification(esp32_client, monkeypatch, headers, camera_jpeg):
    verify = Mock()
    monkeypatch.setattr(AttendanceService, "verify_esp32_attendance", verify)
    assert esp32_client.get(STATUS, headers=headers).status_code == 403
    files = {"image": ("face.jpg", camera_jpeg, "image/jpeg")}
    assert esp32_client.post(VERIFY, headers=headers, files=files).status_code == 403
    verify.assert_not_called()


def test_device_code_must_match_reader(esp32_client, camera_jpeg):
    response = esp32_client.post(
        VERIFY, headers=READER, data={"device_code": "OTHER"},
        files={"image": ("face.jpg", camera_jpeg, "image/jpeg")},
    )
    assert response.status_code == 403


@pytest.mark.parametrize("payload, mime, expected", [
    pytest.param(b"x" * (1024 * 1024 + 1), "image/jpeg", 413, id="oversize"),
    (b"payload", "text/plain", 415),
    (b"", "image/jpeg", 400),
    (b"\xff\xd8\xff\xe0invalid_jpeg", "image/jpeg", 400),
])
def test_bad_camera_upload_does_not_reach_ai(esp32_client, monkeypatch, payload, mime, expected):
    verify = Mock()
    monkeypatch.setattr(AttendanceService, "verify_attendance_from_image", verify)
    result = esp32_client.post(VERIFY, headers=READER, files={"image": ("face.jpg", payload, mime)})
    assert result.status_code == expected
    verify.assert_not_called()


def test_reader_rate_limit_recovers_without_blocking_status(esp32_client, camera_jpeg, monkeypatch):
    now = 100
    monkeypatch.setattr("app.api.v1.attendance.monotonic", lambda: now)
    files = {"image": ("face.jpg", camera_jpeg, "image/jpeg")}
    for _ in range(6):
        assert esp32_client.post(VERIFY, headers=READER, files=files).status_code == 200
    assert esp32_client.post(VERIFY, headers=READER, files=files).status_code == 429
    assert esp32_client.get(STATUS, headers=READER).status_code == 200
    now += 10
    assert esp32_client.post(VERIFY, headers=READER, files=files).status_code == 200
