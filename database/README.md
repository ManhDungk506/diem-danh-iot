# HƯỚNG DẪN CẤU HÌNH VÀ VẬN HÀNH CƠ SỞ DỮ LIỆU

Hệ thống hỗ trợ cả hai chế độ cơ sở dữ liệu:
1. **MySQL 8.0 (Khuyến nghị):** Dành cho kiểm thử hệ thống hoàn chỉnh, production hoặc nộp đồ án.
2. **SQLite (Tự động chuyển đổi / Fallback):** Phục vụ dev nhanh hoặc chạy unit tests trên Windows khi chưa khởi động MySQL service.

---

## 1. Cài đặt và nạp dữ liệu MySQL

### Cách 1: Sử dụng Docker Compose (Nhanh nhất)
Nếu máy bạn đã cài Docker Desktop, chạy lệnh:
```bash
docker-compose up -d mysql
```
Database `attendance_db` cùng toàn bộ bảng và dữ liệu mẫu sẽ tự động được khởi tạo qua `schema.sql` và `seed.sql`.

### Cách 2: Sử dụng MySQL Workbench, XAMPP hoặc MySQL Server cục bộ
1. Mở MySQL CLI hoặc MySQL Workbench.
2. Thực thi file `database/schema.sql` để tạo cấu trúc bảng.
3. Thực thi file `database/seed.sql` để nạp dữ liệu mẫu ban đầu.
4. Cập nhật chuỗi kết nối trong file `.env` hoặc `backend/.env`:
   ```env
   DATABASE_URL=mysql+pymysql://root:password@localhost:3306/attendance_db
   ```

---

## 2. Dữ liệu tài khoản mặc định (Demo Test Data)
| Tên đăng nhập | Mật khẩu | Quyền hạn | Mô tả |
|---|---|---|---|
| `admin` | `admin123` | **admin** | Quản trị viên toàn quyền hệ thống |
| `gv_nguyenvanan` | `admin123` | **lecturer** | Giảng viên phụ trách môn IoT |
| `gv_tranthibinh` | `admin123` | **lecturer** | Giảng viên phụ trách môn AI |

---

## 3. Ràng buộc bảo đảm toàn vẹn dữ liệu
- Bảng `attendance_records` có khóa duy nhất: `UNIQUE (session_id, student_id)`.
- Giao dịch điểm danh sử dụng Transaction mức Database (`ACID`), ngăn chặn triệt để tình trạng ghi đè hoặc điểm danh trùng khi có nhiều request đồng thời.
