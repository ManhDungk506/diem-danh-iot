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
* **`POST /api/v1/students/{id}/face-profile`** — Admin đăng ký ảnh khuôn mặt qua tệp ảnh (multipart/form-data).
* **`POST /api/v1/students/{id}/face-profile/base64`** — Admin đăng ký ảnh khuôn mặt chụp từ webcam (JSON Base64).
* **`GET /api/v1/students/{id}/face-profile/photo`** — Admin và giảng viên dùng Bearer token để xem ảnh JPEG của hồ sơ đang hoạt động. Trả về 404 nếu không có ảnh. Đường dẫn công khai `/data/faces` đã được gỡ bỏ.
* **`GET /api/v1/students/{id}/face-profile/status`**: Kiểm tra trạng thái hồ sơ khuôn mặt tham chiếu.

---

## 3. Điểm danh & Xác minh AI
* **`GET /api/v1/schedules`** — Admin xem tất cả lịch, giảng viên xem lịch được phân công.
* **`POST /api/v1/schedules`**, **`PUT /api/v1/schedules/{id}`** và **`POST /api/v1/sessions`** — Chỉ admin được tạo, sửa lịch học hoặc tạo buổi riêng.
* **`DELETE /api/v1/schedules/{id}`** — Admin xóa riêng lịch đã chọn, giữ môn trong danh mục và các lịch khác.
* **`DELETE /api/v1/subjects/{subject_id}`** — Admin xóa môn khỏi danh mục và gỡ lịch của mọi lớp, mọi học kỳ. Dùng trường `subject_id` trong lịch hoặc `id` trong danh mục. Cả hai thao tác xóa đều giữ buổi đã bắt đầu, đã mở, đã đóng hoặc có bản ghi điểm danh và trả về số lịch đã xóa (`deleted_schedules`) cùng số buổi đã hủy (`deleted_sessions`).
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

### API riêng cho đầu đọc ESP32-S3

Cả 5 tuyến dưới đây yêu cầu `X-Reader-Code` và `X-Reader-Key`. Khi thiếu hoặc sai khóa, backend trả HTTP 403. Token đăng nhập dashboard không thay thế được khóa đầu đọc.

| Phương thức | Đường dẫn | Dữ liệu |
|---|---|---|
| GET | `/api/v1/attendance/esp32/status` | Thêm `X-Camera-Test: 1` nếu bo hỗ trợ lệnh thử camera. |
| POST | `/api/v1/attendance/esp32/verify` | Multipart gồm `image` (JPEG tối đa 1 MiB), `card_uid`, `mssv`, `request_id`. Nếu gửi `device_code`, giá trị phải trùng header đã xác thực. |
| POST | `/api/v1/card-issues/{request_id}/reserve` | JSON chứa `card_uid`. |
| POST | `/api/v1/card-issues/{request_id}/result` | JSON chứa `card_uid`, `readback`, `error`. |
| POST | `/api/v1/camera-tests/{test_id}/capture` | JPEG và header `X-Card-UID`. |

Verify trả 400 nếu ảnh hỏng, 413 nếu quá lớn, 415 nếu trường ảnh khác `image/jpeg` và 429 khi vượt 6 lượt xác minh trong 10 giây trên một worker. HTTP 200 vẫn cần kiểm tra `success` và `status` trước khi hiển thị kết quả.

Xem [kế hoạch tích hợp tunnel](implementation-plan-blynk-cloudflare-local.md) để ghép khóa và kiểm tra đường dẫn. Firmware LAN cũ chưa gửi hai header khi xác minh nên cần nạp lại firmware tương ứng.

### API dashboard và quản trị

* **`GET /api/v1/camera-tests`** — Admin xem lịch sử ảnh test. `total` và `latest_id` là tổng số ảnh và ID mới nhất của toàn bộ lịch sử, kể cả khi xem trang cũ.
* **`DELETE /api/v1/camera-tests/photos/{photo_id}`** — Admin xóa một ảnh test.
* **`DELETE /api/v1/camera-tests/photos?through_id={latest_id}`** — Admin xóa các ảnh test có ID đến hết `latest_id` lúc xác nhận. Trường `deleted` trả về số ảnh đã xóa.
* **`GET /api/v1/reports/attendance-summary`**: Dữ liệu tổng hợp cho trang Dashboard.
* **`GET /api/v1/reports/export`**: Xuất danh sách điểm danh ra định dạng file CSV chuẩn UTF-8 (Excel).
* **`GET /api/v1/devices`**: Danh sách các thiết bị IoT đã đăng ký.
* **`POST /api/v1/devices/heartbeat`**: Nhận tín hiệu nhịp tim định kỳ từ thiết bị ESP32.
