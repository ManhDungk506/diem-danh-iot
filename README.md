# HỆ THỐNG ĐIỂM DANH VÀ QUẢN LÝ SINH VIÊN BẰNG QR/NFC, AI XÁC MINH KHUÔN MẶT VÀ IOT
**QR/RFID and AI Face Verification Based IoT Student Attendance System**

---

## 1. Giới thiệu & Trạng thái kiểm chứng hiện tại

Hệ thống hỗ trợ điểm danh tự động kết hợp **xác thực thẻ sinh viên (QR Code / NFC RC522)** và **AI nhận diện khuôn mặt (OpenCV YuNet + SFace)**, đồng bộ dữ liệu thời gian thực với **Backend FastAPI**, **Database**, **Dashboard React** và thiết bị phần cứng **ESP32-S3**.

> **Trạng thái kiểm chứng tính đến hiện tại:**
> - **Firmware ESP32-S3 (PlatformIO):** Đã biên dịch thành công (**build SUCCESS** ra `firmware.bin` cho cấu hình `esp32-s3-devkitc-1` 16MB Flash + OPI PSRAM).
> - **Backend FastAPI & AI:** Đã kiểm thử tự động đạt **21/21 unit test PASSED** (`pytest -v`), bao gồm xác thực JWT, chuẩn hóa QR, kiểm tra chất lượng ảnh, Cosine Similarity, chống điểm danh trùng ở mức DB transaction, API multipart cho ESP32-S3, và quy trình tổng hợp buổi học 5 sinh viên (đúng giờ / đi muộn / chưa điểm danh / vắng mặt khi đóng buổi + chống nhầm buổi khi gắn thiết bị).
> - **Frontend React + Vite:** Đã build production (`npm run build`) thành công với giao diện Giảng viên (Dashboard tổng quan buổi học, bộ lọc môn/lớp/ngày/buổi, quản lý học phần, gắn thiết bị IoT và xuất CSV).
> - **Phần cứng thật (ESP32-S3-N16R8, OV3660, RC522, ST7789) & MySQL Server cục bộ:** **Chưa kiểm thử trên phần cứng thật**; trên máy hiện tại đang chạy **SQLite** (`backend/attendance.db`) làm môi trường dev/test vì dịch vụ MySQL chưa được bật (đã chuẩn bị sẵn `database/schema.sql`, `database/seed.sql` và `docker-compose.yml` cho MySQL 8.0).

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
│   │   ├── api/v1/                      # Auth, Students, Courses, Sessions, Attendance, Devices, Reports
│   │   ├── core/                        # Config, Security (Bcrypt, JWT), Exceptions
│   │   ├── db/                          # Engine, SessionLocal, init_db (migrate + seed)
│   │   ├── device/                      # Adapter phần cứng & mô phỏng LCD
│   │   ├── models/                      # 11 bảng ORM (thêm courses & ràng buộc UNIQUE chống trùng)
│   │   ├── schemas/                     # Pydantic schemas
│   │   └── services/                    # Nghiệp vụ điểm danh, roster, khóa tạm 30s khi sai 3 lần
│   └── tests/                           # 21 unit tests tự động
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

## 5. Hướng dẫn cài đặt và chạy trên máy mới (sau khi clone GitHub)

### Bước 0: Cấu hình Database (MySQL 8.0 hoặc SQLite)
- **Dùng MySQL 8.0 (Khuyến nghị):**
  1. Khởi động MySQL bằng Docker: `docker-compose up -d mysql` *(hoặc mở MySQL Server / Workbench và chạy lần lượt [database/schema.sql](database/schema.sql) rồi [database/seed.sql](database/seed.sql))*.
  2. Sao chép `backend/.env.example` thành `backend/.env` và cập nhật dòng `DATABASE_URL`:
     ```env
     DATABASE_URL=mysql+pymysql://root:MAT_KHAU_CUA_BAN@localhost:3306/attendance_db
     ```
- **Dùng SQLite (Chạy thử nhanh không cần cài MySQL):** giữ nguyên `DATABASE_URL=sqlite:///./attendance.db` trong `backend/.env` (chi tiết xem [database/README.md](database/README.md)).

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
