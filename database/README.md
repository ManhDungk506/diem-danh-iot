# HƯỚNG DẪN CẤU HÌNH VÀ KHỞI TẠO CƠ SỞ DỮ LIỆU

Hệ thống hỗ trợ cả **MySQL 8.0** (khuyến nghị cho bản nộp đồ án / triển khai thực tế) và **SQLite** (dùng để chạy thử / kiểm thử nhanh ngay trên Windows).

---

## 1. Cấu trúc 11 bảng dữ liệu chính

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

## 2. Hướng dẫn cài đặt MySQL 8.0 khi clone dự án sang máy mới

### Cách A: Sử dụng Docker Compose (Nhanh nhất)
```bash
docker-compose up -d mysql
```
Docker tự tạo database `attendance_db` và chạy `database/schema.sql` + `database/seed.sql`.

### Cách B: Sử dụng MySQL Server / XAMPP / MySQL Workbench
1. Khởi động dịch vụ **MySQL 8.0** trên máy (cổng `3306`).
2. Chạy lần lượt 2 file SQL:
   ```sql
   SOURCE database/schema.sql;
   SOURCE database/seed.sql;
   ```
   *(Hoặc mở file `database/schema.sql` rồi `database/seed.sql` trong MySQL Workbench và nhấn Execute).*
3. Sao chép file cấu hình mẫu và trỏ `DATABASE_URL` sang MySQL:
   ```powershell
   cd backend
   copy .env.example .env
   ```
   Sửa dòng `DATABASE_URL` trong `backend/.env`:
   ```env
   DATABASE_URL=mysql+pymysql://root:MAT_KHAU_CUA_BAN@localhost:3306/attendance_db
   ```
4. Chạy lệnh kiểm tra kết nối và khởi tạo bổ sung:
   ```powershell
   .\venv\Scripts\python -m app.db.init_db
   ```

---

## 3. Chế độ SQLite (Thử nghiệm nhanh không cần MySQL Server)
Nếu trong `backend/.env` đặt:
```env
DATABASE_URL=sqlite:///./attendance.db
```
Backend sẽ tự động tạo file `backend/attendance.db` và nạp đầy đủ 11 bảng cùng dữ liệu mẫu khi chạy `python -m app.db.init_db` hoặc khởi động `uvicorn`.

---

## 4. Tài khoản demo (TEST DATA)
| Tên đăng nhập | Mật khẩu | Vai trò |
|---|---|---|
| `admin` | `admin123` | Quản trị viên |
| `gv_nguyenvanan` | `admin123` | Giảng viên môn IoT |
| `gv_tranthibinh` | `admin123` | Giảng viên môn AI |
