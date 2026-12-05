# SƠ ĐỒ KẾT NỐI PHẦN CỨNG IOT (ESP32-S3-N16R8 + OV3660 + RC522 + ST7789)

Tài liệu này mô tả cấu hình phần cứng đã chốt và bảng nối chân GPIO mặc định được khai báo trong [pin_config.h](esp32/IoT_Attendance_System/include/pin_config.h).

> **CẢNH BÁO AN TOÀN TRƯỚC KHI CẤP NGUỒN:**
> 1. Cả **RC522** và **ST7789** đều dùng mức logic **3.3V** (tuyệt đối **không** cấp nguồn 5V vào chân VCC của RC522 để tránh cháy chip).
> 2. Trên mạch **ESP32-S3-N16R8**, các chân **GPIO 26–37** dùng cho Flash và Octal PSRAM (OPI) — **không được nối dây vào các chân này**.
> 3. Trước khi cắm dây ngày mai, hãy đối chiếu lại sơ đồ chân in trên mặt bo mạch ESP32-S3 thực tế của bạn và chỉnh trong `include/pin_config.h` nếu cần.

---

## 1. Danh sách linh kiện chính

| STT | Linh kiện | Thông số | Ghi chú |
|---|---|---|---|
| 1 | **ESP32-S3-N16R8** | 16MB Flash + 8MB Octal PSRAM | Bộ điều khiển trung tâm & Wi-Fi |
| 2 | **Camera OV3660** | Cảm biến ảnh JPEG qua giao tiếp DVP | Chụp khuôn mặt độ phân giải VGA (640×480) |
| 3 | **Đầu đọc NFC/RFID RC522** | Tần số 13.56MHz, giao tiếp SPI | Đọc/ghi MSSV trên thẻ trắng MIFARE 1K |
| 4 | **Màn hình TFT ST7789** | 1.54 inch, độ phân giải 240×240, SPI | Hiển thị 6 trạng thái điểm danh |

---

## 2. Bảng nối chân GPIO mặc định (`include/pin_config.h`)

### A. Bus SPI dùng chung (ST7789 + RC522)

| Tín hiệu SPI | GPIO ESP32-S3 | Nối tới ST7789 | Nối tới RC522 |
|---|---|---|---|
| **SCK** | `GPIO 14` | `SCL` / `SCK` | `SCK` |
| **MOSI** | `GPIO 21` | `SDA` / `MOSI` | `MOSI` |
| **MISO** | `GPIO 47` | *(Không dùng)* | `MISO` |

### B. Chân điều khiển riêng cho màn hình ST7789 1.54" (240×240)

| Chân trên ST7789 | GPIO ESP32-S3 | Ghi chú |
|---|---|---|
| **VCC** | `3V3` | Nguồn 3.3V |
| **GND** | `GND` | Mass chung |
| **CS** | `GPIO 38` | Nếu màn loại 7 chân không có CS -> đặt `TFT_PIN_CS = -1` trong `pin_config.h` |
| **DC** (RS/A0) | `GPIO 39` | Chân chọn Data / Command |
| **RES** (RST) | `GPIO 40` | Chân Reset |
| **BLK** (LED) | `GPIO 41` | Đèn nền (kéo HIGH để bật) |

### C. Chân điều khiển riêng cho đầu đọc RC522

| Chân trên RC522 | GPIO ESP32-S3 | Ghi chú |
|---|---|---|
| **3.3V** | `3V3` | **Bắt buộc dùng 3.3V** |
| **GND** | `GND` | Mass chung |
| **SDA (SS/CS)** | `GPIO 42` | Chip Select cho RC522 |
| **RST** | `GPIO 2` | Chân Reset |

### D. Camera OV3660 (Chuẩn chân trên bo ESP32-S3-N16R8-CAM / Freenove)

| Chân Camera | `XCLK` | `SIOD` | `SIOC` | `VSYNC` | `HREF` | `PCLK` | `D7(Y9)` | `D6(Y8)` | `D5(Y7)` | `D4(Y6)` | `D3(Y5)` | `D2(Y4)` | `D1(Y3)` | `D0(Y2)` |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| **GPIO** | `15` | `4` | `5` | `6` | `7` | `13` | `16` | `17` | `18` | `12` | `10` | `8` | `9` | `11` |
