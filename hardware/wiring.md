# SƠ ĐỒ KẾT NỐI PHẦN CỨNG IOT (ESP32-S3-N16R8 + OV3660 + RC522 + ST7789)

Tài liệu này mô tả cấu hình phần cứng đã chốt và bảng nối chân GPIO tham chiếu trong [pin_config.h](esp32/IoT_Attendance_System/include/pin_config.h).

> **CẢNH BÁO AN TOÀN TRƯỚC KHI CẤP NGUỒN:**
> 1. Cả **RC522** và **ST7789** đều dùng nguồn **3.3V** (tuyệt đối **không** cấp nguồn 5V vào VCC của RC522).
> 2. Trên **ESP32-S3-N16R8**, các chân **GPIO 26–37** dùng cho Flash & Octal PSRAM (OPI) — **không nối dây vào các chân này**.
> 3. Tránh chân USB D-/D+ (`19, 20`), UART0 (`43, 44`) và chân strapping boot (`0, 3, 45, 46`).
> 4. Pinout Camera OV3660 bên dưới là cấu hình tham chiếu phổ biến trên dòng **ESP32-S3-WROOM-CAM (Freenove)**. Trước khi cắm dây thật, phải đối chiếu với sơ đồ chân in trên đúng bo mạch ESP32-S3 thực tế của bạn và cập nhật `include/pin_config.h`.

---

## 1. Danh sách linh kiện chính thức

| STT | Linh kiện | Thông số | Ghi chú |
|---|---|---|---|
| 1 | **ESP32-S3-N16R8** | 16MB Quad Flash + 8MB Octal PSRAM | Bộ điều khiển trung tâm & Wi-Fi |
| 2 | **Camera OV3660** | Cảm biến ảnh DVP, chụp JPEG VGA 640×480 | Đệm khung hình trong OPI PSRAM |
| 3 | **Đầu đọc NFC/RFID RC522** | 13.56MHz, giao tiếp SPI (3.3V) | Đọc/ghi MSSV tại Sector 1 Block 4 |
| 4 | **5 Thẻ trắng MIFARE Classic 1K** | 16 sector × 4 block (16 byte/block) | Lưu MSSV dạng ASCII tại Block 4 |
| 5 | **Màn hình TFT ST7789** | 1.54 inch, 240×240, SPI | Hiển thị 6 trạng thái điểm danh |

---

## 2. Bảng nối chân GPIO tham chiếu (`include/pin_config.h`)

### A. Trường hợp ST7789 loại 8 chân CÓ chân CS (`TFT_PIN_CS = 38`, dùng chung bus SPI với RC522)

| Tín hiệu SPI | GPIO ESP32-S3 | Nối tới ST7789 | Nối tới RC522 |
|---|---|---|---|
| **SCK** | `GPIO 14` | `SCL` / `SCK` | `SCK` |
| **MOSI** | `GPIO 21` | `SDA` / `MOSI` | `MOSI` |
| **MISO** | `GPIO 47` | *(Không dùng)* | `MISO` |

### B. Trường hợp ST7789 loại 7 chân KHÔNG CÓ chân CS (`TFT_PIN_CS = -1`)
> Khi đặt `TFT_PIN_CS = -1` trong `pin_config.h`, firmware **tự động tách ST7789 sang bus `HSPI` riêng** để tránh xung đột dữ liệu SPI với RC522:
- **Bus riêng ST7789 (`HSPI`):** `SCK -> GPIO 38` (`TFT_SPI_SCK`), `MOSI/SDA -> GPIO 1` (`TFT_SPI_MOSI`).
- **Bus riêng RC522 (`SPI` mặc định):** `SCK -> GPIO 14`, `MOSI -> GPIO 21`, `MISO -> GPIO 47`.

### C. Chân điều khiển riêng ST7789 & RC522

| Thiết bị | Chân trên module | GPIO ESP32-S3 | Ghi chú |
|---|---|---|---|
| **ST7789** | `VCC` / `GND` | `3V3` / `GND` | Nguồn 3.3V |
| **ST7789** | `CS` | `GPIO 38` | Đặt `-1` nếu màn 7 chân không có CS |
| **ST7789** | `DC` (RS/A0) | `GPIO 39` | Data / Command |
| **ST7789** | `RES` (RST) | `GPIO 40` | Reset màn hình |
| **ST7789** | `BLK` (LED) | `GPIO 41` | Đèn nền (HIGH = sáng) |
| **RC522** | `3.3V` / `GND` | `3V3` / `GND` | **Bắt buộc dùng 3.3V** |
| **RC522** | `SDA` (SS/CS) | `GPIO 42` | Chip Select RC522 |
| **RC522** | `RST` | `GPIO 2` | Reset RC522 |

### D. Camera OV3660 (Tham chiếu dòng ESP32-S3-WROOM-CAM / Freenove)

| Chân Camera | `XCLK` | `SIOD` | `SIOC` | `VSYNC` | `HREF` | `PCLK` | `D7(Y9)` | `D6(Y8)` | `D5(Y7)` | `D4(Y6)` | `D3(Y5)` | `D2(Y4)` | `D1(Y3)` | `D0(Y2)` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **GPIO** | `15` | `4` | `5` | `6` | `7` | `13` | `16` | `17` | `18` | `12` | `10` | `8` | `9` | `11` |
