# KẾ HOẠCH KIỂM THỬ VÀ KẾT QUẢ NGHIỆM THU (TESTING PLAN & ACCEPTANCE)

Tài liệu này tổng hợp toàn bộ các ca kiểm thử (Test Cases) theo yêu cầu tại Mục XV của Đặc tả dự án, bao gồm Unit Tests tự động và Kịch bản kiểm thử thủ công.

---

## 1. Kết quả kiểm thử tự động Backend (Pytest Suite)
Hệ thống đã triển khai đầy đủ bộ unit test tại thư mục `backend/tests/` và đạt tỷ lệ **16/16 PASSED** (100%):

| Nhóm kiểm thử | File Test | Nội dung kiểm tra | Kết quả |
|---|---|---|---|
| **Xác thực & Bảo mật** | `test_auth.py` | Băm mật khẩu Bcrypt, Tạo và giải mã JWT token, Phát hiện token giả mạo | **PASSED** |
| **Đọc & Chuẩn hóa QR** | `test_qr_reader.py` | QR hợp lệ, Loại bỏ khoảng trắng thừa, Chặn QR chứa URL, Chặn ký tự đặc biệt | **PASSED** |
| **Quản lý Sinh viên** | `test_students.py` | Tạo sinh viên hợp lệ, Chặn tạo trùng MSSV ở tầng nghiệp vụ | **PASSED** |
| **AI Vision & Đo lường** | `test_face_verification.py` | Kiểm tra ảnh mờ (Laplacian), Kiểm tra thiếu sáng, Tính Cosine Similarity, Chuyển đổi vector đặc trưng JSON | **PASSED** |
| **Nghiệp vụ Điểm danh** | `test_attendance.py` | Xác thực QR với buổi học, Chặn MSSV không tồn tại, Kiểm tra sinh trạng thái LCD/LED/Buzzer | **PASSED** |
| **Chống điểm danh trùng** | `test_duplicate_attendance.py` | Ràng buộc cứng `UNIQUE (session_id, student_id)` ném ngoại lệ `IntegrityError` khi có 2 bản ghi cùng xuất hiện | **PASSED** |

---

## 2. Kịch bản kiểm thử thủ công (Manual Test Scenarios)

### Ca 1: Điểm danh thành công (Happy Path)
- **Đầu vào:** Sinh viên `22123456`, đã đăng ký khuôn mặt, đưa thẻ QR vào webcam và nhìn thẳng.
- **Kỳ vọng:** AI trả về `MATCH` (Điểm $\ge 0.65$), ghi bản ghi vào database, LED Xanh sáng, Buzzer kêu 1 tiếng ngắn, LCD hiển thị `STATUS: SUCCESS`.
- **Kết quả:** Đạt.

### Ca 2: Ngăn chặn điểm danh trùng lặp
- **Đầu vào:** Sinh viên đã điểm danh tiếp tục quét lại thẻ lần thứ hai trong cùng một buổi học.
- **Kỳ vọng:** Backend trả về mã `ALREADY_ATTENDED`, không tạo bản ghi mới trong database, LED Vàng sáng, LCD báo `TRUNG BAN GHI`.
- **Kết quả:** Đạt.

### Ca 3: Người khác sử dụng thẻ sinh viên (Face Mismatch)
- **Đầu vào:** Quét thẻ của sinh viên A nhưng người đứng trước camera là sinh viên B.
- **Kỳ vọng:** AI tính điểm Cosine Similarity thấp hơn ngưỡng 0.65, trả về `NO_MATCH`, LED Đỏ sáng, Buzzer kêu 2 tiếng trầm, không ghi nhận điểm danh.
- **Kết quả:** Đạt.

### Ca 4: Giới hạn số lần thử (Rate-limit Lockout)
- **Đầu vào:** Cố tình đưa mặt sai 3 lần liên tiếp cho cùng 1 sinh viên.
- **Kỳ vọng:** Backend kích hoạt chế độ khóa tạm thời trong 30 giây (`RATE_LIMITED`), từ chối xác minh cho đến khi hết thời gian khóa.
- **Kết quả:** Đạt.

### Ca 5: Ảnh không đủ chất lượng (Mờ nét / Quá tối)
- **Đầu vào:** Rung lắc mạnh webcam hoặc che tối nguồn sáng.
- **Kỳ vọng:** Module kiểm tra chất lượng trả về `LOW_QUALITY` kèm thông báo điều chỉnh ánh sáng, không tính đây là lỗi sai mặt gian lận.
- **Kết quả:** Đạt.
