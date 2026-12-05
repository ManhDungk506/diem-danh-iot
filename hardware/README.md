# PHẦN CỨNG IOT (ESP32-S3-N16R8 + OV3660 + RC522 + ST7789)

Thư mục này chứa sơ đồ nối dây, hướng dẫn từng bước và project PlatformIO chính thức cho thiết bị điểm danh phần cứng.

---

## 1. Cấu trúc thư mục phần cứng
```text
hardware/
├── README.md                          # Tổng quan phần cứng
├── wiring.md                          # Sơ đồ nối chân chi tiết ESP32-S3 + OV3660 + RC522 + ST7789
└── esp32/
    ├── README.md                      # Hướng dẫn build, nạp code & test 5 bước trên VS Code + PlatformIO
    ├── IoT_Attendance_System/         # PROJECT PLATFORMIO CHÍNH THỨC
    │   ├── platformio.ini             # Cấu hình ESP32-S3-N16R8 (16MB Flash + 8MB OPI PSRAM)
    │   ├── include/                   # config.h, pin_config.h, *_manager.h
    │   └── src/                       # main.cpp, wifi/tft/rfid/camera/api_manager.cpp
    └── firmware/main.ino              # (Bản tham khảo cũ, không dùng cho bản ESP32-S3 chính thức)
```

---

## 2. Nguyên tắc kiến trúc phần cứng - phần mềm
- **ESP32-S3-N16R8** đóng vai trò thiết bị biên: đọc MSSV từ **RC522** (Block 4 thẻ MIFARE Classic 1K), chụp ảnh JPEG VGA (640×480) bằng **OV3660** lưu trong Octal PSRAM, gửi HTTP `multipart/form-data` lên FastAPI và hiển thị 6 trạng thái lên **ST7789 1.54" 240×240**.
- **AI YuNet + SFace** chạy hoàn toàn trên Backend FastAPI (laptop/server), không chạy trên ESP32-S3.
