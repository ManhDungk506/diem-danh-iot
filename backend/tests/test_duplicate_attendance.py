import pytest
from datetime import datetime
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.exc import IntegrityError

from app.db.base import Base
from app.models.student import Student
from app.models.attendance_session import AttendanceSession
from app.models.attendance import AttendanceRecord

@pytest.fixture
def test_db_session():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()
    
    st = Student(mssv="22100002", full_name="Trần Thị B", email="b@test.com", status="active")
    ses = AttendanceSession(
        session_code="SES_DUP_TEST",
        subject_id=1,
        lecturer_id=1,
        start_time=datetime.now(),
        end_time=datetime.now(),
        status="active"
    )
    db.add_all([st, ses])
    db.commit()
    
    yield db, st, ses
    db.close()

def test_prevent_duplicate_attendance_at_db_level(test_db_session):
    db, st, ses = test_db_session
    
    # Bản ghi điểm danh thứ nhất: Thành công
    rec1 = AttendanceRecord(
        session_id=ses.id,
        student_id=st.id,
        attendance_time=datetime.now(),
        status="present",
        verification_method="TEST"
    )
    db.add(rec1)
    db.commit()
    
    # Bản ghi điểm danh thứ hai cho cùng 1 sinh viên trong cùng 1 buổi học
    rec2 = AttendanceRecord(
        session_id=ses.id,
        student_id=st.id,
        attendance_time=datetime.now(),
        status="present",
        verification_method="TEST"
    )
    db.add(rec2)
    
    # Ràng buộc UNIQUE (session_id, student_id) PHẢI ném ngoại lệ IntegrityError
    with pytest.raises(IntegrityError):
        db.commit()
    db.rollback()
