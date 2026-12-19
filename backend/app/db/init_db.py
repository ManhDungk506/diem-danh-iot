import logging
from datetime import datetime, timedelta
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session
from app.db.base import Base
from app.db.database import engine, SessionLocal
from app.models.user import User
from app.models.class_model import ClassModel
from app.models.subject import Subject
from app.models.course import Course
from app.models.student import Student
from app.models.face_profile import FaceProfile
from app.models.face_reference_image import FaceReferenceImage
from app.models.enrollment import Enrollment
from app.models.attendance_session import AttendanceSession
from app.models.device import Device
from app.models.rfid_card import RfidCard
from app.models.card_issuance_job import CardIssuanceJob
from app.models.rfid_card_history import RfidCardHistory
from app.models.device_activity_log import DeviceActivityLog
from app.models.idempotency_record import ApiIdempotencyRecord
from app.core.config import settings
from app.core.security import get_password_hash, hash_device_key

logger = logging.getLogger(__name__)


def ensure_schema_columns(target_engine):
    """
    Bổ sung các cột mới vào database đã tồn tại (SQLite/MySQL) một cách an toàn
    mà không làm mất dữ liệu hiện có (ví dụ face_profiles, students...).
    """
    inspector = inspect(target_engine)
    existing_tables = set(inspector.get_table_names())

    migrations = [
        ("users", "student_id", "INTEGER"),
        ("api_idempotency_records", "request_fingerprint", "TEXT"),
        ("devices", "last_heartbeat_at", "DATETIME"),
        ("devices", "wifi_rssi", "INTEGER"),
        ("devices", "rfid_ok", "BOOLEAN"),
        ("devices", "camera_ok", "BOOLEAN"),
        ("devices", "tft_ok", "BOOLEAN"),
        ("subjects", "credits", "INTEGER"),
        ("subjects", "status", "VARCHAR(20) NOT NULL DEFAULT 'active'"),
        ("attendance_sessions", "roster_frozen", "BOOLEAN NOT NULL DEFAULT 0"),
        ("enrollments", "course_id", "INTEGER"),
        ("attendance_sessions", "course_id", "INTEGER"),
        ("attendance_sessions", "device_id", "INTEGER"),
        ("attendance_sessions", "late_after_minutes", "INTEGER DEFAULT 15 NOT NULL"),
        ("devices", "current_session_id", "INTEGER"),
        ("devices", "device_secret_hash", "VARCHAR(255)"),
        ("devices", "ip_address", "VARCHAR(64)"),
        ("devices", "firmware_version", "VARCHAR(32)"),
        ("devices", "current_mode", "VARCHAR(32)"),
        ("verification_logs", "transaction_id", "VARCHAR(64)"),
        ("verification_logs", "attempt_number", "INTEGER"),
        ("verification_logs", "capture_id", "VARCHAR(80)"),
        ("verification_logs", "analysis_json", "TEXT"),
    ]

    with target_engine.begin() as conn:
        for table_name, col_name, col_ddl in migrations:
            if table_name not in existing_tables:
                continue
            cols = {c["name"] for c in inspector.get_columns(table_name)}
            if col_name not in cols:
                logger.info(f"Migrating schema: adding column {table_name}.{col_name}")
                conn.execute(text(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_ddl}"))

        # Đảm bảo partial unique index trên SQLite để mỗi sinh viên chỉ có 1 thẻ active và mỗi thiết bị chỉ có 1 lệnh cấp thẻ mở
        if target_engine.dialect.name == "sqlite":
            if "enrollments" in existing_tables:
                migrate_enrollment_constraint(conn)
            if "rfid_cards" in existing_tables:
                conn.execute(text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_active_card_per_student "
                    "ON rfid_cards(student_id) WHERE status = 'active'"
                ))
            if "card_issuance_jobs" in existing_tables:
                conn.execute(text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_active_issuance_per_device "
                    "ON card_issuance_jobs(device_id) WHERE status IN ('pending', 'in_progress')"
                ))
                conn.execute(text(
                    "CREATE UNIQUE INDEX IF NOT EXISTS uq_active_issuance_uid "
                    "ON card_issuance_jobs(card_uid) WHERE card_uid IS NOT NULL AND status IN ('pending', 'in_progress')"
                ))


def migrate_enrollment_constraint(conn):
    from sqlalchemy import inspect

    constraints = inspect(conn).get_unique_constraints("enrollments")
    old_columns = {"student_id", "class_id", "subject_id"}
    if not any(set(item["column_names"]) == old_columns for item in constraints):
        return

    duplicates = conn.execute(text(
        "SELECT 1 FROM enrollments WHERE course_id IS NOT NULL "
        "GROUP BY student_id, course_id HAVING count(*) > 1 LIMIT 1"
    )).first()
    if duplicates:
        raise RuntimeError("Cần đối soát bản ghi đăng ký học phần trùng trước khi migration.")

    # SAVEPOINT bao cả DDL, ngay cả khi sqlite3 dùng chế độ giao dịch cũ.
    conn.execute(text("SAVEPOINT enrollment_v2"))
    try:
        conn.execute(text("""
            CREATE TABLE enrollments_v2 (
                id INTEGER PRIMARY KEY,
                student_id INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
                course_id INTEGER REFERENCES courses(id) ON DELETE CASCADE,
                class_id INTEGER REFERENCES classes(id) ON DELETE CASCADE,
                subject_id INTEGER REFERENCES subjects(id) ON DELETE CASCADE,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                CONSTRAINT uq_student_course_enrollment UNIQUE (student_id, course_id)
            )
        """))
        conn.execute(text("""
            INSERT INTO enrollments_v2 (id, student_id, course_id, class_id, subject_id, created_at)
            SELECT id, student_id, course_id, class_id, subject_id, created_at FROM enrollments
        """))
        conn.execute(text("DROP TABLE enrollments"))
        conn.execute(text("ALTER TABLE enrollments_v2 RENAME TO enrollments"))
        conn.execute(text("CREATE INDEX ix_enrollments_id ON enrollments(id)"))
    except Exception:
        conn.execute(text("ROLLBACK TO enrollment_v2"))
        raise
    finally:
        conn.execute(text("RELEASE enrollment_v2"))


def _ensure_courses_and_devices(db: Session):
    """Đảm bảo có lớp học phần (courses) và thiết bị DEV_ESP32_S3 mặc định."""
    # 1. Đảm bảo thiết bị DEV_ESP32_S3 tồn tại
    esp32_s3 = db.query(Device).filter(Device.device_code == "DEV_ESP32_S3").first()
    if not esp32_s3:
        esp32_s3 = Device(
            device_code="DEV_ESP32_S3",
            device_name="Trạm điểm danh ESP32-S3-N16R8 (RC522 + OV3660)",
            device_type="esp32_hardware",
            status="offline",
        )
        db.add(esp32_s3)
        db.commit()
        db.refresh(esp32_s3)

    # 2. Đảm bảo có ít nhất 1 course cho môn IOT101 nếu chưa có
    if db.query(Course).count() == 0:
        subj_1 = db.query(Subject).filter(Subject.subject_code == "IOT101").first()
        subj_2 = db.query(Subject).filter(Subject.subject_code == "AI202").first()
        class_1 = db.query(ClassModel).filter(ClassModel.class_code == "D21_CNTT01").first()
        lecturer = db.query(User).filter(User.role == "lecturer").first() or db.query(User).first()

        if subj_1 and lecturer:
            course_iot = Course(
                course_code="IOT101-N01",
                course_name="Lập trình IoT và Hệ thống nhúng - Nhóm 01",
                subject_id=subj_1.id,
                class_id=class_1.id if class_1 else None,
                lecturer_id=lecturer.id,
                semester="HK1 2026-2027",
                status="active",
            )
            db.add(course_iot)
            db.commit()
            db.refresh(course_iot)

            # Liên kết các enrollment & session của IOT101 vào course_iot
            for enr in db.query(Enrollment).filter(Enrollment.subject_id == subj_1.id, Enrollment.course_id.is_(None)).all():
                enr.course_id = course_iot.id
            for ses in db.query(AttendanceSession).filter(AttendanceSession.subject_id == subj_1.id, AttendanceSession.course_id.is_(None)).all():
                ses.course_id = course_iot.id
                if not ses.device_id:
                    ses.device_id = esp32_s3.id
            db.commit()

            # Gắn buổi học đang active cho DEV_ESP32_S3 nếu chưa gán
            active_ses = db.query(AttendanceSession).filter(AttendanceSession.status == "active").first()
            if active_ses and esp32_s3.current_session_id is None:
                esp32_s3.current_session_id = active_ses.id
                db.commit()

        if subj_2 and lecturer:
            course_ai = Course(
                course_code="AI202-N01",
                course_name="Thị giác máy tính và AI - Nhóm 01",
                subject_id=subj_2.id,
                class_id=class_1.id if class_1 else None,
                lecturer_id=lecturer.id,
                semester="HK1 2026-2027",
                status="active",
            )
            db.add(course_ai)
            db.commit()


def init_db(db: Session = None, *, seed_demo: bool = False):
    """Khởi tạo cấu trúc bảng, migrate cột thiếu và nạp dữ liệu demo ban đầu nếu rỗng."""
    Base.metadata.create_all(bind=engine)
    ensure_schema_columns(engine)

    if not seed_demo:
        return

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

            # 4. Courses (Lớp học phần)
            course_iot = Course(
                course_code="IOT101-N01",
                course_name="Lập trình IoT và Hệ thống nhúng - Nhóm 01",
                subject_id=subj_1.id,
                class_id=class_1.id,
                lecturer_id=lecturer_1.id,
                semester="HK1 2026-2027",
                status="active",
            )
            course_ai = Course(
                course_code="AI202-N01",
                course_name="Thị giác máy tính và AI - Nhóm 01",
                subject_id=subj_2.id,
                class_id=class_1.id,
                lecturer_id=lecturer_2.id,
                semester="HK1 2026-2027",
                status="active",
            )
            db.add_all([course_iot, course_ai])
            db.commit()

            # 5. Students (5 sinh viên demo)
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

            # 6. Enrollments (5 sinh viên đăng ký học phần IOT101-N01)
            for s in student_objs:
                db.add(Enrollment(student_id=s.id, course_id=course_iot.id, class_id=s.class_id, subject_id=subj_1.id))
            db.commit()

            # 7. Devices (Thiết bị phần cứng ESP32-S3 thật)
            dev_s3 = Device(device_code="DEV_ESP32_S3", device_name="Trạm điểm danh ESP32-S3-N16R8", device_type="esp32_hardware", status="offline")
            db.add(dev_s3)
            db.commit()

            # 8. Sessions: Tạo 1 buổi học đang ACTIVE hôm nay
            now = datetime.now()
            session_active = AttendanceSession(
                session_code="SES_IOT101_ACTIVE",
                course_id=course_iot.id,
                class_id=class_1.id,
                subject_id=subj_1.id,
                lecturer_id=lecturer_1.id,
                device_id=dev_s3.id,
                start_time=now - timedelta(minutes=5),
                end_time=now + timedelta(hours=4),
                late_after_minutes=15,
                status="active"
            )
            session_closed = AttendanceSession(
                session_code="SES_AI202_CLOSED",
                course_id=course_ai.id,
                class_id=class_1.id,
                subject_id=subj_2.id,
                lecturer_id=lecturer_2.id,
                start_time=now - timedelta(days=1, hours=4),
                end_time=now - timedelta(days=1),
                late_after_minutes=15,
                status="closed"
            )
            db.add_all([session_active, session_closed])
            db.commit()

            dev_s3.current_session_id = session_active.id
            db.commit()

            logger.info("Initial seed data created successfully.")
        else:
            _ensure_courses_and_devices(db)
    except Exception as e:
        logger.error(f"Error during init_db: {e}")
        db.rollback()
        raise
    finally:
        if close_db:
            db.close()

if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("--seed-demo", action="store_true")
    parser.add_argument("--create-admin", metavar="USERNAME")
    args = parser.parse_args()
    init_db(seed_demo=args.seed_demo)
    if args.create_admin:
        from getpass import getpass
        email = input("Email: ").strip()
        name = input("Họ tên: ").strip()
        password = getpass("Mật khẩu: ")
        if not 8 <= len(password.encode("utf-8")) <= 72 or not name or not email:
            parser.error("Cần nhập email, họ tên và mật khẩu dài 8 đến 72 byte.")
        with SessionLocal() as db:
            db.add(User(username=args.create_admin, email=email, full_name=name, role="admin",
                        password_hash=get_password_hash(password)))
            db.commit()
