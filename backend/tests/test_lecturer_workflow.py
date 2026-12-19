import io
import json
import pytest
import numpy as np
from datetime import datetime, timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.base import Base
from app.db.database import get_db
from app.models.user import User
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.course import Course
from app.models.student import Student
from app.models.rfid_card import RfidCard
from app.core.security import create_access_token
from app.models.face_profile import FaceProfile
from app.models.enrollment import Enrollment
from app.models.attendance_session import AttendanceSession
from app.models.attendance import AttendanceRecord
from app.models.device import Device
from app.core.security import get_password_hash


@pytest.fixture
def lecturer_env():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()

    lecturer = User(
        username="gv_test",
        password_hash=get_password_hash("admin123"),
        full_name="TS. Giảng Viên Test",
        email="gv@test.edu.vn",
        role="lecturer",
        is_active=True,
    )
    cls = ClassModel(class_code="D22_IOT01", class_name="Kỹ thuật IoT 01", academic_year="2026")
    subj = Subject(subject_code="IOT101", subject_name="Internet of Things")
    db.add_all([lecturer, cls, subj])
    db.commit()

    course = Course(
        course_code="IOT101-N01",
        course_name="Internet of Things - Nhóm 01",
        subject_id=subj.id,
        class_id=cls.id,
        lecturer_id=lecturer.id,
        semester="HK1 2026-2027",
        status="active",
    )
    dev_s3 = Device(
        device_code="DEV_ESP32_S3",
        device_name="ESP32-S3-N16R8",
        device_type="esp32_hardware",
        status="offline",
    )
    db.add_all([course, dev_s3])
    db.commit()

    # Tạo 5 sinh viên giả lập + đăng ký học phần + hồ sơ khuôn mặt
    fake_emb = json.dumps([0.1] * 128)
    students = []
    for idx, (mssv, name) in enumerate(
        [
            ("SV001", "Nguyễn Văn An"),
            ("SV002", "Trần Minh Bình"),
            ("SV003", "Lê Hoàng Nam"),
            ("SV004", "Phạm Thu Hà"),
            ("SV005", "Võ Minh Anh"),
        ],
        1,
    ):
        st = Student(
            mssv=mssv,
            full_name=name,
            email=f"sv00{idx}@test.edu.vn",
            class_id=cls.id,
            status="active",
        )
        db.add(st)
        db.commit()
        db.add(
            FaceProfile(
                student_id=st.id,
                image_reference=f"data/faces/{mssv}.jpg",
                embedding=fake_emb,
                registered_by=lecturer.id,
            )
        )
        db.add(
            Enrollment(
                student_id=st.id,
                course_id=course.id,
                class_id=cls.id,
                subject_id=subj.id,
            )
        )
        students.append(st)

    # Tạo thêm 1 sinh viên KHÔNG thuộc học phần IOT101-N01
    outsider = Student(
        mssv="SV999",
        full_name="Sinh Viên Ngoài Lớp",
        email="sv999@test.edu.vn",
        status="active",
    )
    db.add(outsider)
    db.commit()

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as client:
        yield client, db, lecturer, course, dev_s3, students, outsider
    app.dependency_overrides.clear()
    db.close()


def _auth_headers(client: TestClient) -> dict:
    login_res = client.post(
        "/api/v1/auth/login",
        json={"username": "gv_test", "password": "admin123"},
    )
    assert login_res.status_code == 200
    token = login_res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_five_student_attendance_roster_on_time_late_pending_absent(lecturer_env):
    client, db, lecturer, course, dev_s3, students, outsider = lecturer_env
    headers = _auth_headers(client)
    admin = User(username="admin_test", role="admin", password_hash="unused", full_name="Admin Test", email="admin_workflow@test.edu.vn")
    db.add(admin)
    db.add_all(RfidCard(student_id=student.id, card_uid=f"ABCD{int(student.mssv[2:]):04X}") for student in db.query(Student))
    db.commit()
    admin_headers = {"Authorization": f"Bearer {create_access_token(subject=admin.username, role='admin')}"}

    # 1. Tạo buổi học bắt đầu 5 phút trước (ngưỡng đi muộn = 15 phút -> hiện tại vẫn đúng giờ)
    now = datetime.now()
    ses_on_time = AttendanceSession(
        session_code="SES_IOT_B1",
        course_id=course.id,
        class_id=course.class_id,
        subject_id=course.subject_id,
        lecturer_id=lecturer.id,
        device_id=dev_s3.id,
        start_time=now - timedelta(minutes=5),
        end_time=now + timedelta(hours=2),
        late_after_minutes=15,
        status="active",
    )
    db.add(ses_on_time)
    db.commit()

    # Gắn thiết bị DEV_ESP32_S3 vào buổi học
    res_bind = client.patch(
        f"/api/v1/devices/{dev_s3.id}/session",
        json={"session_id": ses_on_time.id},
        headers=admin_headers,
    )
    assert res_bind.status_code == 200
    assert res_bind.json()["current_session_code"] == "SES_IOT_B1"

    # Mock giải mã ảnh + AI MATCH để kiểm thử luồng ESP32 -> DB -> Roster
    dummy_img = np.zeros((240, 320, 3), dtype=np.uint8)
    with patch("app.services.attendance_service.AttendanceService._decode_image_bytes", return_value=dummy_img), \
         patch("app.ai.face_verifier.FaceVerifier.verify", return_value={"result_code": "MATCH", "is_match": True, "score": 0.79, "failure_reason": None}):

        # 3 sinh viên điểm danh đúng giờ (SV001, SV002, SV004)
        for mssv in ["SV001", "SV002", "SV004"]:
            r = client.post(
                "/api/v1/attendance/esp32/verify",
                data={"mssv": mssv, "device_code": "DEV_ESP32_S3", "card_uid": f"ABCD{int(mssv[2:]):04X}"},
                files={"image": ("face.jpg", io.BytesIO(b"jpeg"), "image/jpeg")},
            )
            assert r.status_code == 200
            assert r.json()["success"] is True

        # Sinh viên ngoài lớp (SV999) bị từ chối NOT_IN_CLASS
        r_out = client.post(
            "/api/v1/attendance/esp32/verify",
            data={"mssv": "SV999", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD03E7"},
            files={"image": ("face.jpg", io.BytesIO(b"jpeg"), "image/jpeg")},
        )
        assert r_out.json()["success"] is False
        assert r_out.json()["result_code"] == "NOT_IN_CLASS"

        # Giả lập thời gian buổi học đã trôi qua ngưỡng đi muộn -> SV005 điểm danh thành 'late'
        ses_on_time.start_time = now - timedelta(minutes=25)
        db.commit()

        r_late = client.post(
            "/api/v1/attendance/esp32/verify",
            data={"mssv": "SV005", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0005"},
            files={"image": ("face.jpg", io.BytesIO(b"jpeg"), "image/jpeg")},
        )
        assert r_late.json()["success"] is True

    # 2. Kiểm tra Roster KHI BUỔI HỌC ĐANG MỞ: SV003 phải là 'not_attended' (KHÔNG phải 'absent')
    res_roster_active = client.get(f"/api/v1/sessions/{ses_on_time.id}/roster", headers=headers)
    assert res_roster_active.status_code == 200
    roster_active = res_roster_active.json()
    assert roster_active["summary"]["total_students"] == 5
    assert roster_active["summary"]["on_time_count"] == 3
    assert roster_active["summary"]["late_count"] == 1
    assert roster_active["summary"]["not_attended_count"] == 1
    assert roster_active["summary"]["absent_count"] == 0

    sv003_active = next(s for s in roster_active["students"] if s["mssv"] == "SV003")
    assert sv003_active["attendance_status"] == "not_attended"

    # 3. Giảng viên ĐÓNG buổi học -> SV003 chuyển sang 'absent' (Vắng mặt)
    res_close = client.patch(
        f"/api/v1/sessions/{ses_on_time.id}/status",
        json={"status": "closed"},
        headers=headers,
    )
    assert res_close.status_code == 200

    res_roster_closed = client.get(f"/api/v1/sessions/{ses_on_time.id}/roster", headers=headers)
    roster_closed = res_roster_closed.json()
    assert roster_closed["summary"]["on_time_count"] == 3
    assert roster_closed["summary"]["late_count"] == 1
    assert roster_closed["summary"]["not_attended_count"] == 0
    assert roster_closed["summary"]["absent_count"] == 1

    sv003_closed = next(s for s in roster_closed["students"] if s["mssv"] == "SV003")
    assert sv003_closed["attendance_status"] == "absent"

    # 4. Kiểm tra xuất CSV toàn bộ buổi học
    res_csv = client.get(f"/api/v1/reports/session/{ses_on_time.id}/export", headers=headers)
    assert res_csv.status_code == 200
    csv_text = res_csv.text
    assert "SV001" in csv_text
    assert "SV003" in csv_text
    assert "Vắng mặt" in csv_text
    assert "Đi muộn" in csv_text


def test_ambiguous_multiple_active_sessions_requires_device_binding(lecturer_env):
    client, db, lecturer, course, dev_s3, _, _ = lecturer_env
    headers = _auth_headers(client)
    admin = User(username="admin_test", role="admin", password_hash="unused", full_name="Admin Test", email="admin_workflow@test.edu.vn")
    db.add(admin)
    db.add_all(RfidCard(student_id=student.id, card_uid=f"ABCD{int(student.mssv[2:]):04X}") for student in db.query(Student))
    db.commit()
    admin_headers = {"Authorization": f"Bearer {create_access_token(subject=admin.username, role='admin')}"}

    now = datetime.now()
    s1 = AttendanceSession(
        session_code="SES_A",
        course_id=course.id,
        class_id=course.class_id,
        subject_id=course.subject_id,
        lecturer_id=lecturer.id,
        start_time=now - timedelta(minutes=5),
        end_time=now + timedelta(hours=2),
        status="active",
    )
    s2 = AttendanceSession(
        session_code="SES_B",
        course_id=course.id,
        class_id=course.class_id,
        subject_id=course.subject_id,
        lecturer_id=lecturer.id,
        start_time=now - timedelta(minutes=5),
        end_time=now + timedelta(hours=2),
        status="active",
    )
    db.add_all([s1, s2])
    db.commit()

    # ESP32 chưa gắn buổi học + có 2 buổi active -> phải từ chối AMBIGUOUS_SESSION
    res = client.post(
        "/api/v1/attendance/esp32/verify",
        data={"mssv": "SV001", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0001"},
        files={"image": ("face.jpg", io.BytesIO(b"jpeg"), "image/jpeg")},
    )
    assert res.status_code == 200
    assert res.json()["success"] is False
    assert res.json()["result_code"] == "AMBIGUOUS_SESSION"

    # Gắn cứng ESP32 vào buổi SES_B -> ping xác định chính xác SES_B
    res_assign = client.patch(
        f"/api/v1/devices/{dev_s3.id}/session",
        json={"session_id": s2.id},
        headers=admin_headers,
    )
    assert res_assign.status_code == 200
    res_ping = client.get("/api/v1/attendance/esp32/status", params={"device_code": "DEV_ESP32_S3"})
    assert res_ping.status_code == 200
    assert res_ping.json()["active_session_code"] == "SES_B"
