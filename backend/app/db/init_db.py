import logging
from datetime import timedelta
from sqlalchemy import inspect, text
from app.services.session_service import local_now
from sqlalchemy.orm import Session
from app.db.base import Base
from app.db.database import engine, SessionLocal
from app.models.user import User
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.student import Student
from app.models.enrollment import Enrollment
from app.models.attendance_session import AttendanceSession
from app.models.device import Device
from app.core.security import get_password_hash

logger = logging.getLogger(__name__)

def upgrade_schema(bind):
    """Bổ sung các cột mới cho CSDL SQLite/MySQL hiện có."""
    with bind.begin() as connection:
        inspector = inspect(connection)
        if inspector.has_table("subjects") and "is_archived" not in {c["name"] for c in inspector.get_columns("subjects")}:
            connection.execute(text("ALTER TABLE subjects ADD COLUMN is_archived BOOLEAN NOT NULL DEFAULT 0"))
        if "card_uid" not in {c["name"] for c in inspector.get_columns("students")}:
            connection.execute(text("ALTER TABLE students ADD COLUMN card_uid VARCHAR(20)"))
            connection.execute(text("CREATE UNIQUE INDEX uq_students_card_uid ON students (card_uid)"))
        if "schedule_id" not in {c["name"] for c in inspector.get_columns("attendance_sessions")}:
            connection.execute(text("ALTER TABLE attendance_sessions ADD COLUMN schedule_id INTEGER "
                                    "REFERENCES course_schedules(id)"))
            connection.execute(text("CREATE INDEX ix_attendance_sessions_schedule_id "
                                    "ON attendance_sessions (schedule_id)"))
        if "attendance_photo" not in {c["name"] for c in inspector.get_columns("attendance_records")}:
            photo_type = "MEDIUMBLOB" if connection.dialect.name == "mysql" else "BLOB"
            connection.execute(text(f"ALTER TABLE attendance_records ADD COLUMN attendance_photo {photo_type}"))


def init_db(db: Session = None):
    """Khởi tạo cấu trúc bảng và nạp dữ liệu demo ban đầu nếu rỗng."""
    Base.metadata.create_all(bind=engine)
    upgrade_schema(engine)
    
    close_db = False
    if db is None:
        db = SessionLocal()
        close_db = True
        
    try:
        # Kiểm tra xem đã có admin user chưa
        admin = db.query(User).filter(User.username == "admin").first()
        if not admin:
            logger.info("Database is empty. Seeding initial demo data...")
            default_pwd = get_password_hash("admin123")
            
            # 1. Users
            admin_user = User(
                username="admin",
                password_hash=default_pwd,
                full_name="Quản trị viên Hệ thống",
                email="admin@university.edu.vn",
                role="admin",
                is_active=True
            )
            lecturer_1 = User(
                username="gv_nguyenvanan",
                password_hash=default_pwd,
                full_name="TS. Nguyễn Văn An",
                email="an.nv@university.edu.vn",
                role="lecturer",
                is_active=True
            )
            lecturer_2 = User(
                username="gv_tranthibinh",
                password_hash=default_pwd,
                full_name="ThS. Trần Thị Bình",
                email="binh.tt@university.edu.vn",
                role="lecturer",
                is_active=True
            )
            db.add_all([admin_user, lecturer_1, lecturer_2])
            db.commit()
            
            # 2. Classes
            class_1 = ClassModel(class_code="D21_CNTT01", class_name="Công nghệ thông tin 01 - K21", academic_year="2021-2025")
            class_2 = ClassModel(class_code="D21_DTVT01", class_name="Điện tử viễn thông 01 - K21", academic_year="2021-2025")
            class_3 = ClassModel(class_code="D22_IOT01", class_name="Kỹ thuật IoT 01 - K22", academic_year="2022-2026")
            db.add_all([class_1, class_2, class_3])
            db.commit()
            
            # 3. Subjects
            subj_1 = Subject(subject_code="IOT101", subject_name="Lập trình IoT và Hệ thống nhúng", description="Hệ thống vi điều khiển ESP32 và cảm biến")
            subj_2 = Subject(subject_code="AI202", subject_name="Thị giác máy tính và AI", description="Mô hình xác minh khuôn mặt và xử lý ảnh")
            subj_3 = Subject(subject_code="CS303", subject_name="Hệ quản trị CSDL phân tán", description="Thiết kế và tối ưu cơ sở dữ liệu")
            db.add_all([subj_1, subj_2, subj_3])
            db.commit()
            
            # 4. Students
            students_data = [
                ("22123456", "Nguyễn Hoàng Long", "long.nh22123456@st.university.edu.vn", class_1.id),
                ("22123457", "Lê Thị Mai Anh", "anh.ltm22123457@st.university.edu.vn", class_1.id),
                ("22123458", "Trần Đình Trọng", "trong.td22123458@st.university.edu.vn", class_1.id),
                ("22123459", "Phạm Minh Đức", "duc.pm22123459@st.university.edu.vn", class_3.id),
                ("22123460", "Vũ Quỳnh Nga", "nga.vq22123460@st.university.edu.vn", class_3.id),
            ]
            student_objs = []
            for mssv, name, email, c_id in students_data:
                s = Student(mssv=mssv, full_name=name, email=email, class_id=c_id, status="active")
                student_objs.append(s)
            db.add_all(student_objs)
            db.commit()
            
            # 5. Enrollments
            for s in student_objs:
                db.add(Enrollment(student_id=s.id, class_id=s.class_id, subject_id=subj_1.id))
            db.commit()
            
            # 6. Devices
            dev1 = Device(device_code="DEV_WEBCAM_01", device_name="Laptop Webcam Station 01", device_type="simulated_webcam", status="online")
            dev2 = Device(device_code="DEV_ESP32_LAB302", device_name="ESP32 Attendance Hardware", device_type="esp32_hardware", status="offline")
            db.add_all([dev1, dev2])
            db.commit()
            
            # 7. Sessions: Tạo 1 buổi học đang ACTIVE hôm nay để sẵn sàng test điểm danh
            now = local_now()
            session_active = AttendanceSession(
                session_code="SES_IOT101_ACTIVE",
                class_id=class_1.id,
                subject_id=subj_1.id,
                lecturer_id=lecturer_1.id,
                start_time=now - timedelta(minutes=5),
                end_time=now + timedelta(hours=6),
                status="active"
            )
            session_closed = AttendanceSession(
                session_code="SES_AI202_CLOSED",
                class_id=class_1.id,
                subject_id=subj_2.id,
                lecturer_id=lecturer_2.id,
                start_time=now - timedelta(days=1, hours=4),
                end_time=now - timedelta(days=1),
                status="closed"
            )
            db.add_all([session_active, session_closed])
            db.commit()
            
            logger.info("Initial seed data created successfully.")
    except Exception as e:
        logger.error(f"Error during init_db: {e}")
        db.rollback()
    finally:
        if close_db:
            db.close()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()
