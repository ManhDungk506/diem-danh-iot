# HỆ THỐNG ĐIỂM DANH VÀ QUẢN LÝ SINH VIÊN BẰNG QR/NFC, AI XÁC MINH KHUÔN MẶT VÀ IOT
**QR/RFID and AI Face Verification Based IoT Student Attendance System**

---

## Sử dụng dashboard và thời khóa biểu

- **Quản lý lớp và sinh viên** — Chọn lớp trên trang tổng quan hoặc trong danh sách lớp. Admin có thể thêm, sửa, xóa sinh viên, gán UID thẻ và đăng ký khuôn mặt bằng webcam hoặc ảnh tải lên. UID có 8, 14 hoặc 20 ký tự hex, có thể nhập dạng `04:AB:12:CD`. Để trống để bỏ liên kết thẻ.
- **Quản lý môn học** — Chọn **Xếp lịch** từ danh mục có sẵn hoặc **Thêm môn học**. Mỗi lịch gồm học kỳ, lớp, giảng viên, tuần đầu và cuối, thứ và khung giờ. Chọn cùng mã để xếp thêm lớp hoặc buổi khác trong tuần. Bộ lọc mặc định chọn học kỳ 1 từ tháng 8 đến tháng 12, học kỳ 2 từ tháng 1 đến tháng 5 và học kỳ 3 từ tháng 6 đến tháng 7. Có thể đổi học kỳ thủ công.
- **Quản lý buổi học** — Chọn tuần và nhấn vào ô môn học để xem danh sách đã điểm danh và còn thiếu. Giảng viên quản lý lịch của mình, admin quản lý tất cả. Nếu còn sinh viên chưa điểm danh, chọn **Vẫn kết thúc** để xác nhận đóng sớm. Việc sửa lịch giữ lại những buổi đã bắt đầu.
- **Giờ điểm danh** — Máy chủ dùng giờ Việt Nam (UTC+7). Ví dụ, buổi 07:00–09:00 nhận điểm danh từ 07:00 đến trước 07:30. Buổi ngắn hơn 30 phút đóng khi hết giờ học. Trạng thái được tính khi truy vấn và khi xác minh, không cần mở dashboard liên tục. Web và màn hình ESP32 cập nhật mỗi 5 giây.
- **Nâng cấp** — Khởi động lại backend để tự tạo bảng lịch học và thêm các cột còn thiếu. Không cần chạy lại `seed_demo_data.py` vì script đó xóa dữ liệu. Các buổi cũ vẫn xem được theo ngày trong thời khóa biểu. Nạp firmware mới để gửi UID và hiển thị lớp, môn trên TFT. Nếu nhiều lớp đang mở cùng lúc, máy chủ chọn buổi theo lớp của sinh viên. Thẻ cũ chứa MSSV vẫn dùng được cho hồ sơ chưa gán UID.


## 1. Giới thiệu & Trạng thái kiểm chứng hiện tại

Hệ thống hỗ trợ điểm danh tự động kết hợp **xác thực thẻ sinh viên (QR Code / NFC RC522)** và **AI nhận diện khuôn mặt (OpenCV YuNet + SFace)**, đồng bộ dữ liệu thời gian thực với **Backend FastAPI**, **Database**, **Dashboard React** và thiết bị phần cứng **ESP32-S3**.

> **Trạng thái kiểm chứng tính đến hiện tại:**
> - **Firmware ESP32-S3 (PlatformIO):** Đã biên dịch thành công (**build SUCCESS** ra `firmware.bin` cho cấu hình `esp32-s3-devkitc-1` 16MB Flash + OPI PSRAM).
> - **Backend FastAPI & AI:** Đã vượt qua **27/27 bài kiểm thử** (`pytest -v`), bao gồm xác thực JWT, chuẩn hóa QR, kiểm tra chất lượng ảnh, Cosine Similarity, chống điểm danh trùng trong cơ sở dữ liệu, lịch theo tuần, UID, giới hạn 30 phút và API multipart cho ESP32-S3.
> - **Frontend React + Vite:** Đã build production (`npm run build`) thành công. Các trang dashboard đã được kiểm tra render bằng React trên Node.js.
> - **Phần cứng thật (ESP32-S3-N16R8, OV3660, RC522, ST7789):** **Chưa kiểm thử trên phần cứng thật** (chỉ mới hoàn thiện mã nguồn firmware, sơ đồ nối dây và biên dịch kiểm tra trước khi đấu nối thực tế).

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
  - **SFace (`cv2.FaceRecognizerSF`):** Trích xuất vector đặc trưng 128 chiều, so khớp bằng Cosine Similarity (ngưỡng khớp hiệu chỉnh `0.48`, vùng nghi vấn `[0.38 - 0.48]`).
  - **Kiểm tra chất lượng ảnh:** Lọc ảnh mờ (Laplacian variance) và thiếu/chói sáng trước khi nhận diện.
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
