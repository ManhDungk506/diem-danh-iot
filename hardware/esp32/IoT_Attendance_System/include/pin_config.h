#pragma once

// ============================================================================
// SƠ ĐỒ CHÂN GPIO THAM CHIẾU CHO ESP32-S3-N16R8 + OV3660 + RC522 + ST7789
// CẢNH BÁO AN TOÀN KHI RÁP PHẦN CỨNG THẬT:
// 1. Tuyệt đối KHÔNG dùng GPIO 26..37 trên N16R8 (Flash & Octal PSRAM).
// 2. Tránh GPIO 19, 20 (USB D-/D+), GPIO 43, 44 (UART0), GPIO 0, 3, 45, 46 (strapping).
// 3. Pinout camera OV3660 bên dưới là cấu hình tham chiếu phổ biến trên dòng
//    ESP32-S3-WROOM-CAM (kiểu Freenove). Nếu bạn dùng module OV3660 rời hoặc
//    bo ESP32-S3-CAM hãng khác, PHẢI kiểm tra sơ đồ chân thực tế trước khi cấp nguồn!
// ============================================================================

// ----------------------------------------------------------------------------
// 1. CAMERA OV3660 (Tham chiếu dòng ESP32-S3-WROOM-CAM / Freenove)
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
// 2. BUS SPI MẶC ĐỊNH CHO RC522 (và ST7789 nếu màn hình CÓ chân CS)
// ----------------------------------------------------------------------------
#define SHARED_SPI_SCK   14
#define SHARED_SPI_MOSI  21
#define SHARED_SPI_MISO  47

// ----------------------------------------------------------------------------
// 3. MÀN HÌNH TFT ST7789 1.54" 240x240 (SPI)
// - Nếu màn hình 8 chân CÓ chân CS: giữ TFT_PIN_CS = 38 (chia sẻ bus SPI với RC522).
// - Nếu màn hình 7 chân KHÔNG CÓ chân CS: đặt TFT_PIN_CS = -1.
//   Khi đó firmware tự động tách ST7789 sang bus SPI riêng (TFT_SPI_SCK=38,
//   TFT_SPI_MOSI=1) để không xung đột dữ liệu SPI với RC522!
// ----------------------------------------------------------------------------
#define TFT_PIN_CS       38   // Đặt -1 nếu module ST7789 loại 7 chân không có CS
#define TFT_PIN_DC       39   // Data/Command (DC / RS / A0)
#define TFT_PIN_RST      40   // Reset (RES / RST)
#define TFT_PIN_BLK      41   // Backlight (BLK / LED), kéo mức HIGH để bật đèn nền
#define TFT_SPI_SCK      38   // Chỉ dùng khi TFT_PIN_CS < 0 (tách bus SPI riêng)
#define TFT_SPI_MOSI      1   // Chỉ dùng khi TFT_PIN_CS < 0 (tách bus SPI riêng)
#define TFT_WIDTH       240
#define TFT_HEIGHT      240

// ----------------------------------------------------------------------------
// 4. ĐẦU ĐỌC THẺ NFC/RFID RC522 (SPI - BẮT BUỘC NGUỒN 3.3V, KHÔNG CẤP 5V!)
// ----------------------------------------------------------------------------
#define RC522_PIN_SS     42   // SDA / CS của RC522
#define RC522_PIN_RST     2   // RST của RC522
