import io
import pytest
from datetime import datetime, timedelta
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.base import Base
from app.db.database import get_db
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.student import Student
from app.models.device import Device
from app.models.rfid_card import RfidCard
from app.models.attendance_session import AttendanceSession


@pytest.fixture
def esp32_client():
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
    db.add_all([Device(device_code="DEV_ESP32_S3", device_name="ESP32 test"),
                RfidCard(card_uid="AABBCCDD", student_id=st.id)])
    db.commit()

    now = datetime.now()
    ses = AttendanceSession(
        session_code="SES_ESP32_TEST",
        class_id=cls.id,
        subject_id=sub.id,
        lecturer_id=1,
        start_time=now - timedelta(hours=1),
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
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()
    db.close()


def test_esp32_status_returns_active_session(esp32_client):
    res = esp32_client.get("/api/v1/attendance/esp32/status")
    assert res.status_code == 200
    data = res.json()
    assert data["online"] is True
    assert data["active_session_code"] == "SES_ESP32_TEST"


def test_esp32_verify_invalid_student(esp32_client):
    fake_jpg = io.BytesIO(b"\xff\xd8\xff\xe0invalid_jpeg")
    res = esp32_client.post(
        "/api/v1/attendance/esp32/verify",
        data={"mssv": "UNKNOWN_999", "device_code": "DEV_ESP32_S3", "card_uid": "AABBCCDD"},
        files={"image": ("face.jpg", fake_jpg, "image/jpeg")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is False
    assert data["status"] == "invalid_student"
    assert data["result_code"] == "STUDENT_NOT_FOUND"


def test_esp32_verify_no_face_profile(esp32_client):
    fake_jpg = io.BytesIO(b"\xff\xd8\xff\xe0invalid_jpeg")
    res = esp32_client.post(
        "/api/v1/attendance/esp32/verify",
        data={"mssv": "SV001", "device_code": "DEV_ESP32_S3", "card_uid": "AABBCCDD"},
        files={"image": ("face.jpg", fake_jpg, "image/jpeg")},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["success"] is False
    assert data["status"] == "no_face_profile"
