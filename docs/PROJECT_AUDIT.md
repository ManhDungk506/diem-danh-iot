# BÁO CÁO KIỂM ĐỊNH TOÀN DỰ ÁN (FINAL PROJECT AUDIT)

**Dự án:** Hệ thống Điểm danh Sinh viên IoT (ESP32-S3-N16R8 + OV3660 + RC522 + ST7789 + FastAPI + SQLite + React)  
**Nhánh Git:** `feat/lecturer-dashboard-db` (chưa merge vào `main`)  
**Ngày kiểm định:** 06/12/2026  

---

## 1. Cấu hình chính thức đã chốt
- **Phần cứng:** ESP32-S3-N16R8 (16MB Flash + 8MB Octal PSRAM), Camera OV3660, RC522, 5 thẻ trắng MIFARE Classic 1K (lưu MSSV tại Sector 1 Block 4), TFT ST7789 1.54" 240×240.
- **Firmware:** VS Code + PlatformIO + Arduino Framework (`hardware/esp32/IoT_Attendance_System/`).
- **Backend & AI:** FastAPI + SQLAlchemy + OpenCV YuNet & SFace.
- **Database chính thức:** **SQLite** (`backend/attendance.db`) — không yêu cầu MySQL hay Docker.
- **Frontend:** React 19 + Vite + Tailwind CSS v4.

---

## 2. Những lỗi phát hiện trong Audit và cách đã sửa

| STT | Hạng mục | Lỗi phát hiện | Cách khắc phục |
|---|---|---|---|
| 1 | **Database SQLite** | SQLite mặc định tắt kiểm tra khóa ngoại (`PRAGMA foreign_keys = OFF` trên mỗi kết nối). | Bổ sung listener `@event.listens_for(engine, "connect")` chạy `PRAGMA foreign_keys=ON` trong `backend/app/db/database.py`. |
| 2 | **Student Detail API** | `GET /api/v1/students/{id}` trả trực tiếp ORM `Student`, làm thiếu trường `has_face_registered` và `class_code` trên trang chi tiết sinh viên. | Bổ sung `StudentService.serialize_student()` và kiểm tra trùng email khi tạo sinh viên trong `student_service.py` + `students.py`. |
| 3 | **Kiểm tra học phần** | `_is_student_enrolled_in_session` có thể cho qua sinh viên cùng `class_id` dù không đăng ký vào `course_id` của buổi học. | Khi `session.course_id` có danh sách `enrollments`, bắt buộc kiểm tra đúng `Enrollment(student_id, course_id)` trong `attendance_service.py`. |
| 4 | **SPI ST7789 không CS** | Nếu dùng màn ST7789 loại 7 chân (`TFT_PIN_CS = -1`) chung bus `SPI` với RC522, giao tiếp RFID sẽ làm nhiễu/hỏng hiển thị màn hình. | Trong `tft_manager.cpp` + `pin_config.h`: khi `TFT_PIN_CS < 0`, tự động tách màn hình sang bus `HSPI` riêng (`TFT_SPI_SCK=38`, `TFT_SPI_MOSI=1`). |
| 5 | **Giữ thẻ lâu / quẹt lặp** | Nếu sinh viên giữ thẻ sát RC522 sau khi hiển thị xong kết quả, vòng lặp có thể gửi lặp request tới server. | Bổ sung cơ chế chống quẹt lặp `CARD_COOLDOWN_MS = 6000` (6 giây) theo `UID` thẻ trong `src/main.cpp`. |
| 6 | **Bảo vệ Sector Trailer** | Cần bảo đảm thao tác ghi MSSV tại Block 4 không bao giờ ghi nhầm vào Block 0 hoặc Sector Trailer (`3, 7, 11...`). | Bổ sung kiểm tra `MSSV_BLOCK_ADDR == 0 || ((MSSV_BLOCK_ADDR + 1) % 4 == 0)` trong `rfid_manager.cpp`. |
| 7 | **Đọc HTTP Body ESP32** | `api_verify_attendance()` đọc `while (client.available())` có thể dừng sớm nếu gói TCP đến rời rạc; `api_ping_server()` chưa kèm `?device_code=`. | Cập nhật đọc đầy đủ theo timeout `(client.connected() || client.available())` và truyền `?device_code=` trong `api_manager.cpp`. |
| 8 | **Vite Live Dev Server** | `npm run dev` mặc định bind `localhost` có thể từ chối kết nối qua `127.0.0.1` trên Windows Node v24. | Xác minh chạy dev server với `--host 127.0.0.1 --port 5173` thành công qua proxy `/api/v1`. |

---

## 3. Kết quả kiểm chứng từng phần

### A. Backend & Database SQLite (`pytest -v`)
- **Tổng kết:** **24 / 24 test case PASSED** (không skip, không nới lỏng assertion).
- **Bao gồm:**
  - Khởi tạo DB mới (11 bảng), bật `PRAGMA foreign_keys=ON`, bền vững dữ liệu sau khi đóng/mở lại engine (`test_sqlite_fresh_11_tables_fk_and_persistence`).
  - Bảo toàn dữ liệu thật hiện có trong `backend/attendance.db` (đã sao lưu sang `backend/attendance.db.bak` trước khi audit; bảo toàn 6 sinh viên, 2 hồ sơ khuôn mặt đã đăng ký).
  - Đủ **10 kịch bản tích hợp** trên 5 sinh viên giả lập (`SV001..SV005`) + `SV999` (`test_all_10_integration_scenarios_with_5_students`):
    1. Đúng thẻ & đúng khuôn mặt (`MATCH`, `present`).
    2. Đúng thẻ nhưng sai khuôn mặt (`NO_MATCH`).
    3. MSSV không tồn tại (`STUDENT_NOT_FOUND`).
    4. Sinh viên ngoài học phần (`NOT_IN_CLASS`).
    5. Điểm danh trùng (`ALREADY_ATTENDED` + `UNIQUE(session_id, student_id)`).
    6. Điểm danh muộn (`late` sau `late_after_minutes`).
    7. Không có buổi học đang mở (`SESSION_CLOSED`).
    8. Nhiều buổi học đang mở khi thiết bị chưa gắn (`AMBIGUOUS_SESSION`).
    9. Đóng buổi & chốt vắng (`not_attended` $\rightarrow$ `absent`).
    10. Ảnh JPEG hỏng (`INVALID_IMAGE`).

### B. AI Pipeline (YuNet + SFace)
- **Test tự động không mock** (`test_real_ai_pipeline_no_face_and_low_quality`): xác nhận `LOW_QUALITY` (ảnh tối/mờ) và `NO_FACE` (ảnh VGA 640×480 sắc nét không có mặt).
- **Test trực tiếp ảnh JPEG VGA 640×480** bằng YuNet + SFace thật:
  - Đúng khuôn mặt: `MATCH` (score `1.0`, thời gian xử lý `48.89 ms`).
  - Nhiều khuôn mặt ghép 640×480: `MULTIPLE_FACES` (thời gian xử lý `24.5 ms`).
- **Lưu ý ranh giới:**
  - Các test tích hợp luồng HTTP 5 sinh viên (`test_lecturer_workflow.py`, `test_audit_suite.py`) sử dụng mock `_decode_image_bytes` & `FaceVerifier.verify` để kiểm thử logic nghiệp vụ nhanh, độc lập với ảnh khuôn mặt thật.
  - **Liveness Detection (chống giả mạo ảnh in/màn hình):** Chưa kích hoạt (`is_active = False` trong `backend/app/ai/liveness.py`). Ngưỡng SFace giữ nguyên `0.48` (vùng nghi vấn `0.38–0.48`), không hạ ngưỡng.

### C. Firmware ESP32-S3 (`pio run`)
- **Kết quả build:** **SUCCESS** (`36.39s`), RAM 15.3% (`50,256 bytes`), Flash 14.8% (`971,985 bytes`).
- Đã rà soát: `platformio.ini` (16MB Flash + OPI PSRAM), `config.h`, `pin_config.h`, `SYSTEM_RUN_MODE` `0..4`, giải phóng framebuffer `camera_release_frame(fb)` sau khi upload, bảo vệ Block 4 và tách bus SPI khi thiếu CS.

### D. Frontend React (`npm run dev` & `npm run build`)
- **Kiểm tra chạy thực tế:** Đã khởi chạy đồng thời `uvicorn` (8000) và `vite` (5173), xác minh thành công qua proxy Vite:
  - `GET /` $\rightarrow$ `200`, `GET /docs` $\rightarrow$ `200`.
  - Đăng nhập tài khoản Giảng viên (`gv_nguyenvanan`) $\rightarrow$ `200`, role `lecturer`.
  - `GET /api/v1/students/1` $\rightarrow$ `has_face_registered=True`, `class_code=D21_CNTT01`.
  - `GET /api/v1/sessions/1/roster` $\rightarrow$ `200` (`total_students=5`).
  - `GET /api/v1/reports/session/1/export` $\rightarrow$ `200`, CSV có BOM UTF-8 và tiêu đề tiếng Việt chuẩn.
- **Production build (`npm run build`):** Thành công trong `773ms`.

---

## 4. Những phần còn cần kiểm chứng trên phần cứng thật
1. Cấp nguồn và nạp thực tế vào bo **ESP32-S3-N16R8** (kiểm tra dung lượng OPI PSRAM nhận đủ ~8MB và chọn đúng cổng USB-OTG vs UART CDC).
2. Xác nhận sơ đồ chân thực tế của **OV3660** (nếu khác chuẩn Freenove trong `pin_config.h`), chất lượng ảnh JPEG thực tế dưới ánh sáng phòng học và tỷ lệ nhận diện YuNet + SFace qua OV3660.
3. Kiểm tra giao tiếp SPI thực tế với **RC522** (đọc/ghi Block 4 trên đủ 5 thẻ trắng MIFARE Classic 1K) và màn hình **ST7789 240×240** (xác nhận loại 7 chân không CS hay 8 chân có CS, chiều xoay `setRotation`).
4. Kiểm thử end-to-end qua Wi-Fi giữa ESP32-S3 thật và laptop chạy FastAPI (bao gồm ngắt Wi-Fi/tắt server để kiểm chứng trạng thái `06. LOI KET NOI` trên ST7789).

---

## 5. Checklist công việc khi ráp linh kiện

1. [ ] Đối chiếu chân camera OV3660, nguồn 3.3V RC522/ST7789 và kiểm tra ST7789 có chân CS hay không (`TFT_PIN_CS = 38` hoặc `-1`).
2. [ ] Cập nhật `WIFI_SSID`, `WIFI_PASSWORD`, `SERVER_BASE_URL` trong `include/config.h`.
3. [ ] Đặt `SYSTEM_RUN_MODE = 1` $\rightarrow$ Upload & Monitor: xác nhận PSRAM, Wi-Fi và Ping FastAPI OK.
4. [ ] Đặt `SYSTEM_RUN_MODE = 2` $\rightarrow$ Upload: xác nhận ST7789 hiển thị đủ 6 màn hình trạng thái.
5. [ ] Đặt `SYSTEM_RUN_MODE = 3` $\rightarrow$ Upload: gõ `WRITE:<MSSV>` qua Serial Monitor để nạp MSSV vào Block 4 cho 5 thẻ MIFARE Classic 1K và đọc lại kiểm tra.
6. [ ] Đặt `SYSTEM_RUN_MODE = 4` $\rightarrow$ Upload: xác nhận OV3660 chụp ảnh JPEG VGA (20–50KB) ổn định.
7. [ ] Đặt `SYSTEM_RUN_MODE = 0` $\rightarrow$ Chạy toàn hệ thống: gắn `DEV_ESP32_S3` vào buổi học trên Dashboard Giảng viên và test cả 5 thẻ + Dashboard cập nhật 5s + Đóng buổi chốt vắng + Xuất CSV.
