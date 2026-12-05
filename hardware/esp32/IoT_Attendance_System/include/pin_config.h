#pragma once

// ============================================================================
// SƠ ĐỒ CHÂN GPIO CHO ESP32-S3-N16R8 + OV3660 + RC522 + ST7789 (240x240)
// LƯU Ý QUAN TRỌNG:
// - Tuyệt đối KHÔNG dùng GPIO 26..37 trên N16R8 (đã dùng cho Flash & Octal PSRAM).
// - Tránh GPIO 19, 20 (USB D-/D+) và GPIO 43, 44 (UART0 Serial).
// - Kiểm tra lại ký hiệu chân trên bo mạch thực tế trước khi cấp nguồn!
// ============================================================================

// ----------------------------------------------------------------------------
// 1. CAMERA OV3660 (Chuẩn chân phổ biến trên bo ESP32-S3-N16R8-CAM / Freenove)
// Nếu dùng module OV3660 rời nối dây, chỉnh lại đúng chân bạn đã cắm.
// ----------------------------------------------------------------------------
#define CAM_PIN_PWDN   -1
#define CAM_PIN_RESET  -1
#define CAM_PIN_XCLK   15
#define CAM_PIN_SIOD    4   // SDA (SCCB)
#define CAM_PIN_SIOC    5   // SCL (SCCB)

#define CAM_PIN_D7     16   // Y9
#define CAM_PIN_D6     17   // Y8
#define CAM_PIN_D5     18   // Y7
#define CAM_PIN_D4     12   // Y6
#define CAM_PIN_D3     10   // Y5
#define CAM_PIN_D2      8   // Y4
#define CAM_PIN_D1      9   // Y3
#define CAM_PIN_D0     11   // Y2

#define CAM_PIN_VSYNC   6
#define CAM_PIN_HREF    7
#define CAM_PIN_PCLK   13

// ----------------------------------------------------------------------------
// 2. BUS SPI DÙNG CHUNG CHO MÀN HÌNH TFT ST7789 & ĐẦU ĐỌC THẺ RC522
// (Tách hoàn toàn khỏi các chân Camera 4..18 và PSRAM 26..37)
// ----------------------------------------------------------------------------
#define SHARED_SPI_SCK   14
#define SHARED_SPI_MOSI  21
#define SHARED_SPI_MISO  47

// ----------------------------------------------------------------------------
// 3. MÀN HÌNH TFT ST7789 1.54" 240x240 (SPI)
// Lưu ý: Nhiều màn ST7789 1.54" loại 7 chân KHÔNG có chân CS -> đặt TFT_PIN_CS = -1
//        Nếu màn loại 8 chân có chân CS -> nối vào GPIO 38 và giữ TFT_PIN_CS = 38.
// ----------------------------------------------------------------------------
#define TFT_PIN_CS       38   // Đặt -1 nếu module ST7789 không có chân CS
#define TFT_PIN_DC       39   // Data/Command (DC / RS / A0)
#define TFT_PIN_RST      40   // Reset (RES / RST)
#define TFT_PIN_BLK      41   // Backlight (BLK / LED), kéo mức HIGH để bật đèn nền
#define TFT_WIDTH       240
#define TFT_HEIGHT      240

// ----------------------------------------------------------------------------
// 4. ĐẦU ĐỌC THẺ NFC/RFID RC522 (SPI - Dùng nguồn 3.3V, KHÔNG cấp 5V!)
// ----------------------------------------------------------------------------
#define RC522_PIN_SS     42   // SDA / CS của RC522
#define RC522_PIN_RST     2   // RST của RC522
