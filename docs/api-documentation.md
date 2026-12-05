# TÀI LIỆU API BACKEND (REST API SPECIFICATION)

Tất cả các API được triển khai theo chuẩn RESTful tại tiền tố `/api/v1`.
Tài liệu tương tác Swagger UI luôn có sẵn tại: `http://localhost:8000/docs`.

---

## 1. Authentication
* **`POST /api/v1/auth/login`**: Đăng nhập bằng `username` và `password`, trả về JWT token.
* **`GET /api/v1/auth/me`**: Lấy thông tin tài khoản hiện tại từ token.
* **`POST /api/v1/auth/logout`**: Đăng xuất tài khoản.

---

## 2. Quản lý Sinh viên & Hồ sơ Khuôn mặt
* **`GET /api/v1/students`**: Danh sách sinh viên (hỗ trợ phân trang, tìm kiếm theo MSSV/họ tên, lọc theo lớp).
* **`POST /api/v1/students`**: Tạo mới sinh viên.
* **`GET /api/v1/students/{id}`**: Lấy chi tiết thông tin sinh viên.
* **`PUT /api/v1/students/{id}`**: Cập nhật thông tin sinh viên.
* **`DELETE /api/v1/students/{id}`**: Xóa sinh viên khỏi hệ thống.
* **`POST /api/v1/students/{id}/face-profile`**: Đăng ký ảnh khuôn mặt qua Upload file ảnh (multipart/form-data).
* **`POST /api/v1/students/{id}/face-profile/base64`**: Đăng ký ảnh khuôn mặt chụp từ webcam (JSON Base64).
* **`GET /api/v1/students/{id}/face-profile/status`**: Kiểm tra trạng thái hồ sơ khuôn mặt tham chiếu.

---

## 3. Điểm danh & Xác minh AI
* **`POST /api/v1/attendance/qr/validate`**:
  - Nhận chuỗi MSSV đọc được từ QR.
  - Chuẩn hóa, tra cứu DB, kiểm tra sinh viên có thuộc lớp/học phần của buổi học hay không.
* **`POST /api/v1/attendance/verify`**:
  - Nhận MSSV, Session ID, và chuỗi ảnh webcam Base64.
  - Chạy mô hình YuNet (phát hiện mặt) và SFace (tính Cosine Similarity).
  - Mở Transaction lưu bản ghi điểm danh (chống trùng).
  - Trả về mã kết quả (`MATCH`, `NO_MATCH`, `ALREADY_ATTENDED`, v.v.), độ trễ (ms) và trạng thái hiển thị LCD/LED.
* **`GET /api/v1/attendance`**: Danh sách toàn bộ lịch sử điểm danh.
* **`GET /api/v1/attendance/sessions/{session_id}`**: Danh sách sinh viên đã điểm danh trong 1 buổi học cụ thể.
* **`GET /api/v1/attendance/logs`**: Nhật ký kiểm toán mọi lượt xác minh (bao gồm cả các lần thất bại).

---

## 4. Báo cáo & Thiết bị IoT
* **`GET /api/v1/reports/attendance-summary`**: Dữ liệu tổng hợp cho trang Dashboard.
* **`GET /api/v1/reports/export`**: Xuất danh sách điểm danh ra định dạng file CSV chuẩn UTF-8 (Excel).
* **`GET /api/v1/devices`**: Danh sách các thiết bị IoT đã đăng ký.
* **`POST /api/v1/devices/heartbeat`**: Nhận tín hiệu nhịp tim định kỳ từ thiết bị ESP32.
