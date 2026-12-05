import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.db.base import Base
from app.models.student import Student
from app.schemas.student import StudentCreate
from app.services.student_service import StudentService
from app.core.exceptions import AttendanceException

@pytest.fixture
def test_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    db = TestingSession()
    yield db
    db.close()

def test_create_and_query_student(test_db):
    service = StudentService(test_db)
    student_in = StudentCreate(
        mssv="22199999",
        full_name="Nguyễn Văn Thử Nghiệm",
        email="test@st.university.edu.vn",
        status="active"
    )
    created = service.create_student(student_in)
    assert created.id is not None
    assert created.mssv == "22199999"
    
    found = service.get_student_by_mssv("22199999")
    assert found is not None
    assert found.full_name == "Nguyễn Văn Thử Nghiệm"

def test_duplicate_mssv_rejection(test_db):
    service = StudentService(test_db)
    student_in = StudentCreate(
        mssv="22188888",
        full_name="Sinh viên A",
        email="a@st.university.edu.vn",
        status="active"
    )
    service.create_student(student_in)
    
    # Thử tạo sinh viên thứ hai trùng MSSV
    student_in_dup = StudentCreate(
        mssv="22188888",
        full_name="Sinh viên B",
        email="b@st.university.edu.vn",
        status="active"
    )
    with pytest.raises(AttendanceException) as exc_info:
        service.create_student(student_in_dup)
    assert exc_info.value.status_code == 400
    assert "tồn tại" in str(exc_info.value.detail)
