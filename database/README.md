# CƠ SỞ DỮ LIỆU CHÍNH THỨC: SQLITE

Hệ thống sử dụng **SQLite** (`backend/attendance.db`) làm cơ sở dữ liệu chính thức. Khi clone dự án sang máy mới, bạn **không cần cài đặt MySQL Server hay Docker** — database sẽ tự động được khởi tạo khi chạy Backend hoặc lệnh `init_db`.

---

## 1. Cơ chế bảo toàn toàn vẹn dữ liệu trên SQLite
- **Bật kiểm tra khóa ngoại tự động:** `backend/app/db/database.py` đăng ký sự kiện SQLAlchemy `PRAGMA foreign_keys=ON` trên mọi kết nối SQLite.
- **Chống điểm danh trùng lặp:** Bảng `attendance_records` có ràng buộc `UNIQUE(session_id, student_id)`.
- **Bảo toàn dữ liệu khi nâng cấp schema:** `init_db.py` sử dụng hàm `ensure_schema_columns()` chỉ thêm các cột còn thiếu mà không xóa dữ liệu sinh viên hay hồ sơ khuôn mặt cũ.
- **Không commit dữ liệu thật lên Git:** File `backend/attendance.db`, `*.bak` và ảnh khuôn mặt trong `backend/data/faces/` đều được loại trừ trong `.gitignore`.

---

## 2. Cấu trúc 11 bảng dữ liệu chính

| Bảng | Vai trò |
|---|---|
| `users` | Tài khoản quản trị viên & giảng viên (mật khẩu băm Bcrypt) |
| `classes` | Lớp sinh hoạt (`D21_CNTT01`, `D22_IOT01`...) |
| `subjects` | Danh mục môn học (`IOT101`, `AI202`...) |
| `courses` | Lớp học phần (`IOT101-N01`) gắn môn học + lớp + giảng viên |
| `students` | Hồ sơ sinh viên (`mssv`, `full_name`, `email`, `class_id`) |
| `face_profiles` | Vector đặc trưng khuôn mặt 128 chiều (SFace) & đường dẫn ảnh |
| `enrollments` | Danh sách sinh viên đăng ký vào từng lớp học phần (`course_id`) |
| `devices` | Quản lý thiết bị IoT (`DEV_ESP32_S3`, `DEV_WEBCAM_01`) & `current_session_id` |
| `attendance_sessions` | Buổi điểm danh (`start_time`, `end_time`, `late_after_minutes`, `status`) |
| `attendance_records` | Kết quả điểm danh (`present` / `late` / `excused`), ràng buộc `UNIQUE(session_id, student_id)` |
| `verification_logs` | Nhật ký toàn bộ lượt xác minh (thành công, sai mặt, trùng, lỗi thẻ...) |

---

## 3. Khởi tạo lại dữ liệu mẫu (khi cần test sạch trên máy mới)
```powershell
cd backend
.\venv\Scripts\python -m app.db.init_db
```
*(Nếu muốn xóa sạch DB dev cũ để nạp lại từ đầu: xóa `backend/attendance.db` rồi chạy lại `python -m app.db.init_db` hoặc `python scripts/seed_demo_data.py`.)*

*(Ghi chú: các file `database/schema.sql` và `database/seed.sql` được giữ lại làm tài liệu SQL tham khảo cho cấu trúc bảng).*

---

## 4. Tài khoản demo (TEST DATA)
| Tên đăng nhập | Mật khẩu | Vai trò |
|---|---|---|
| `gv_nguyenvanan` | `admin123` | Giảng viên môn IoT |
| `gv_tranthibinh` | `admin123` | Giảng viên môn AI |
| `admin` | `admin123` | Quản trị viên |
