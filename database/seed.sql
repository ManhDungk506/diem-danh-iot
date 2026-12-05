-- ==============================================================================
-- SEED DATA: DỮ LIỆU DEMO KIỂM THỬ HỆ THỐNG ĐIỂM DANH
-- Chú ý: Toàn bộ dữ liệu dưới đây là dữ liệu giả định phục vụ kiểm thử (TEST DATA)
-- ==============================================================================

USE attendance_db;

-- 1. TÀI KHOẢN QUẢN TRỊ VIÊN & GIẢNG VIÊN (Mật khẩu mặc định: admin123)
INSERT INTO users (id, username, password_hash, full_name, email, role, is_active) VALUES
(1, 'admin', '$2b$12$.IfhfbWqilpjGgB4KndDVO4kbMDVhhRLhCLsbr8DWXK5cB7q2ZD3e', 'Quản trị viên Hệ thống', 'admin@university.edu.vn', 'admin', TRUE),
(2, 'gv_nguyenvanan', '$2b$12$.IfhfbWqilpjGgB4KndDVO4kbMDVhhRLhCLsbr8DWXK5cB7q2ZD3e', 'TS. Nguyễn Văn An', 'an.nv@university.edu.vn', 'lecturer', TRUE),
(3, 'gv_tranthibinh', '$2b$12$.IfhfbWqilpjGgB4KndDVO4kbMDVhhRLhCLsbr8DWXK5cB7q2ZD3e', 'ThS. Trần Thị Bình', 'binh.tt@university.edu.vn', 'lecturer', TRUE)
ON DUPLICATE KEY UPDATE full_name=VALUES(full_name);

-- 2. DANH SÁCH LỚP HỌC
INSERT INTO classes (id, class_code, class_name, academic_year, status) VALUES
(1, 'D21_CNTT01', 'Công nghệ thông tin 01 - Khóa 21', '2021-2025', 'active'),
(2, 'D21_DTVT01', 'Điện tử viễn thông 01 - Khóa 21', '2021-2025', 'active'),
(3, 'D22_IOT01', 'Kỹ thuật IoT 01 - Khóa 22', '2022-2026', 'active')
ON DUPLICATE KEY UPDATE class_name=VALUES(class_name);

-- 3. DANH SÁCH MÔN HỌC
INSERT INTO subjects (id, subject_code, subject_name, description) VALUES
(1, 'IOT101', 'Lập trình ứng dụng IoT và Hệ thống nhúng', 'Môn học chuyên sâu về cảm biến, vi điều khiển ESP32-S3 và giao thức IoT'),
(2, 'AI202', 'Thị giác máy tính và Trí tuệ nhân tạo', 'Ứng dụng xử lý ảnh và mạng nơ-ron nhận diện khuôn mặt'),
(3, 'CS303', 'Hệ quản trị Cơ sở dữ liệu phân tán', 'Thiết kế cơ sở dữ liệu MySQL, tối ưu truy vấn và transaction')
ON DUPLICATE KEY UPDATE subject_name=VALUES(subject_name);

-- 4. LỚP HỌC PHẦN (COURSES)
INSERT INTO courses (id, course_code, course_name, subject_id, class_id, lecturer_id, semester, status) VALUES
(1, 'IOT101-N01', 'Internet of Things - Nhóm 01', 1, 1, 2, 'HK1 2026-2027', 'active'),
(2, 'AI202-N01', 'Thị giác máy tính - Nhóm 01', 2, 1, 3, 'HK1 2026-2027', 'active')
ON DUPLICATE KEY UPDATE course_name=VALUES(course_name);

-- 5. DANH SÁCH SINH VIÊN (5 sinh viên demo)
INSERT INTO students (id, mssv, full_name, email, class_id, status) VALUES
(1, '22123456', 'Nguyễn Hoàng Long', 'long.nh22123456@st.university.edu.vn', 1, 'active'),
(2, '22123457', 'Lê Thị Mai Anh', 'anh.ltm22123457@st.university.edu.vn', 1, 'active'),
(3, '22123458', 'Trần Đình Trọng', 'trong.td22123458@st.university.edu.vn', 1, 'active'),
(4, '22123459', 'Phạm Minh Đức', 'duc.pm22123459@st.university.edu.vn', 3, 'active'),
(5, '22123460', 'Vũ Quỳnh Nga', 'nga.vq22123460@st.university.edu.vn', 3, 'active')
ON DUPLICATE KEY UPDATE full_name=VALUES(full_name);

-- 6. ĐĂNG KÝ HỌC PHẦN (ENROLLMENTS)
INSERT INTO enrollments (student_id, course_id, class_id, subject_id) VALUES
(1, 1, 1, 1),
(2, 1, 1, 1),
(3, 1, 1, 1),
(4, 1, 3, 1),
(5, 1, 3, 1),
(1, 2, 1, 2),
(2, 2, 1, 2)
ON DUPLICATE KEY UPDATE course_id=VALUES(course_id);

-- 7. THIẾT BỊ MÔ PHỎNG & PHẦN CỨNG IOT (DEVICES)
INSERT INTO devices (id, device_code, device_name, device_type, status, current_session_id) VALUES
(1, 'DEV_WEBCAM_01', 'Trạm điểm danh Laptop Webcam 01', 'simulated_webcam', 'online', 1),
(2, 'DEV_ESP32_S3', 'Trạm điểm danh ESP32-S3-N16R8 (RC522 + OV3660)', 'esp32_hardware', 'offline', 1)
ON DUPLICATE KEY UPDATE device_name=VALUES(device_name);

-- 8. BUỔI HỌC DEMO (ATTENDANCE SESSIONS)
INSERT INTO attendance_sessions (id, session_code, course_id, class_id, subject_id, lecturer_id, device_id, start_time, end_time, late_after_minutes, status) VALUES
(1, 'SES_IOT101_B1', 1, 1, 1, 2, 2, NOW() - INTERVAL 10 MINUTE, NOW() + INTERVAL 4 HOUR, 15, 'active'),
(2, 'SES_AI202_B1', 2, 1, 2, 3, NULL, NOW() - INTERVAL 1 DAY, NOW() - INTERVAL 21 HOUR, 15, 'closed')
ON DUPLICATE KEY UPDATE status=VALUES(status);
