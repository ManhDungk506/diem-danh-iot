# HƯỚNG DẪN SỬ DỤNG HỆ THỐNG (USER GUIDE)

Tài liệu hướng dẫn dành cho Giảng viên và Quản trị viên vận hành hệ thống điểm danh IoT & AI.

---

## 1. Khởi động hệ thống trên máy tính Windows

1. **Khởi động Backend (SQLite tự động khởi tạo):**
   - Chạy `scripts/start-backend.bat` hoặc tại `backend/`:
     ```powershell
     .\venv\Scripts\python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
     ```
   - Swagger UI: `http://localhost:8000/docs`
2. **Khởi động Website Giảng viên (Frontend):**
   - Chạy `scripts/start-frontend.bat` hoặc tại `frontend/`:
     ```powershell
     npm run dev
     ```
   - Mở trình duyệt: `http://localhost:5173`

---

## 2. Đăng nhập & Tài khoản mẫu
- **Giảng viên:** `gv_nguyenvanan` / Mật khẩu: `admin123`
- **Admin:** `admin` / Mật khẩu: `admin123`

---

## 3. Chuẩn bị trước buổi học (Trên Website Giảng viên)
1. Vào **Quản lý Sinh viên** $\rightarrow$ thêm sinh viên $\rightarrow$ bấm **Đăng Ký Ảnh AI** (tải ảnh hoặc chụp webcam laptop để trích xuất vector SFace 128 chiều).
2. Vào **Lớp & Môn học** $\rightarrow$ tạo Môn học, Lớp học phần và gán sinh viên vào Lớp học phần.
3. Vào **Quản lý Buổi học** $\rightarrow$ tạo buổi học theo học phần, chọn ngày giờ, ngưỡng đi muộn (mặc định 15 phút) và gắn thiết bị `DEV_ESP32_S3`.

---

## 4. Quy trình điểm danh chính thức (Thiết bị ESP32-S3)
1. Cấp MSSV cho 5 thẻ trắng MIFARE Classic 1K bằng lệnh `WRITE:<MSSV>` trên Serial Monitor của ESP32-S3 (ghi vào Block 4).
2. Sinh viên quẹt thẻ trên **RC522** và nhìn vào camera **OV3660**.
3. ESP32-S3 gửi MSSV + ảnh JPEG VGA lên `POST /api/v1/attendance/esp32/verify`.
4. Backend xác minh YuNet + SFace (ngưỡng `0.48`), ghi nhận đúng giờ/đi muộn, trả kết quả hiển thị lên **TFT ST7789 240×240** và tự động cập nhật trên **Dashboard Giảng viên** mỗi 5 giây.
5. Cuối buổi, giảng viên bấm **Đóng Buổi & Chốt Vắng** để chuyển các sinh viên chưa điểm danh sang trạng thái **Vắng** và bấm **Xuất CSV**.

---

## 5. Công cụ Mô phỏng trên Web (Phục vụ kiểm thử phần mềm)
Khi chưa có mạch ESP32-S3 thực tế, có thể dùng trang **Điểm danh QR & AI** và **Mô phỏng IoT (LCD)** trên giao diện web để kiểm thử toàn bộ luồng camera, AI YuNet/SFace và thống kê Database.
