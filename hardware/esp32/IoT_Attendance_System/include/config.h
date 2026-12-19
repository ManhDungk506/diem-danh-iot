#pragma once

// ============================================================================
// CẤU HÌNH HỆ THỐNG & CHẾ ĐỘ KIỂM THỬ TỪNG BƯỚC (STEP-BY-STEP BRING-UP)
// ============================================================================

// Chọn chế độ chạy thử nghiệm từng phần khi ráp linh kiện (đổi số và nạp lại):
// 0 = Chạy toàn bộ quy trình (FSM: Wi-Fi -> Server -> RC522 -> OV3660 -> FastAPI -> ST7796S)
// 1 = Giai đoạn 1: Test ESP32-S3, Serial, PSRAM & Wi-Fi + Ping FastAPI
// 2 = Giai đoạn 2: Test màn hình TFT ST7796S 480x320 (Đỏ/Lục/Lam/Trắng/Đen, chữ & 6 trạng thái)
// 3 = Giai đoạn 3: Test đầu đọc RC522 (đọc thẻ & ghi MSSV qua Serial Monitor)
// 4 = Giai đoạn 4: Test camera OV3660 (khởi tạo & chụp ảnh JPEG vào PSRAM)
#define SYSTEM_RUN_MODE 0

// Thông tin kết nối Wi-Fi (Sửa lại theo mạng Wi-Fi phòng thực hành / laptop hotspot)
#define WIFI_SSID       "YOUR_WIFI_SSID"
#define WIFI_PASSWORD   "YOUR_WIFI_PASSWORD"
#define WIFI_TIMEOUT_MS 15000

// Địa chỉ Backend FastAPI (Chạy ipconfig trên Windows để lấy IPv4 của laptop)
#define SERVER_BASE_URL       "http://192.168.1.100:8000"
#define API_PING_PATH         "/api/v1/attendance/esp32/status"
#define API_PRECHECK_PATH     "/api/v1/attendance/esp32/precheck"
#define API_VERIFY_PATH       "/api/v1/attendance/esp32/verify"
#define API_HEARTBEAT_PATH    "/api/v1/devices/heartbeat"
#define API_DEVICE_EVENT_PATH "/api/v1/devices/events"
#define API_RFID_JOB_BASE     "/api/v1/rfid/esp32/jobs"

// Mã định danh & khóa xác thực thiết bị (để trống nếu chưa bật khóa API trên Backend)
#define DEVICE_CODE           "DEV_ESP32_S3"
#define DEVICE_API_KEY        ""
#define FIRMWARE_VERSION      "2.2.1"

// Thời gian timeout HTTP (ms) - đủ cho AI YuNet + SFace xử lý
#define HTTP_TIMEOUT_MS       10000

// Thời gian FSM chuẩn hóa cho vận hành thực tế (ms)
#define STUDENT_INFO_DISPLAY_MS   2000   // Hiển thị thông tin sinh viên: 2 giây
#define CAMERA_PREPARE_MS         5000   // Đếm ngược chuẩn bị chụp ảnh lần đầu: 5 giây
#define CAMERA_RETRY_PREPARE_MS   3000   // Đếm ngược trước mỗi lần chụp lại: 3 giây
#define MAX_CAPTURE_ATTEMPTS      3      // Tổng cộng tối đa 3 lần chụp (1 chính + 2 chụp lại)
#define SUCCESS_DISPLAY_MS        7000   // Điểm danh thành công: 7 giây
#define LATE_DISPLAY_MS           7000   // Điểm danh đi muộn: 7 giây
#define DUPLICATE_DISPLAY_MS      7000   // Điểm danh trùng: 7 giây
#define FAILED_DISPLAY_MS         10000  // Điểm danh thất bại: 10 giây
#define WRITE_SUCCESS_DISPLAY_MS  7000   // Cấp thẻ thành công: 7 giây
#define WRITE_FAILED_DISPLAY_MS   10000  // Cấp thẻ thất bại: 10 giây
#define WRITE_CARD_TIMEOUT_MS     30000  // Chờ đặt thẻ trắng: tối đa 30 giây
#define RESULT_DISPLAY_MS         7000
