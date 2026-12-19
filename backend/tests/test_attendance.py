import pytest
from datetime import timedelta
from app.services.session_service import local_now
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.models.student import Student
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.attendance_session import AttendanceSession
from app.models.attendance import AttendanceRecord
from app.services.attendance_service import AttendanceService
from app.device.lcd_simulator import LCDSimulator

@pytest.fixture
def memory_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = Session()
    
    # Tạo dữ liệu cơ bản
    cls = ClassModel(class_code="TEST_CLASS", class_name="Lớp Test", academic_year="2026")
    sub = Subject(subject_code="TEST_SUBJ", subject_name="Môn Test")
    db.add_all([cls, sub])
    db.commit()
    
    st = Student(mssv="22100001", full_name="Lê Văn Test", email="test1@test.com", class_id=cls.id, status="active")
    db.add(st)
    db.commit()
    
    now = local_now()
    session = AttendanceSession(
        session_code="SES_TEST_ACTIVE",
        class_id=cls.id,
        subject_id=sub.id,
        lecturer_id=1,
        start_time=now - timedelta(minutes=5),
        end_time=now + timedelta(hours=2),
        status="active"
    )
    db.add(session)
    db.commit()
    
    yield db, st, session
    db.close()

def test_qr_validation_success(memory_db):
    db, st, session = memory_db
    service = AttendanceService(db)
    
    res = service.validate_qr_for_session("22100001", session.id)
    assert res["is_valid"] is True
    assert res["student_name"] == "Lê Văn Test"
    assert res["is_already_attended"] is False

def test_qr_validation_nonexistent_student(memory_db):
    db, _, session = memory_db
    service = AttendanceService(db)
    
    res = service.validate_qr_for_session("99999999", session.id)
    assert res["is_valid"] is False
    assert "Không tìm thấy" in res["message"]

def test_lcd_simulator_states():
    # Trường hợp thành công
    state_ok = LCDSimulator.render_state("22123456", "Nguyễn Văn A", "MATCH")
    assert state_ok.led_color == "green"
    assert state_ok.buzzer_action == "short_beep"
    assert "OK" in state_ok.lcd_line1

    # Trường hợp thất bại
    state_fail = LCDSimulator.render_state("22123456", "Nguyễn Văn A", "NO_MATCH", "Không khớp")
    assert state_fail.led_color == "red"
    assert state_fail.buzzer_action == "error_beep"
    assert "THAT BAI" in state_fail.lcd_line1
