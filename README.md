# HỆ THỐNG ĐIỂM DANH VÀ QUẢN LÝ SINH VIÊN IOT (RFID RC522 + AI XÁC MINH KHUÔN MẶT)

> Phiên bản hiện hành dùng ESP32-S3-N16R8, ST7796S, RC522, OV3660 và chỉ có hai vai trò quản trị/giảng viên. Xem [hướng dẫn và kết quả refactor](docs/PRODUCT_REFACTOR.md). Mô tả và số liệu ở phần dưới phản ánh bản trước refactor.
**RFID/NFC and AI Face Verification Based IoT Student Attendance System**

---

## 1. Giới thiệu & Trạng thái kiểm chứng hiện tại

Hệ thống điểm danh sinh viên tự động gồm **Thiết bị IoT (ESP32-S3-N16R8 + RC522 + OV3660 + TFT ST7789)**, **Backend FastAPI + AI (YuNet + SFace)**, **Database SQLite (chính thức)** và **Dashboard React dành cho Giảng viên** (kèm công cụ mô phỏng trên web để kiểm thử khi chưa đấu nối phần cứng).

> **Trạng thái kiểm chứng tính đến hiện tại (Nhánh `feat/lecturer-dashboard-db`):**
> - **Backend FastAPI & SQLite:** Đạt **24/24 unit test PASSED** (`pytest -v`), tự động khởi tạo đủ **11 bảng** khi clone mới, bật `PRAGMA foreign_keys=ON`, kiểm tra chống trùng `UNIQUE(session_id, student_id)`, gắn thiết bị theo buổi học, phân loại đúng giờ/đi muộn/chưa điểm danh/vắng mặt.
> - **AI Vision (YuNet + SFace):** Đã chạy thực tế trên ảnh JPEG VGA 640×480 (phát hiện mặt, kiểm tra mờ/thiếu sáng, `NO_FACE`, `MULTIPLE_FACES`, `MATCH` ~25–50ms). *Giới hạn:* chưa kích hoạt Liveness Detection (`is_active = False` trong `backend/app/ai/liveness.py`).
> - **Frontend React + Vite:** Đã chạy thực tế cả dev server (`npm run dev`, truy cập `/` và API qua proxy) lẫn production build (`npm run build` thành công).
> - **Firmware ESP32-S3 (PlatformIO):** Đã biên dịch lại sạch lỗi bằng `pio run` (**SUCCESS**, RAM 15.3%, Flash 14.8%).
> - **Phần cứng thật (ESP32-S3-N16R8, OV3660, RC522, 5 thẻ MIFARE Classic 1K, ST7789 240×240):** **Chưa kiểm thử trên phần cứng thật** — cần kiểm tra thực tế khi ráp linh kiện (xem [docs/PROJECT_AUDIT.md](docs/PROJECT_AUDIT.md)).

---

## 2. Kiến trúc hệ thống chính thức

```text
+-----------------------------------+        HTTP REST (Multipart JPEG + MSSV)       +-------------------------------------+
|   THIẾT BỊ IOT (ESP32-S3-N16R8)   |  --------------------------------------------> |        BACKEND SERVER (FastAPI)       |
| - RC522 (SPI): Đọc MSSV Block 4   |                                                | - Xác thực buổi học & thiết bị      |
| - OV3660 (DVP+PSRAM): Ảnh VGA JPEG|  <-------------------------------------------- | - AI YuNet (Detect) + SFace (128-D) |
| - ST7789 1.54" 240x240: 6 trạng thái|        JSON Status (success, mismatch...)     | - Transaction chống trùng & log     |
+-----------------------------------+                                                +------------------+------------------+
                                                                                                        |
+-----------------------------------+                                                                   v
|   WEBSITE GIẢNG VIÊN (React+Vite) |  <-------------------------------------------- +-------------------------------------+
| - Quản lý SV, Lớp, Môn, Học phần  |                 REST API (/api/v1)             |   DATABASE CHÍNH THỨC (SQLite)      |
| - Mở/Đóng buổi, Đúng giờ/Muộn/Vắng|                                                | - backend/attendance.db (11 bảng)   |
| - Xuất CSV & Công cụ mô phỏng Web|                                                | - PRAGMA foreign_keys = ON          |
+-----------------------------------+                                                +-------------------------------------+
```

---

## 3. Công nghệ & Phần cứng

### A. Phần mềm
- **Backend:** Python 3.13, FastAPI, SQLAlchemy ORM, Bcrypt, PyJWT, Swagger UI (`/docs`).
- **Database chính thức:** **SQLite** (`backend/attendance.db`) — không cần cài MySQL hay Docker. Tự động khởi tạo 11 bảng, bật khóa ngoại `PRAGMA foreign_keys=ON` và nạp dữ liệu mẫu khi chạy lần đầu.
- **AI & Computer Vision:**
  - **YuNet (`cv2.FaceDetectorYN`):** Phát hiện khuôn mặt và 5 điểm mốc.
  - **SFace (`cv2.FaceRecognizerSF`):** Trích xuất vector 128 chiều, so khớp Cosine Similarity (ngưỡng khớp `0.48`, vùng nghi vấn `[0.38 - 0.48]`).
  - **Kiểm tra chất lượng ảnh:** Lọc ảnh mờ (Laplacian) và thiếu/chói sáng.
- **Frontend:** React 19, Vite, Tailwind CSS v4, Axios, Lucide Icons, `jsQR` + Web Audio API (cho công cụ mô phỏng kiểm thử trên web).

### B. Phần cứng tích hợp (VS Code + PlatformIO + Arduino Framework)
- **Vi điều khiển:** ESP32-S3-N16R8 (16MB Flash + 8MB Octal PSRAM).
- **Camera:** OV3660 (chụp JPEG VGA 640×480 trên PSRAM).
- **Đầu đọc NFC/RFID:** RC522 (SPI 3.3V), đọc/ghi MSSV tại Sector 1 Block 4 trên **5 thẻ trắng MIFARE Classic 1K** (có khóa bảo vệ không ghi đè Sector Trailer).
- **Màn hình hiển thị:** TFT ST7789 1.54 inch, 240×240 (SPI, hỗ trợ cả loại có CS và loại 7 chân không CS qua bus HSPI riêng).

---

## 4. Cấu trúc thư mục chính

```text
HeThongDiemDanhIot/
├── README.md
├── .gitignore
├── .env.example
├── backend/
│   ├── requirements.txt
│   ├── pytest.ini
│   ├── app/
│   │   ├── main.py                      # Entrypoint FastAPI & nạp sẵn AI vào RAM
│   │   ├── ai/                          # YuNet, SFace, kiểm tra chất lượng ảnh
│   │   ├── api/v1/                      # Auth, Students, Courses, Sessions, Attendance, Devices, Reports
│   │   ├── core/                        # Config, Security (Bcrypt, JWT), Exceptions
│   │   ├── db/                          # SQLite Engine (PRAGMA FK ON), init_db (migrate + seed)
│   │   ├── device/                      # Adapter & mô phỏng kiểm thử
│   │   ├── models/                      # 11 bảng ORM (ràng buộc UNIQUE chống trùng)
│   │   ├── schemas/                     # Pydantic schemas
│   │   └── services/                    # Nghiệp vụ điểm danh, roster, khóa tạm 30s khi sai 3 lần
│   └── tests/                           # 24 unit & integration tests
├── frontend/                            # Website Giảng viên + Công cụ mô phỏng kiểm thử
├── database/                            # Tài liệu CSDL SQLite & script schema tham khảo
├── hardware/
│   ├── wiring.md                        # Sơ đồ nối dây ESP32-S3 + OV3660 + RC522 + ST7789
│   └── esp32/
│       ├── README.md                    # Hướng dẫn nạp & test 5 bước trên phần cứng
│       └── IoT_Attendance_System/       # Project PlatformIO chính thức (platformio.ini, src/, include/)
├── docs/
│   ├── PROJECT_AUDIT.md                 # Báo cáo kiểm định toàn dự án (Final Project Audit)
│   ├── architecture.md / database-design.md / api-documentation.md / user-guide.md / testing-plan.md
└── scripts/                             # Script .bat khởi chạy nhanh trên Windows
```

---

## 5. Hướng dẫn cài đặt và chạy trên máy mới (sau khi clone GitHub)

Dự án dùng **SQLite chính thức**, không cần cài MySQL hay Docker.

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
*(Database `backend/attendance.db` với 11 bảng và dữ liệu mẫu sẽ tự động được tạo nếu chưa tồn tại).*
- Swagger API: `http://localhost:8000/docs`
- Chạy kiểm thử: `.\venv\Scripts\python -m pytest -v`

### Bước 2: Chạy Website Giảng viên (React + Vite)
Mở terminal tại thư mục `frontend/`:
```powershell
npm install
npm run dev
```
- Truy cập giao diện web tại: `http://localhost:5173`
- Dùng tài khoản quản trị hiện có. Bản cài trống tạo admin bằng `python -m app.db.init_db --create-admin <tên-đăng-nhập>` trong thư mục `backend/`.

### Bước 3: Biên dịch và nạp Firmware ESP32-S3 (VS Code + PlatformIO)
1. Mở thư mục `hardware/esp32/IoT_Attendance_System/` bằng **VS Code** đã cài extension **PlatformIO IDE**.
2. Kiểm tra sơ đồ chân thực tế trong `include/pin_config.h` (đối chiếu với [hardware/wiring.md](hardware/wiring.md)).
3. Điền `WIFI_SSID`, `WIFI_PASSWORD` và `SERVER_BASE_URL` (IPv4 máy tính chạy FastAPI) vào `include/config.h`.
4. Chọn `SYSTEM_RUN_MODE` (`1` $\rightarrow$ `4` để test từng linh kiện, `0` để chạy luồng đầy đủ) rồi bấm **Upload & Monitor** (chi tiết xem [hardware/esp32/README.md](hardware/esp32/README.md)).
