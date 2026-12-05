# BẢO MẬT VÀ BẢO VỆ QUYỀN RIÊNG TƯ (SECURITY & PRIVACY)

## 1. Bảo vệ dữ liệu sinh trắc học (Biometric Privacy)
- **Lưu trữ vector dạng nhúng (Embedding):** Hệ thống không lưu trữ trực tiếp ảnh nhạy cảm dưới dạng công khai. Ảnh tham chiếu được lưu trong thư mục kiểm soát truy cập và vector đặc trưng 128 chiều là các giá trị số học một chiều, không thể dịch ngược lại thành khuôn mặt người thật.
- **Không truyền vector ra ngoài:** Dữ liệu sinh trắc học chỉ được xử lý nội bộ tại backend, không trả về raw embedding cho client frontend.

---

## 2. Bảo mật xác thực và phân quyền
- **Mật khẩu an toàn:** Toàn bộ mật khẩu người dùng được băm bằng thuật toán **Bcrypt** với salt tự động, tuyệt đối không lưu văn bản thuần (plaintext).
- **Phân quyền vai trò (Role-Based Access Control):** Phân chia rõ ràng quyền hạn giữa Quản trị viên (`admin`) và Giảng viên (`lecturer`).
- **Phòng chống Replay Attack:** Mỗi yêu cầu xác minh gửi lên kèm một mã định danh duy nhất `request_id` (UUID) để kiểm toán và truy vết.

---

## 3. Chống gian lận & Giới hạn thử (Rate-Limiting)
- Khóa tạm thời 30 giây khi phát hiện 3 lần sai khuôn mặt liên tiếp.
- Ghi nhật ký đầy đủ vào bảng `verification_logs` để phục vụ công tác thanh tra khi có khiếu nại.
- Phân biệt rõ ràng giữa lỗi chất lượng ảnh / mạng và hành vi cố tình gian lận.
