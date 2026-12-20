-- ==============================================================================
-- DATABASE SCHEMA: HỆ THỐNG ĐIỂM DANH VÀ QUẢN LÝ SINH VIÊN BẰNG QR & AI
-- Phiên bản MySQL: 8.0+
-- Bảng mã: utf8mb4 / utf8mb4_unicode_ci
-- Engine: InnoDB (Hỗ trợ ACID Transaction & Foreign Keys)
-- ==============================================================================

CREATE DATABASE IF NOT EXISTS attendance_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE attendance_db;

-- 1. BẢNG USERS (Quản trị viên & Giảng viên)
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(50) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    role ENUM('admin', 'lecturer') NOT NULL DEFAULT 'lecturer',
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

-- 3. BẢNG SUBJECTS (Môn học / Học phần)
CREATE TABLE IF NOT EXISTS subjects (
    id INT AUTO_INCREMENT PRIMARY KEY,
    subject_code VARCHAR(30) NOT NULL UNIQUE,
    subject_name VARCHAR(150) NOT NULL,
    description TEXT,
    is_archived BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_subject_code (subject_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 4. BẢNG STUDENTS (Hồ sơ Sinh viên)
CREATE TABLE IF NOT EXISTS students (
    id INT AUTO_INCREMENT PRIMARY KEY,
    mssv VARCHAR(30) NOT NULL UNIQUE,
    card_uid VARCHAR(20) UNIQUE,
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

CREATE TABLE IF NOT EXISTS card_issues (
    reader VARCHAR(50) PRIMARY KEY,
    request_id VARCHAR(32) NOT NULL UNIQUE,
    student_id INT NOT NULL,
    mssv VARCHAR(30) NOT NULL,
    status VARCHAR(16) NOT NULL,
    expires_at DATETIME NOT NULL,
    card_uid VARCHAR(20),
    message VARCHAR(255),
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 5. BẢNG FACE_PROFILES (Hồ sơ khuôn mặt tham chiếu AI)
CREATE TABLE IF NOT EXISTS face_profiles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    image_reference VARCHAR(255) NOT NULL,
    embedding LONGTEXT NOT NULL, -- Chuỗi JSON hoặc vector float 128 chiều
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

-- 6. BẢNG ENROLLMENTS (Sinh viên đăng ký lớp học phần / môn học)
CREATE TABLE IF NOT EXISTS enrollments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NOT NULL,
    class_id INT,
    subject_id INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE CASCADE,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    UNIQUE KEY uq_student_enrollment (student_id, class_id, subject_id),
    INDEX idx_enrollment_student (student_id),
    INDEX idx_enrollment_subject (subject_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS course_schedules (
    id INT AUTO_INCREMENT PRIMARY KEY,
    semester VARCHAR(10) NOT NULL,
    subject_id INT NOT NULL,
    class_id INT NOT NULL,
    lecturer_id INT NOT NULL,
    first_week DATE NOT NULL,
    last_week DATE NOT NULL,
    weekday INT NOT NULL,
    start_at TIME NOT NULL,
    end_at TIME NOT NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id),
    FOREIGN KEY (class_id) REFERENCES classes(id),
    FOREIGN KEY (lecturer_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 7. BẢNG ATTENDANCE_SESSIONS (Buổi học / Buổi điểm danh)
CREATE TABLE IF NOT EXISTS attendance_sessions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_code VARCHAR(50) NOT NULL UNIQUE,
    schedule_id INT,
    FOREIGN KEY (schedule_id) REFERENCES course_schedules(id),
    class_id INT,
    subject_id INT NOT NULL,
    lecturer_id INT NOT NULL,
    start_time DATETIME NOT NULL,
    end_time DATETIME NOT NULL,
    status ENUM('pending', 'active', 'closed') NOT NULL DEFAULT 'pending',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (class_id) REFERENCES classes(id) ON DELETE SET NULL,
    FOREIGN KEY (subject_id) REFERENCES subjects(id) ON DELETE CASCADE,
    FOREIGN KEY (lecturer_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_session_status (status),
    INDEX idx_session_times (start_time, end_time)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 8. BẢNG DEVICES (Thiết bị IoT / Máy trạm điểm danh)
CREATE TABLE IF NOT EXISTS devices (
    id INT AUTO_INCREMENT PRIMARY KEY,
    device_code VARCHAR(50) NOT NULL UNIQUE,
    device_name VARCHAR(100) NOT NULL,
    device_type VARCHAR(50) NOT NULL DEFAULT 'simulated_webcam',
    status ENUM('online', 'offline', 'disabled') NOT NULL DEFAULT 'online',
    last_seen_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_device_code (device_code)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 9. BẢNG ATTENDANCE_RECORDS (Bản ghi điểm danh - Ràng buộc UNIQUE chống trùng)
CREATE TABLE IF NOT EXISTS attendance_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT NOT NULL,
    student_id INT NOT NULL,
    attendance_time DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    status ENUM('present', 'late', 'excused') NOT NULL DEFAULT 'present',
    attendance_photo MEDIUMBLOB NULL,
    verification_method VARCHAR(50) NOT NULL DEFAULT 'QR_AND_FACE_AI',
    verification_score FLOAT,
    device_id INT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (session_id) REFERENCES attendance_sessions(id) ON DELETE CASCADE,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE,
    FOREIGN KEY (device_id) REFERENCES devices(id) ON DELETE SET NULL,
    -- RÀNG BUỘC CỐT LÕI: 1 sinh viên chỉ được ghi nhận 1 lần duy nhất trong 1 buổi học
    UNIQUE KEY uq_session_student (session_id, student_id),
    INDEX idx_attendance_session (session_id),
    INDEX idx_attendance_student (student_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS camera_tests (
    reader VARCHAR(64) PRIMARY KEY,
    test_id VARCHAR(32) NOT NULL,
    expires_at DATETIME NOT NULL,
    last_ping DATETIME NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS camera_test_photos (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id INT NULL,
    captured_at DATETIME NOT NULL,
    sharpness FLOAT NOT NULL,
    brightness FLOAT NOT NULL,
    photo MEDIUMBLOB NOT NULL,
    FOREIGN KEY (student_id) REFERENCES students(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- 10. BẢNG VERIFICATION_LOGS (Nhật ký mọi lượt quét & xác minh AI)
CREATE TABLE IF NOT EXISTS verification_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    session_id INT,
    student_id INT,
    device_id INT,
    request_id VARCHAR(64) NOT NULL,
    result_code VARCHAR(30) NOT NULL, -- MATCH, NO_MATCH, UNCERTAIN, NO_FACE, MULTIPLE_FACES, LOW_QUALITY, ALREADY_ATTENDED, INVALID_QR, NOT_IN_CLASS, SESSION_CLOSED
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
