-- ==============================================================================
-- DATABASE SCHEMA: HỆ THỐNG ĐIỂM DANH VÀ QUẢN LÝ SINH VIÊN BẰNG RFID/QR & AI
-- Phiên bản MySQL: 8.0+
-- Bảng mã: utf8mb4 / utf8mb4_unicode_ci
-- Engine: InnoDB (Hỗ trợ ACID Transaction & Foreign Keys)
-- ==============================================================================

CREATE DATABASE IF NOT EXISTS attendance_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE attendance_db;

-- 1. BẢNG USERS (Quản trị viên, Giảng viên & Sinh viên)
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    role ENUM('admin', 'lecturer', 'student') NOT NULL DEFAULT 'lecturer',
    student_id INT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_username (username),
    INDEX idx_user_role (role)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 2. BẢNG CLASSES (Lớp sinh hoạt / Niên khóa)
CREATE TABLE IF NOT EXISTS classes (
    id INT AUTO_INCREMENT PRIMARY KEY,
    class_code VARCHAR(30) NOT NULL UNIQUE,
    class_name VARCHAR(100) NOT NULL,
    academic_year VARCHAR(20) NOT NULL,
    status ENUM('active', 'inactive') NOT NULL DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_class_code (class_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 3. BẢNG SUBJECTS (Môn học)
CREATE TABLE IF NOT EXISTS subjects (
    id INT AUTO_INCREMENT PRIMARY KEY,
    subject_code VARCHAR(30) NOT NULL UNIQUE,
    subject_name VARCHAR(150) NOT NULL,
    description TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_subject_code (subject_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. BẢNG COURSES (Lớp học phần: Môn học + Lớp + Giảng viên phụ trách)
CREATE TABLE IF NOT EXISTS courses (
    id INT AUTO_INCREMENT PRIMARY KEY,
    course_code VARCHAR(40) NOT NULL UNIQUE,
    course_name VARCHAR(150) NOT NULL,
    subject_id INT NOT NULL,
    class_id INT NULL,
    lecturer_id INT NOT NULL,
    semester VARCHAR(30) NOT NULL DEFAULT 'HK1 2026-2027',
    status ENUM('active', 'inactive') NOT NULL DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE SET NULL,
    FOREIGN KEY (lecturer_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_course_code (course_code),
    INDEX idx_course_subject (subject_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. BẢNG STUDENTS (Hồ sơ Sinh viên)
CREATE TABLE IF NOT EXISTS students (
    id INT AUTO_INCREMENT PRIMARY KEY,
    mssv VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    class_id INT,
    status ENUM('active', 'suspended', 'graduated') NOT NULL DEFAULT 'active',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE SET NULL,
    INDEX idx_student_mssv (mssv),
    INDEX idx_student_class (class_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 6. BẢNG FACE_PROFILES (Hồ sơ khuôn mặt tham chiếu AI)
CREATE TABLE IF NOT EXISTS face_profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL UNIQUE,
    image_reference VARCHAR(255) NOT NULL,
    embedding LONGTEXT NOT NULL,
    model_name VARCHAR(50) NOT NULL DEFAULT 'SFace',
    model_version VARCHAR(30) NOT NULL DEFAULT '2021dec',
    registration_status ENUM('active', 'pending', 'inactive') NOT NULL DEFAULT 'active',
    registered_by INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (registered_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_face_student (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. BẢNG ENROLLMENTS (Sinh viên đăng ký lớp học phần)
CREATE TABLE IF NOT EXISTS enrollments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    course_id INT NULL,
    class_id INT NULL,
    subject_id INT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE CASCADE,
    FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    UNIQUE KEY uq_student_enrollment (student_id, class_id, subject_id),
    INDEX idx_enrollment_student (student_id),
    INDEX idx_enrollment_course (course_id),
    INDEX idx_enrollment_subject (subject_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. BẢNG DEVICES (Thiết bị IoT / ESP32-S3 / Máy trạm điểm danh)
CREATE TABLE IF NOT EXISTS devices (
    id INT AUTO_INCREMENT PRIMARY KEY,
    device_code VARCHAR(50) NOT NULL UNIQUE,
    device_name VARCHAR(100) NOT NULL,
    device_type VARCHAR(50) NOT NULL DEFAULT 'simulated_webcam',
    status ENUM('online', 'offline', 'disabled') NOT NULL DEFAULT 'online',
    current_session_id INT NULL,
    device_secret_hash VARCHAR(255) NULL,
    ip_address VARCHAR(64) NULL,
    firmware_version VARCHAR(32) NULL,
    current_mode VARCHAR(32) NULL,
    last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_device_code (device_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. BẢNG ATTENDANCE_SESSIONS (Buổi học / Buổi điểm danh)
CREATE TABLE IF NOT EXISTS attendance_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_code VARCHAR(50) NOT NULL UNIQUE,
    course_id INT NULL,
    class_id INT NULL,
    subject_id INT NOT NULL,
    lecturer_id INT NOT NULL,
    device_id INT NULL,
    start_time DATETIME NOT NULL,
    end_time DATETIME NOT NULL,
    late_after_minutes INT NOT NULL DEFAULT 15,
    status ENUM('pending', 'active', 'closed') NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (course_id) REFERENCES courses(id) ON DELETE SET NULL,
    FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE SET NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (lecturer_id) REFERENCES users(id) ON DELETE CASCADE,
    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE SET NULL,
    INDEX idx_session_status (status),
    INDEX idx_session_course (course_id),
    INDEX idx_session_times (start_time, end_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. BẢNG ATTENDANCE_RECORDS (Bản ghi điểm danh - Ràng buộc UNIQUE chống trùng)
CREATE TABLE IF NOT EXISTS attendance_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    student_id INT NOT NULL,
    attendance_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status ENUM('present', 'late', 'excused') NOT NULL DEFAULT 'present',
    verification_method VARCHAR(50) NOT NULL DEFAULT 'RFID_AND_FACE_AI',
    verification_score FLOAT,
    device_id INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES attendance_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE SET NULL,
    UNIQUE KEY uq_session_student (session_id, student_id),
    INDEX idx_attendance_session (session_id),
    INDEX idx_attendance_student (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 11. BẢNG VERIFICATION_LOGS (Nhật ký mọi lượt quét & xác minh AI)
CREATE TABLE IF NOT EXISTS verification_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT,
    student_id INT,
    device_id INT,
    request_id VARCHAR(64) NOT NULL,
    result_code VARCHAR(30) NOT NULL,
    verification_score FLOAT,
    processing_time_ms FLOAT,
    failure_reason VARCHAR(255),
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES attendance_sessions(id) ON DELETE SET NULL,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE SET NULL,
    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE SET NULL,
    INDEX idx_log_request (request_id),
    INDEX idx_log_session (session_id),
    INDEX idx_log_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 12. BẢNG RFID_CARDS (Thẻ RFID MIFARE Classic 1K liên kết sinh viên)
CREATE TABLE IF NOT EXISTS rfid_cards (
    id INT AUTO_INCREMENT PRIMARY KEY,
    card_uid VARCHAR(32) NOT NULL UNIQUE,
    student_id INT NOT NULL,
    status ENUM('active', 'locked', 'revoked', 'lost') NOT NULL DEFAULT 'active',
    issued_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    issued_by INT NULL,
    locked_reason TEXT NULL,
    revoked_reason TEXT NULL,
    revoked_at DATETIME NULL,
    last_used_at DATETIME NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (issued_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_card_uid (card_uid),
    INDEX idx_card_student (student_id),
    INDEX idx_card_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 13. BẢNG CARD_ISSUANCE_JOBS (Hàng đợi lệnh cấp/cấp lại thẻ từ Dashboard sang ESP32)
CREATE TABLE IF NOT EXISTS card_issuance_jobs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    job_code VARCHAR(64) NOT NULL UNIQUE,
    student_id INT NOT NULL,
    device_id INT NOT NULL,
    requested_by INT NULL,
    action_type ENUM('issue_new', 'reissue') NOT NULL DEFAULT 'issue_new',
    target_mssv VARCHAR(32) NOT NULL,
    card_uid VARCHAR(32) NULL,
    status ENUM('pending', 'in_progress', 'completed', 'failed', 'cancelled', 'expired') NOT NULL DEFAULT 'pending',
    failure_code VARCHAR(50) NULL,
    failure_reason TEXT NULL,
    expires_at DATETIME NOT NULL,
    completed_at DATETIME NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE CASCADE,
    FOREIGN KEY (requested_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_job_code (job_code),
    INDEX idx_job_device_status (device_id, status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 14. BẢNG RFID_CARD_HISTORY (Lịch sử cấp, khóa, mở khóa, thu hồi, từ chối quẹt thẻ)
CREATE TABLE IF NOT EXISTS rfid_card_history (
    id INT AUTO_INCREMENT PRIMARY KEY,
    card_id INT NULL,
    card_uid VARCHAR(32) NULL,
    student_id INT NULL,
    device_id INT NULL,
    job_id INT NULL,
    action VARCHAR(30) NOT NULL,
    performed_by INT NULL,
    details TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (card_id) REFERENCES rfid_cards(id) ON DELETE SET NULL,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE SET NULL,
    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE SET NULL,
    FOREIGN KEY (job_id) REFERENCES card_issuance_jobs(id) ON DELETE SET NULL,
    FOREIGN KEY (performed_by) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_history_uid (card_uid),
    INDEX idx_history_student (student_id),
    INDEX idx_history_action (action)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 15. BẢNG DEVICE_ACTIVITY_LOGS (Nhật ký hoạt động và lỗi thiết bị ESP32)
CREATE TABLE IF NOT EXISTS device_activity_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    device_id INT NULL,
    device_code VARCHAR(50) NOT NULL,
    event_type VARCHAR(50) NOT NULL,
    severity ENUM('info', 'warning', 'error') NOT NULL DEFAULT 'info',
    message TEXT NOT NULL,
    metadata_json TEXT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE CASCADE,
    INDEX idx_devlog_code (device_code),
    INDEX idx_devlog_severity (severity)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 16. BẢNG API_IDEMPOTENCY_RECORDS (Chống xử lý trùng khi ESP32 gửi lại request sau timeout)
CREATE TABLE IF NOT EXISTS api_idempotency_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    request_id VARCHAR(80) NOT NULL,
    endpoint VARCHAR(100) NOT NULL,
    device_code VARCHAR(50) NULL,
    http_status INT NOT NULL DEFAULT 200,
    response_json LONGTEXT NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    expires_at DATETIME NULL,
    UNIQUE KEY uq_idempotency_request_endpoint (request_id, endpoint),
    INDEX idx_idemp_request (request_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
