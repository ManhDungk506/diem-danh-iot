# HƯỚNG DẪN SỬ DỤNG HỆ THỐNG (USER GUIDE)

Tài liệu hướng dẫn dành cho Quản trị viên, Giảng viên và Người vận hành hệ thống điểm danh.

---

## 1. Khởi động hệ thống trên máy tính Windows

1. **Khởi động Backend:**
   - Chạy script: `scripts/start-backend.bat` hoặc:
     ```bash
     cd backend
     .\venv\Scripts\uvicorn app.main:app --reload --port 8000
     ```
   - Swagger UI sẽ mở tại: `http://localhost:8000/docs`
2. **Khởi động Frontend:**
   - Chạy script: `scripts/start-frontend.bat` hoặc:
     ```bash
     cd frontend
     npm run dev
     ```
   - Giao diện web sẽ mở tại: `http://localhost:5173`

---

## 2. Quy trình đăng nhập và nạp dữ liệu mẫu
- **Tài khoản Admin:** `admin` / Mật khẩu: `admin123`
- **Tài khoản Giảng viên:** `gv_nguyenvanan` / Mật khẩu: `admin123`
- Hệ thống đã tự động nạp sẵn dữ liệu demo cho các sinh viên:
  - `22123456` – Nguyễn Hoàng Long
  - `22123457` – Lê Thị Mai Anh
  - `22123458` – Trần Đình Trọng

---

## 3. Quy trình Đăng ký Ảnh Khuôn Mặt Tham Chiếu
1. Truy cập mục **Quản lý Sinh viên** trên thanh menu bên trái.
2. Tìm sinh viên cần đăng ký, bấm **Đăng Ký Ảnh AI**.
3. Người vận hành có thể:
   - **Tải ảnh lên từ máy tính:** Chọn ảnh chụp chân dung rõ nét.
   - **Chụp trực tiếp bằng Webcam laptop:** Nhìn thẳng vào webcam và bấm **Chụp Ngay**.
4. Hệ thống AI YuNet sẽ tự động kiểm tra chất lượng (độ mờ, độ sáng), phát hiện đúng 1 khuôn mặt và trích xuất vector đặc trưng SFace 128 chiều lưu vào cơ sở dữ liệu.

---

## 4. Quy trình Vận hành Điểm Danh Tại Lớp Học
1. Giảng viên vào mục **Điểm danh QR & AI**.
2. Chọn buổi học tương ứng (ví dụ: `SES_IOT101_ACTIVE`).
3. Sinh viên đưa mã QR trên thẻ sinh viên vào camera laptop:
   - Hệ thống tự động nhận diện mã QR và tra cứu MSSV trong database.
   - Hiển thị tên sinh viên và chuyển sang chế độ chụp khuôn mặt.
4. Sinh viên nhìn thẳng vào webcam:
   - Camera tự động chụp lại khung hình thực tế.
   - AI so sánh vector hiện tại với vector tham chiếu đã đăng ký.
   - Nếu khớp (Score $\ge$ 0.65): Hệ thống ghi nhận điểm danh thành công, màn hình LCD cập nhật chữ xanh, LED xanh phát sáng và còi Buzzer phát 1 tiếng bíp ngắn.
   - Nếu không khớp hoặc phát hiện gian lận: LED đỏ sáng, còi Buzzer phát 2 tiếng bíp cảnh báo và từ chối ghi nhận.

---

## 5. Xuất Báo Cáo
- Vào mục **Lịch sử & Báo cáo** $\rightarrow$ chọn buổi học $\rightarrow$ bấm **Xuất File CSV (Excel)** để tải về bảng điểm danh đầy đủ.
