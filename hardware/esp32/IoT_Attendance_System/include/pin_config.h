#pragma once

// ============================================================================
// SƠ ĐỒ CHÂN GPIO CHO ESP32-S3-N16R8 + OV3660 + RC522 + TFT ST7796S 4.0"
// CẢNH BÁO AN TOÀN KHI RÁP PHẦN CỨNG THẬT:
// 1. Tuyệt đối KHÔNG dùng GPIO 26..37 trên N16R8 (Flash & Octal PSRAM).
// 2. Tránh GPIO 19, 20 (USB D-/D+), GPIO 43, 44 (UART0), GPIO 0, 3, 45, 46 (strapping).
// 3. Pinout camera OV3660 bên dưới là cấu hình đã kiểm thử trên bo ESP32-S3-N16R8.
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
// 3. MÀN HÌNH TFT 4.0" SPI 480x320 V1.1 - DRIVER ST7796S (TFT_eSPI, 14 CHÂN)
// - Chia sẻ bus SPI với RC522 (SCLK=14, MOSI=21), dùng CS riêng (TFT=38, RC522=42).
// - TFT_MISO = -1 (không nối SDO của TFT vào GPIO47 để tránh xung đột MISO RC522).
// - TFT_BL = -1 (LED đèn nền cấp nguồn riêng, chưa điều khiển bằng GPIO).
// - Không sử dụng cảm ứng điện trở (T_*) và thẻ nhớ SD (SD_*).
// - Độ phân giải gốc 320x480, xoay ngang (rotation=1) thành 480x320.
// ----------------------------------------------------------------------------
#define TFT_PIN_CS       38   // TFT_CS (riêng biệt với RC522_PIN_SS=42)
#define TFT_PIN_DC       39   // TFT_DC / RS
#define TFT_PIN_RST      40   // TFT_RST / RESET
#define TFT_PIN_BL       -1   // TFT_BL = -1 (LED nền cấp nguồn riêng)
#define TFT_PIN_MISO     -1   // TFT_MISO = -1
#define TFT_LANDSCAPE_W 480   // Chiều rộng sau khi xoay ngang
#define TFT_LANDSCAPE_H 320   // Chiều cao sau khi xoay ngang
#define TFT_ROTATION      1   // 1 hoặc 3 cho chiều ngang 480x320

// ----------------------------------------------------------------------------
// 4. ĐẦU ĐỌC THẺ NFC/RFID RC522 (SPI - BẮT BUỘC NGUỒN 3.3V, KHÔNG CẤP 5V!)
// ----------------------------------------------------------------------------
#define RC522_PIN_SS     42   // SDA / CS của RC522
#define RC522_PIN_RST     2   // RST của RC522
