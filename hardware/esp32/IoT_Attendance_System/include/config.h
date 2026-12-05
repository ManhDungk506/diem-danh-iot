#pragma once

// ============================================================================
// CẤU HÌNH HỆ THỐNG & CHẾ ĐỘ KIỂM THỬ TỪNG BƯỚC (STEP-BY-STEP BRING-UP)
// ============================================================================

// Chọn chế độ chạy thử nghiệm từng phần khi ráp linh kiện (đổi số và nạp lại):
// 0 = Chạy toàn bộ quy trình (RC522 -> OV3660 -> FastAPI -> ST7789)
// 1 = Giai đoạn 1: Test ESP32-S3, Serial, PSRAM & Wi-Fi + Ping FastAPI
// 2 = Giai đoạn 2: Test màn hình TFT ST7789 240x240 (hiển thị 6 trạng thái)
// 3 = Giai đoạn 3: Test đầu đọc RC522 (đọc thẻ & ghi MSSV qua Serial Monitor)
// 4 = Giai đoạn 4: Test camera OV3660 (khởi tạo & chụp ảnh JPEG vào PSRAM)
#define SYSTEM_RUN_MODE 0

// Thông tin kết nối Wi-Fi (Sửa lại theo mạng Wi-Fi phòng thực hành / laptop hotspot)
#define WIFI_SSID       "YOUR_WIFI_SSID"
#define WIFI_PASSWORD   "YOUR_WIFI_PASSWORD"
#define WIFI_TIMEOUT_MS 15000

// Địa chỉ Backend FastAPI (Chạy ipconfig trên Windows để lấy IPv4 của laptop)
#define SERVER_BASE_URL "http://192.168.1.100:8000"
#define API_PING_PATH   "/api/v1/attendance/esp32/status"
#define API_VERIFY_PATH "/api/v1/attendance/esp32/verify"

// Mã định danh thiết bị đăng ký trong bảng `devices` của Backend
#define DEVICE_CODE     "DEV_ESP32_S3"

// Thời gian timeout HTTP (ms) - đủ cho AI YuNet + SFace xử lý
#define HTTP_TIMEOUT_MS 10000

// Thời gian giữ kết quả trên màn hình TFT trước khi về trạng thái Sẵn sàng (ms)
#define RESULT_DISPLAY_MS 3500
