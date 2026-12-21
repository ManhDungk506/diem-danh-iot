# HƯỚNG DẪN BUILD, NẠP & KIỂM THỬ TỪNG BƯỚC ESP32-S3 (VS CODE + PLATFORMIO)

Dự án firmware cho **ESP32-S3-N16R8** nằm tại thư mục:
`hardware/esp32/IoT_Attendance_System/`

---

## 1. Cấu trúc module firmware
```text
IoT_Attendance_System/
├── platformio.ini            # Cấu hình ESP32-S3-N16R8 (16MB Flash, OPI PSRAM) + thư viện
├── include/
│   ├── config.h              # SYSTEM_RUN_MODE (0..4)
│   ├── secrets.h             # Wi-Fi, URL, token Blynk, không commit
│   ├── pin_config.h          # Khai báo toàn bộ chân GPIO (Camera, ST7789, RC522)
│   ├── wifi_manager.h
│   ├── tft_manager.h
│   ├── rfid_manager.h
│   ├── camera_manager.h
│   └── api_manager.h
└── src/
    ├── main.cpp              # Điều phối quy trình & xử lý lệnh Serial
    ├── blynk_manager.cpp     # Blynk Web Dashboard, MQTT qua TLS
    ├── wifi_manager.cpp      # Kết nối & tự động khôi phục Wi-Fi
    ├── tft_manager.cpp       # Hiển thị 6 trạng thái trên ST7789 240x240
    ├── rfid_manager.cpp      # Đọc/ghi MSSV vào Sector 1 Block 4 thẻ MIFARE
    ├── camera_manager.cpp    # Khởi tạo OV3660 + chụp ảnh JPEG trong PSRAM
    └── api_manager.cpp       # Upload multipart/form-data MSSV + JPEG tới FastAPI
```

---

## 2. Cấu hình trước khi nạp

**Chưa cần cắm bo để cấu hình hoặc build.** Mở `include/secrets.h` trong thư mục firmware. Nếu chưa có, sao chép từ [secrets.example.h](IoT_Attendance_System/include/secrets.example.h). File này được Git bỏ qua. Không chia sẻ file hoặc bản firmware đã nhúng khóa.

1. Điền `WIFI_SSID` và `WIFI_PASSWORD` của hotspot 2,4 GHz. Điền `BLYNK_AUTH_TOKEN` lấy từ Device Info trên Blynk Console. Để trống token nếu chỉ thử LAN mà không dùng Blynk.
2. Khi dùng tunnel, đặt `SERVER_BASE_URL` là URL HTTPS của tunnel, không thêm `/api/v1` hoặc dấu `/` cuối. Đặt `ALLOW_LAN_HTTP` bằng 0. Với bài thử LAN dùng dữ liệu giả, có thể đặt 1 và dùng IPv4 riêng của laptop như `http://192.168.1.100:8000`. Không tự hạ HTTPS xuống HTTP. Xem [quy trình cấu hình Web Dashboard và Caddy](../../docs/implementation-plan-blynk-cloudflare-local.md).
3. Kiểm tra lại `include/pin_config.h` theo đúng chân bo mạch thực tế.
4. Nếu cắm cáp USB vào cổng **UART (CH340/CP2102)** thay vì cổng USB-OTG trực tiếp của S3, đổi `-DARDUINO_USB_CDC_ON_BOOT=1` thành `0` trong `platformio.ini` để thấy Serial Monitor.

---

## 3. Quy trình kiểm thử từng bước khi ráp linh kiện (`SYSTEM_RUN_MODE`)

Mở `include/config.h`, đổi giá trị `#define SYSTEM_RUN_MODE` theo từng bước rồi bấm **Upload & Monitor** trong PlatformIO:

| Bước | `SYSTEM_RUN_MODE` | Mục tiêu kiểm tra | Dấu hiệu đạt |
|---|---|---|---|
| **1** | `1` | Cắm ESP32-S3, test Serial, PSRAM, Wi-Fi & Ping Backend | Serial in `PSRAM > 0`, nhận được IP Wi-Fi và `Server OK` |
| **2** | `2` | Đấu dây màn hình **ST7789 240×240** | Màn hình xoay vòng hiển thị rõ nét 6 trạng thái |
| **3** | `3` | Đấu dây **RC522**, ghi & đọc MSSV trên thẻ trắng | Mở Serial Monitor, gõ `WRITE:22123456`, chạm thẻ -> báo ghi OK; chạm lại thẻ -> đọc ra đúng `22123456` |
| **4** | `4` | Cắm/nối **OV3660**, chụp ảnh JPEG | Serial in `Sensor PID`, chụp được ảnh JPEG (20–50KB) trong PSRAM |
| **5** | `0` | **Chạy quy trình điểm danh đầy đủ** | Quẹt thẻ -> TFT báo Đang xác minh -> OV3660 chụp ảnh -> FastAPI xác minh YuNet+SFace -> TFT báo Thành công / Thất bại / Đã điểm danh |

---

## 4. Lệnh nhanh qua Serial Monitor (Baud `115200`)
- `WRITE:22123456` — Chuyển sang chế độ chờ chạm thẻ trắng để ghi MSSV `22123456` vào thẻ.
- `CANCEL` — Hủy chế độ chờ ghi thẻ.
- `PING` — Kiểm tra kết nối tới FastAPI `/api/v1/attendance/esp32/status`.
