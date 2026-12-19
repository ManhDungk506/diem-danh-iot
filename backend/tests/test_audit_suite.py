import io
import json
import cv2
import numpy as np
import pytest
from datetime import datetime, timedelta
from unittest.mock import patch
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.base import Base
from app.db.database import get_db, _enable_sqlite_foreign_keys
from app.ai.face_verifier import FaceVerifier
from app.models.user import User
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.course import Course
from app.models.student import Student
from app.models.rfid_card import RfidCard
from app.models.face_profile import FaceProfile
from app.models.enrollment import Enrollment
from app.models.attendance_session import AttendanceSession
from app.models.device import Device
from app.core.security import get_password_hash


def test_sqlite_fresh_11_tables_fk_and_persistence(tmp_path):
    """Kiểm tra khởi tạo mới SQLite: đủ 11 bảng, bật FK PRAGMA và bền vững dữ liệu sau restart."""
    db_file = tmp_path / "fresh_test.db"
    db_url = f"sqlite:///{db_file}"

    engine1 = create_engine(db_url, connect_args={"check_same_thread": False})
    event.listen(engine1, "connect", _enable_sqlite_foreign_keys)
    Base.metadata.create_all(bind=engine1)

    inspector = inspect(engine1)
    tables = set(inspector.get_table_names())
    expected_11 = {
        "users", "classes", "subjects", "courses", "students",
        "face_profiles", "enrollments", "devices",
        "attendance_sessions", "attendance_records", "verification_logs"
    }
    assert expected_11.issubset(tables)

    Session1 = sessionmaker(bind=engine1)
    s1 = Session1()
    fk_on = s1.execute(text("PRAGMA foreign_keys")).scalar()
    assert fk_on == 1

    # Thử chèn sinh viên với class_id không tồn tại -> phải lỗi IntegrityError do FK bật
    bad_student = Student(mssv="BAD001", full_name="Lỗi FK", email="bad@test.edu.vn", class_id=9999)
    s1.add(bad_student)
    with pytest.raises(IntegrityError):
        s1.commit()
    s1.rollback()

    # Chèn dữ liệu hợp lệ và đóng engine1 (giả lập tắt backend)
    cls = ClassModel(class_code="TEST_C1", class_name="Lớp C1", academic_year="2026")
    s1.add(cls)
    s1.commit()
    s1.add(Student(mssv="PERSIST01", full_name="Sinh Viên Bền Vững", email="p1@test.edu.vn", class_id=cls.id))
    s1.commit()
    s1.close()
    engine1.dispose()

    # Mở engine2 (giả lập restart backend) -> dữ liệu vẫn tồn tại
    engine2 = create_engine(db_url, connect_args={"check_same_thread": False})
    Session2 = sessionmaker(bind=engine2)
    s2 = Session2()
    found = s2.query(Student).filter(Student.mssv == "PERSIST01").first()
    assert found is not None
    assert found.full_name == "Sinh Viên Bền Vững"
    s2.close()
    engine2.dispose()


def test_real_ai_pipeline_no_face_and_low_quality():
    """Chạy trực tiếp pipeline YuNet + SFace thật (không mock) với ảnh tối và ảnh VGA 640x480 không có mặt."""
    verifier = FaceVerifier()
    dummy_ref = json.dumps([0.1] * 128)

    # 1. Ảnh VGA tối đen -> LOW_QUALITY
    dark_vga = np.zeros((480, 640, 3), dtype=np.uint8)
    res_dark = verifier.verify(dark_vga, dummy_ref)
    assert res_dark["result_code"] == "LOW_QUALITY"
    assert res_dark["is_match"] is False

    # 2. Ảnh VGA 640x480 sắc nét đủ sáng (bàn cờ) nhưng không có khuôn mặt -> NO_FACE
    bright_vga = np.full((480, 640, 3), 160, dtype=np.uint8)
    for y in range(0, 480, 20):
        for x in range(0, 640, 20):
            if ((x // 20) + (y // 20)) % 2 == 0:
                bright_vga[y:y+20, x:x+20] = 90
    res_noface = verifier.verify(bright_vga, dummy_ref)
    assert res_noface["result_code"] == "NO_FACE"
    assert res_noface["is_match"] is False


def test_all_10_integration_scenarios_with_5_students():
    """
    Kiểm thử tích hợp toàn bộ 10 kịch bản với 5 sinh viên giả lập (SV001..SV005)
    + sinh viên ngoài học phần SV999 + ảnh hỏng + không có buổi mở + nhiều buổi mở.
    """
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    event.listen(engine, "connect", _enable_sqlite_foreign_keys)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()

    lecturer = User(
        username="gv_audit",
        password_hash=get_password_hash("admin123"),
        full_name="TS. Giảng Viên Audit",
        email="gv_audit@test.edu.vn",
        role="lecturer",
        is_active=True,
    )
    cls = ClassModel(class_code="D22_IOT01", class_name="Kỹ thuật IoT 01", academic_year="2026")
    subj = Subject(subject_code="IOT101", subject_name="Internet of Things")
    db.add_all([lecturer, cls, subj])
    db.commit()

    course = Course(
        course_code="IOT101-N01",
        course_name="IoT Nhóm 01",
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

    fake_emb = json.dumps([0.1] * 128)
    for i, mssv in enumerate(["SV001", "SV002", "SV003", "SV004", "SV005"], 1):
        st = Student(mssv=mssv, full_name=f"Sinh Viên {i}", email=f"{mssv}@test.edu.vn", class_id=cls.id)
        db.add(st)
        db.commit()
        db.add(RfidCard(card_uid=f"ABCD{i:04X}", student_id=st.id))
        db.add(FaceProfile(student_id=st.id, image_reference=f"data/faces/{mssv}.jpg", embedding=fake_emb))
        db.add(Enrollment(student_id=st.id, course_id=course.id, class_id=cls.id, subject_id=subj.id))

    # SV999 cùng class_id nhưng KHÔNG đăng ký học phần IOT101-N01
    outsider = Student(mssv="SV999", full_name="Ngoài Học Phần", email="sv999@test.edu.vn", class_id=cls.id)
    db.add(outsider)
    db.add(FaceProfile(student_id=999, image_reference="x", embedding=fake_emb)) if False else None
    db.commit()
    db.add(RfidCard(card_uid="ABCD0999", student_id=outsider.id))
    db.add(FaceProfile(student_id=outsider.id, image_reference="data/faces/SV999.jpg", embedding=fake_emb))
    db.commit()

    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as client:
            login = client.post("/api/v1/auth/login", json={"username": "gv_audit", "password": "admin123"})
            headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

            # Kịch bản 7: Không có buổi học nào đang mở -> SESSION_CLOSED
            r7 = client.post(
                "/api/v1/attendance/esp32/verify",
                data={"mssv": "SV001", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0001"},
                files={"image": ("face.jpg", io.BytesIO(b"bad"), "image/jpeg")},
            )
            assert r7.json()["result_code"] == "SESSION_CLOSED"

            # Mở 1 buổi học chính thức
            now = datetime.now()
            ses1 = AttendanceSession(
                session_code="SES_AUDIT_1",
                course_id=course.id,
                class_id=cls.id,
                subject_id=subj.id,
                lecturer_id=lecturer.id,
                device_id=dev_s3.id,
                start_time=now - timedelta(minutes=2),
                end_time=now + timedelta(hours=2),
                late_after_minutes=15,
                status="active",
            )
            db.add(ses1)
            db.commit()

            # Kịch bản 10: Ảnh JPEG hỏng -> INVALID_IMAGE
            r10 = client.post(
                "/api/v1/attendance/esp32/verify",
                data={"mssv": "SV001", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0001"},
                files={"image": ("face.jpg", io.BytesIO(b"corrupt_bytes"), "image/jpeg")},
            )
            assert r10.json()["result_code"] == "INVALID_IMAGE"

            dummy_vga = np.zeros((480, 640, 3), dtype=np.uint8)
            with patch("app.services.attendance_service.AttendanceService._decode_image_bytes", return_value=dummy_vga):
                # Kịch bản 2: Đúng thẻ nhưng sai khuôn mặt -> NO_MATCH
                with patch("app.ai.face_verifier.FaceVerifier.verify", return_value={"result_code": "NO_MATCH", "is_match": False, "score": 0.21, "failure_reason": "Mismatch"}):
                    r2 = client.post(
                        "/api/v1/attendance/esp32/verify",
                        data={"mssv": "SV001", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0001"},
                        files={"image": ("face.jpg", io.BytesIO(b"jpg"), "image/jpeg")},
                    )
                    assert r2.json()["success"] is False
                    assert r2.json()["result_code"] == "NO_MATCH"

                # Kịch bản 1: Đúng thẻ & đúng khuôn mặt (SV001, SV002, SV004 đúng giờ)
                with patch("app.ai.face_verifier.FaceVerifier.verify", return_value={"result_code": "MATCH", "is_match": True, "score": 0.81, "failure_reason": None}):
                    for mssv in ["SV001", "SV002", "SV004"]:
                        r1 = client.post(
                            "/api/v1/attendance/esp32/verify",
                            data={"mssv": mssv, "device_code": "DEV_ESP32_S3", "card_uid": f"ABCD{int(mssv[2:]):04X}"},
                            files={"image": ("face.jpg", io.BytesIO(b"jpg"), "image/jpeg")},
                        )
                        assert r1.json()["success"] is True

                    # Kịch bản 3: MSSV không tồn tại
                    r3 = client.post(
                        "/api/v1/attendance/esp32/verify",
                        data={"mssv": "KHONGTONTAI", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0001"},
                        files={"image": ("face.jpg", io.BytesIO(b"jpg"), "image/jpeg")},
                    )
                    assert r3.json()["result_code"] == "STUDENT_NOT_FOUND"

                    # Kịch bản 4: Sinh viên ngoài học phần (kể cả cùng class_id!) -> NOT_IN_CLASS
                    r4 = client.post(
                        "/api/v1/attendance/esp32/verify",
                        data={"mssv": "SV999", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0999"},
                        files={"image": ("face.jpg", io.BytesIO(b"jpg"), "image/jpeg")},
                    )
                    assert r4.json()["result_code"] == "NOT_IN_CLASS"

                    # Kịch bản 5: Điểm danh trùng SV001
                    r5 = client.post(
                        "/api/v1/attendance/esp32/verify",
                        data={"mssv": "SV001", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0001"},
                        files={"image": ("face.jpg", io.BytesIO(b"jpg"), "image/jpeg")},
                    )
                    assert r5.json()["result_code"] == "ALREADY_ATTENDED"

                    # Kịch bản 6: Điểm danh muộn SV005
                    ses1.start_time = now - timedelta(minutes=30)
                    db.commit()
                    r6 = client.post(
                        "/api/v1/attendance/esp32/verify",
                        data={"mssv": "SV005", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0005"},
                        files={"image": ("face.jpg", io.BytesIO(b"jpg"), "image/jpeg")},
                    )
                    assert r6.json()["success"] is True

            # Kịch bản 8: Nhiều buổi đang mở & thiết bị chưa gắn -> AMBIGUOUS_SESSION
            ses2 = AttendanceSession(
                session_code="SES_AUDIT_2",
                course_id=course.id,
                class_id=cls.id,
                subject_id=subj.id,
                lecturer_id=lecturer.id,
                start_time=now,
                end_time=now + timedelta(hours=2),
                status="active",
            )
            db.add(ses2)
            db.commit()
            r8 = client.post(
                "/api/v1/attendance/esp32/verify",
                data={"mssv": "SV003", "device_code": "DEV_ESP32_S3", "card_uid": "ABCD0003"},
                files={"image": ("face.jpg", io.BytesIO(b"jpg"), "image/jpeg")},
            )
            assert r8.json()["result_code"] == "AMBIGUOUS_SESSION"

            # Kịch bản 9: Đóng ses1 -> SV003 chuyển thành 'absent'
            client.patch(f"/api/v1/sessions/{ses1.id}/status", json={"status": "closed"}, headers=headers)
            roster = client.get(f"/api/v1/sessions/{ses1.id}/roster", headers=headers).json()
            assert roster["summary"]["on_time_count"] == 3
            assert roster["summary"]["late_count"] == 1
            assert roster["summary"]["absent_count"] == 1
    finally:
        app.dependency_overrides.clear()
        db.close()
        engine.dispose()
