# HỆ THỐNG ĐIỂM DANH VÀ QUẢN LÝ SINH VIÊN BẰNG QR/NFC, AI XÁC MINH KHUÔN MẶT VÀ IOT
**QR/RFID and AI Face Verification Based IoT Student Attendance System**

## Chạy ESP32-S3 bằng pin qua Blynk và Cloudflare

Xem [hướng dẫn chuyển sang Blynk V6 và cấu hình Wi-Fi bằng điện thoại](docs/tu-dong-hoa-diem-danh.md). Chạy `.\scripts\START-SYSTEM.bat --check` để kiểm tra local. Sau khi thiết lập V6 và nạp bản firmware mới, dùng `.\scripts\START-SYSTEM.bat` cho mỗi buổi điểm danh.

---

## Sử dụng dashboard và thời khóa biểu

- **Test ảnh** — Admin vào **Tổng quan (Dashboard)**, chọn **Bật test ảnh** và chờ TFT hiện **TEST ẢNH**. Mỗi lần quét thẻ, ESP32 gửi ảnh JPEG gốc vào lịch sử test riêng, kể cả khi ảnh mờ hoặc thẻ chưa đăng ký. Nhấn ảnh để xem lớn, kiểm tra độ nét và độ sáng. Chế độ này tạm ngừng điểm danh và cấp thẻ trên đầu đọc, tự tắt sau 5 phút hoặc khi nhấn **Dừng test**. Ảnh vẫn được lưu sau khi dừng. Chỉ admin xem được ảnh test.
- **Xóa ảnh test** — Admin chọn **Xóa ảnh** dưới từng ảnh hoặc **Xóa tất cả ảnh test** để xóa trên mọi trang. Kiểm tra thông tin rồi xác nhận xóa vĩnh viễn. Hệ thống giữ lại ảnh đăng ký khuôn mặt, ảnh điểm danh và các ảnh test mới gửi đến trong lúc xác nhận.

- **Ảnh điểm danh** — Trong chi tiết buổi học hoặc báo cáo, nhấn ảnh bên cạnh tình trạng điểm danh để phóng to. Admin và giảng viên phụ trách buổi học có thể xem ảnh. Hệ thống chỉ lưu ảnh camera khi điểm danh thành công, cùng bản ghi điểm danh. Những lượt trước khi cập nhật sẽ hiện **Chưa có ảnh**.

- **Quản lý lớp và sinh viên** — Chọn lớp rồi nhấn **Chi tiết** bên cạnh tên sinh viên. Admin và giảng viên có thể xem và nhấn để phóng to ảnh đăng ký khuôn mặt. Chỉ admin được thêm sinh viên, đăng ký hoặc thay ảnh bằng tệp JPG/PNG hay webcam.
- **Cấp thẻ** — Tại cột **UID thẻ**, nhấn **Cấp thẻ**. Chờ màn hình ESP32 hiện đúng MSSV, rồi đặt thẻ MIFARE Classic trắng lên RC522 và giữ yên đến khi có kết quả. Đầu đọc kiểm tra UID, ghi MSSV (4–16 ký tự ASCII) vào khối 4 rồi đọc lại. UID chỉ xuất hiện sau khi xác minh thành công. Nếu chưa quét, có thể hủy hoặc để yêu cầu hết hạn sau 90 giây. Trong lúc cấp thẻ, đầu đọc tạm dừng điểm danh.
- **Xóa sinh viên** — Sau khi xác nhận, hệ thống xóa liên kết UID, yêu cầu cấp thẻ, hồ sơ và ảnh khuôn mặt, đăng ký học và các bản ghi điểm danh của sinh viên. Thao tác này không xóa MSSV đã ghi trên thẻ vật lý.
- **Quản lý môn học** — Chỉ admin được thêm môn, xếp lịch và sửa lịch. Giảng viên vào **Môn học của tôi** để xem lịch được phân công. Admin chọn **Xếp lịch** từ danh mục có sẵn hoặc **Thêm môn học**. Mỗi lịch gồm học kỳ, lớp, giảng viên, tuần đầu và cuối, thứ và khung giờ. Chọn cùng mã để xếp thêm lớp hoặc buổi khác trong tuần. Bộ lọc mặc định chọn học kỳ 1 từ tháng 8 đến tháng 12, học kỳ 2 từ tháng 1 đến tháng 5 và học kỳ 3 từ tháng 6 đến tháng 7. Có thể đổi học kỳ thủ công.
- **Xóa môn học** — Admin vào **Quản lý môn học**, nhấn **Xóa** ở dòng lịch hoặc **Xóa môn** trong danh mục. Chọn xóa riêng lịch của lớp để giữ môn trong danh mục, hoặc xóa môn cho tất cả lớp và học kỳ. Hệ thống chỉ hủy buổi chưa bắt đầu, chưa mở và chưa có điểm danh. Môn có lịch sử hoặc đăng ký học được lưu trữ để giữ dữ liệu cũ. Có thể thêm lại bằng đúng mã và tên môn.
- **Quản lý buổi học** — Chọn tuần và nhấn vào ô môn học để xem danh sách đã điểm danh và còn thiếu. Giảng viên quản lý điểm danh các buổi mình phụ trách, admin quản lý tất cả. Nếu còn sinh viên chưa điểm danh, chọn **Vẫn kết thúc** để xác nhận đóng sớm. Việc sửa lịch giữ lại những buổi đã bắt đầu hoặc đã mở điểm danh.
- **Mở điểm danh sớm** — Admin hoặc giảng viên phụ trách chọn một buổi sắp diễn ra rồi nhấn **Mở điểm danh sớm**. Web và ESP32 nhận lượt quét ngay. Ví dụ, nếu mở từ 06:45 cho buổi học bắt đầu lúc 07:00 và kết thúc lúc 09:00, hạn điểm danh vẫn là 07:30. Hệ thống chặn mở trùng giờ điểm danh của cùng một lớp và không mở lại buổi đã đóng.
- **Giờ điểm danh** — Máy chủ dùng giờ Việt Nam (UTC+7). Ví dụ, buổi 07:00–09:00 nhận điểm danh từ 07:00 đến trước 07:30. Buổi ngắn hơn 30 phút đóng khi hết giờ học. Trạng thái được tính khi truy vấn và khi xác minh, không cần mở dashboard liên tục. Web và màn hình ESP32 cập nhật mỗi 5 giây.
- **Nâng cấp** — Khởi động lại backend để tự tạo bảng lịch học và thêm các cột còn thiếu. Không cần chạy lại `seed_demo_data.py` vì script đó xóa dữ liệu. Các buổi cũ vẫn xem được theo ngày trong thời khóa biểu. Nạp firmware mới để gửi UID và hiển thị lớp, môn trên TFT. Nếu nhiều lớp đang mở cùng lúc, máy chủ chọn buổi theo lớp của sinh viên. Thẻ cũ chứa MSSV vẫn dùng được cho hồ sơ chưa gán UID.


### Kết nối đầu đọc với trang quản lý

Chạy `scripts\upload-firmware.bat`, chọn cổng USB của ESP32-S3 và dùng `SYSTEM_RUN_MODE 0`. Khi build tại thư mục dự án, PlatformIO tự tạo khóa ghép nối trong `backend/.card-reader-key` và đưa vào firmware. Tệp này được bỏ qua khi commit. Nếu backend chạy ở máy khác, cấu hình cùng khóa qua biến môi trường `CARD_READER_KEY` bên backend. Mã đầu đọc mặc định là `DEV_ESP32_S3`. Nếu đổi `DEVICE_CODE` trong firmware, đặt `CARD_READER_CODE` tương ứng trên backend.

## 1. Giới thiệu & Trạng thái kiểm chứng hiện tại

Hệ thống hỗ trợ điểm danh tự động kết hợp **xác thực thẻ sinh viên (QR Code / NFC RC522)** và **AI nhận diện khuôn mặt (OpenCV YuNet + SFace)**, đồng bộ dữ liệu thời gian thực với **Backend FastAPI**, **Database**, **Dashboard React** và thiết bị phần cứng **ESP32-S3**.

> **Trạng thái kiểm chứng tính đến hiện tại:**
> - **Firmware ESP32-S3 (PlatformIO):** Đã biên dịch thành công (**build SUCCESS** ra `firmware.bin` cho cấu hình `esp32-s3-devkitc-1` 16MB Flash + OPI PSRAM).
> - **Backend FastAPI & AI:** Đã vượt qua **45/45 bài kiểm thử** (`pytest -v`), bao gồm xác thực JWT, chuẩn hóa QR, đăng ký và xóa ảnh, phát hiện khuôn mặt ở nhiều kích thước ảnh, cấp thẻ, chống điểm danh trùng, lịch theo tuần, mở điểm danh sớm, giới hạn 30 phút và API multipart cho ESP32-S3.
> - **Frontend React + Vite:** Đã build production (`npm run build`) thành công. Các trang dashboard đã được kiểm tra render bằng React trên Node.js.
> - **Phần cứng thật** — Đã nạp firmware lên ESP32-S3 qua COM5 và kiểm tra kết nối tới backend bằng lệnh `PING`. Cần thử ghi và đọc lại MSSV trên thẻ MIFARE Classic thật, kiểm tra màn hình TFT và xác minh ảnh từ OV3660.

---

## 2. Kiến trúc hệ thống

Hệ thống gồm 3 khối chính giao tiếp qua REST API HTTP:

```text
+-----------------------------------+        HTTP REST (JSON / Multipart JPEG)        +-------------------------------------+
|   PHẦN CỨNG IOT (ESP32-S3-N16R8)  |  -------------------------------------------->  |        BACKEND SERVER (FastAPI)       |
| - RC522 (SPI): Đọc/Ghi MSSV thẻ   |                                                 | - Tra cứu MSSV & kiểm tra buổi học  |
| - OV3660 (DVP+PSRAM): Chụp JPEG   |  <--------------------------------------------  | - AI YuNet (Detect) + SFace (128-D) |
| - ST7789 240x240: 6 trạng thái    |        JSON Status (success, mismatch...)       | - Chống điểm danh trùng (ACID DB)   |
+-----------------------------------+                                                 +------------------+------------------+
                                                                                                         |
+-----------------------------------+                                                                    v
|   DASHBOARD QUẢN TRỊ (React+Vite) |  <--------------------------------------------  +-------------------------------------+
| - Quản lý SV, Lớp, Môn, Buổi học  |                 REST API (/api/v1)              |       CƠ SỞ DỮ LIỆU (MySQL/SQLite)  |
| - Đăng ký ảnh tham chiếu AI       |                                                 | - users, students, face_profiles    |
| - Mô phỏng LCD/LED/Webcam & CSV   |                                                 | - sessions, attendance_records, logs|
+-----------------------------------+                                                 +-------------------------------------+
```

---

## 3. Công nghệ & Linh kiện phần cứng

### A. Phần mềm
- **Backend:** Python 3.13, FastAPI, SQLAlchemy ORM, PyMySQL / SQLite, Bcrypt, PyJWT, Swagger UI (`/docs`).
- **AI & Computer Vision:**
  - **YuNet (`cv2.FaceDetectorYN`):** Phát hiện khuôn mặt và 5 điểm mốc (landmarks).
  - **SFace (`cv2.FaceRecognizerSF`):** Trích xuất vector đặc trưng 128 chiều, so khớp bằng Cosine Similarity. Ngưỡng khớp mặc định là `0.48` với webcam và `0.42` với quét thẻ ESP32 (`ESP32_FACE_MATCH_THRESHOLD`). Điểm từ `0.38` đến dưới ngưỡng khớp yêu cầu thử lại.
  - **Kiểm tra chất lượng ảnh:** Độ nét tối thiểu (phương sai Laplacian) là `40` với ảnh đăng ký và webcam, `5` với quét thẻ ESP32 (`ESP32_BLUR_THRESHOLD`). Hệ thống vẫn kiểm tra ánh sáng và yêu cầu đúng một khuôn mặt. Hạ ngưỡng có thể làm tăng số lần nhận nhầm.
  - *Lưu ý phạm vi:* Chức năng Liveness Detection (chống giả mạo ảnh in/màn hình) hiện ở trạng thái chưa kích hoạt (`is_active = False` trong `backend/app/ai/liveness.py`).
- **Frontend:** React 19, Vite, Tailwind CSS v4, Axios, Lucide Icons, `jsQR` (đọc QR trên webcam), Web Audio API (mô phỏng tiếng bíp Buzzer).
- **Database:** MySQL 8.0 (qua `database/schema.sql` hoặc `docker-compose.yml`) và SQLite fallback cho môi trường dev nhanh.

### B. Phần cứng dự kiến (Giai đoạn tích hợp ESP32-S3)
- **Vi điều khiển:** ESP32-S3-N16R8 (16MB Quad Flash + 8MB Octal PSRAM).
- **Camera:** OV3660 (DVP, chụp JPEG 640×480 lưu đệm trong PSRAM).
- **Đầu đọc thẻ NFC/RFID:** MFRC522 (SPI 3.3V, đọc/ghi MSSV tại Sector 1 Block 4 thẻ trắng MIFARE Classic 1K).
- **Màn hình hiển thị:** TFT ST7789 1.54 inch, độ phân giải 240×240 (SPI), hiển thị 6 trạng thái: *Sẵn sàng, Đang xác minh, Điểm danh thành công, Xác minh thất bại, Đã điểm danh, Lỗi kết nối*.

---

## 4. Cấu trúc thư mục chính

```text
HeThongDiemDanhIot/
├── README.md
├── .gitignore
├── .env.example
├── docker-compose.yml
├── backend/
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── main.py                      # Entrypoint FastAPI & nạp sẵn AI vào RAM
│   │   ├── ai/                          # YuNet, SFace, kiểm tra chất lượng ảnh
│   │   ├── api/v1/                      # Auth, Students, Sessions, Attendance (Web & ESP32), Reports
│   │   ├── core/                        # Config, Security (Bcrypt, JWT), Exceptions
│   │   ├── db/                          # Engine, SessionLocal, init_db
│   │   ├── device/                      # Adapter phần cứng & mô phỏng LCD
│   │   ├── models/                      # 10 bảng ORM (ràng buộc UNIQUE chống trùng)
│   │   ├── schemas/                     # Pydantic schemas
│   │   └── services/                    # Nghiệp vụ điểm danh, khóa tạm 30s khi sai 3 lần
│   └── tests/                           # 19 unit tests tự động
├── frontend/                            # Giao diện React + Vite
├── database/                            # schema.sql & seed.sql chuẩn MySQL 8
├── hardware/
│   ├── wiring.md                        # Sơ đồ nối dây ESP32-S3 + OV3660 + RC522 + ST7789
│   └── esp32/
│       ├── README.md                    # Hướng dẫn nạp & test 5 bước trên phần cứng
│       └── IoT_Attendance_System/       # Project PlatformIO hoàn chỉnh (platformio.ini, src/, include/)
├── docs/                                # Tài liệu kiến trúc, CSDL, API, bảo mật, kiểm thử
└── scripts/                             # Script .bat khởi chạy nhanh trên Windows
```

---

## 5. Hướng dẫn cài đặt và chạy trên Windows

### Bước 1: Chạy Backend FastAPI
Mở terminal tại thư mục `backend/`:
```powershell
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
python -m app.db.init_db
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```
*(Hoặc nhấp đúp `scripts/start-backend.bat` nếu đã tạo `venv`)*
- Tài liệu Swagger API: `http://localhost:8000/docs`
- Chạy unit test kiểm tra:
```powershell
.\venv\Scripts\python -m pytest -v
```

### Bước 2: Chạy Frontend Dashboard (React + Vite)
Mở terminal tại thư mục `frontend/`:
```powershell
npm install
npm run dev
```
*(Hoặc nhấp đúp `scripts/start-frontend.bat`)*
- Truy cập giao diện web tại: `http://localhost:5173`
- Tài khoản demo mặc định: `admin` / `admin123` (hoặc giảng viên `gv_nguyenvanan` / `admin123`).

### Bước 3: Biên dịch và nạp Firmware ESP32-S3 (VS Code + PlatformIO)
1. Mở thư mục `hardware/esp32/IoT_Attendance_System/` bằng **VS Code** đã cài extension **PlatformIO IDE**.
2. Kiểm tra sơ đồ chân thực tế trong `include/pin_config.h` (đối chiếu với [hardware/wiring.md](hardware/wiring.md)).
3. Điền `WIFI_SSID`, `WIFI_PASSWORD` và `SERVER_BASE_URL` (IPv4 máy tính chạy FastAPI) vào `include/config.h`.
4. Chọn chế độ `SYSTEM_RUN_MODE` (`1` $\rightarrow$ `4` để test từng module, `0` để chạy luồng đầy đủ) rồi bấm **Build / Upload & Monitor** (chi tiết xem [hardware/esp32/README.md](hardware/esp32/README.md)).

Hoặc biên dịch qua CLI PlatformIO:
```powershell
cd hardware\esp32\IoT_Attendance_System
pio run
```
