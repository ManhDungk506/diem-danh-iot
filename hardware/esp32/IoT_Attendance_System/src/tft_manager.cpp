#include "tft_manager.h"
#include "pin_config.h"
#include <Adafruit_GFX.h>
#include <Adafruit_ST7789.h>

// Bảng màu RGB565 cho màn hình ST7789 240x240
#define COLOR_BG_DARK      0x0841  // Xám xanh đậm
#define COLOR_HEADER_BLUE  0x0319  // Xanh dương đậm
#define COLOR_CYAN         0x07FF
#define COLOR_GREEN_OK     0x05E6  // Xanh lá đậm vừa
#define COLOR_AMBER_WARN   0xFD20  // Vàng cam
#define COLOR_RED_ERR      0xC800  // Đỏ cảnh báo
#define COLOR_WHITE        0xFFFF
#define COLOR_TEXT_MUTED   0xBDF7

static Adafruit_ST7789* tft = nullptr;
#if TFT_PIN_CS < 0
static SPIClass tft_dedicated_spi(HSPI);
#endif

// Hàm phụ trợ cắt chuỗi để không tràn màn hình 240px
static String truncate_text(const String& text, size_t max_len) {
    if (text.length() <= max_len) return text;
    return text.substring(0, max_len - 2) + "..";
}

// Vẽ thanh tiêu đề trên cùng (chiều cao 42px)
static void draw_header(uint16_t bg_color, const String& title) {
    tft->fillScreen(COLOR_BG_DARK);
    tft->fillRect(0, 0, TFT_WIDTH, 42, bg_color);
    tft->setTextWrap(false);
    tft->setTextColor(COLOR_WHITE);
    tft->setTextSize(2);
    tft->setCursor(10, 13);
    tft->print(truncate_text(title, 18));
}

// Vẽ thẻ thông tin khung bo góc
static void draw_card(int y, int h, uint16_t border_color, uint16_t fill_color = 0x10A2) {
    tft->fillRoundRect(10, y, TFT_WIDTH - 20, h, 8, fill_color);
    tft->drawRoundRect(10, y, TFT_WIDTH - 20, h, 8, border_color);
}

void tft_init(SPIClass* spi_bus) {
    if (TFT_PIN_BLK >= 0) {
        pinMode(TFT_PIN_BLK, OUTPUT);
        digitalWrite(TFT_PIN_BLK, HIGH); // Bật đèn nền
    }

    if (tft == nullptr) {
#if TFT_PIN_CS < 0
        // Màn hình không có CS không thể chia sẻ bus SPI với RC522 -> dùng bus HSPI riêng
        tft_dedicated_spi.begin(TFT_SPI_SCK, -1, TFT_SPI_MOSI, -1);
        tft = new Adafruit_ST7789(&tft_dedicated_spi, TFT_PIN_CS, TFT_PIN_DC, TFT_PIN_RST);
        Serial.println("[TFT] Che do khong CS: su dung bus HSPI tach biet khoi RC522.");
#else
        tft = new Adafruit_ST7789(spi_bus, TFT_PIN_CS, TFT_PIN_DC, TFT_PIN_RST);
#endif
    }

#if TFT_PIN_CS < 0
    // Module ST7789 7 chân không có CS thường dùng SPI_MODE3
    tft->init(TFT_WIDTH, TFT_HEIGHT, SPI_MODE3);
#else
    tft->init(TFT_WIDTH, TFT_HEIGHT);
#endif

    tft->setRotation(2); // Xoay chiều hiển thị phù hợp (0..3 tùy hướng lắp)
    tft->fillScreen(COLOR_BG_DARK);
    Serial.println("[TFT] Khoi tao man hinh ST7789 240x240 thanh cong.");
}

void tft_show_boot(const String& subtitle) {
    if (!tft) return;
    draw_header(COLOR_HEADER_BLUE, "IOT ATTENDANCE");
    draw_card(65, 115, COLOR_CYAN);

    tft->setTextSize(2);
    tft->setTextColor(COLOR_CYAN);
    tft->setCursor(24, 85);
    tft->print("KHOI DONG...");

    tft->setTextSize(1);
    tft->setTextColor(COLOR_WHITE);
    tft->setCursor(24, 122);
    tft->print(truncate_text(subtitle, 30));

    tft->setTextColor(COLOR_TEXT_MUTED);
    tft->setCursor(24, 148);
    tft->print("ESP32-S3 + OV3660 + RC522");
}

// Trạng thái 01: SẴN SÀNG (Chờ quẹt thẻ)
void tft_show_ready(const String& session_info) {
    if (!tft) return;
    draw_header(COLOR_HEADER_BLUE, "01. SAN SANG");
    draw_card(58, 128, COLOR_CYAN);

    tft->setTextSize(2);
    tft->setTextColor(COLOR_CYAN);
    tft->setCursor(22, 76);
    tft->print("QUET THE SV");

    tft->setTextSize(1);
    tft->setTextColor(COLOR_WHITE);
    tft->setCursor(22, 112);
    tft->print("Dua the NFC vao RC522");
    tft->setCursor(22, 130);
    tft->print("va nhin thang camera");

    if (session_info.length() > 0) {
        tft->setTextColor(COLOR_AMBER_WARN);
        tft->setCursor(22, 158);
        tft->print(truncate_text("Buoi: " + session_info, 30));
    }

    tft->setTextColor(COLOR_TEXT_MUTED);
    tft->setCursor(14, 212);
    tft->print("Wi-Fi & Server: SAN SANG");
}

// Trạng thái 02: ĐANG XÁC MINH
void tft_show_verifying(const String& mssv) {
    if (!tft) return;
    draw_header(COLOR_AMBER_WARN, "02. DANG XAC MINH");
    draw_card(58, 130, COLOR_AMBER_WARN);

    tft->setTextSize(2);
    tft->setTextColor(COLOR_WHITE);
    tft->setCursor(22, 75);
    tft->print("MSSV:");
    tft->setTextColor(COLOR_AMBER_WARN);
    tft->setCursor(22, 102);
    tft->print(truncate_text(mssv, 15));

    tft->setTextSize(1);
    tft->setTextColor(COLOR_WHITE);
    tft->setCursor(22, 142);
    tft->print("Dang chup anh & gui AI...");
    tft->setCursor(22, 160);
    tft->print("Vui long giu nguyen tu the");
}

// Trạng thái 03: ĐIỂM DANH THÀNH CÔNG
void tft_show_success(const String& mssv, const String& student_name, float score) {
    if (!tft) return;
    draw_header(COLOR_GREEN_OK, "03. THANH CONG");
    draw_card(56, 148, COLOR_GREEN_OK);

    tft->setTextSize(2);
    tft->setTextColor(0x07E0); // Bright green
    tft->setCursor(22, 72);
    tft->print("DIEM DANH OK!");

    tft->setTextSize(2);
    tft->setTextColor(COLOR_WHITE);
    tft->setCursor(22, 104);
    tft->print(truncate_text(mssv, 15));

    tft->setTextSize(1);
    tft->setTextColor(COLOR_CYAN);
    tft->setCursor(22, 138);
    tft->print(truncate_text(student_name, 30));

    tft->setTextColor(COLOR_TEXT_MUTED);
    tft->setCursor(22, 168);
    tft->printf("Do khop AI: %.2f%%", score * 100.0f);
}

// Trạng thái 04: XÁC MINH THẤT BẠI (Sai khuôn mặt, thẻ không hợp lệ, lỗi camera...)
void tft_show_failed(const String& error_title, const String& mssv, const String& reason) {
    if (!tft) return;
    draw_header(COLOR_RED_ERR, "04. THAT BAI");
    draw_card(56, 154, COLOR_RED_ERR);

    tft->setTextSize(2);
    tft->setTextColor(0xF800);
    tft->setCursor(20, 72);
    tft->print(truncate_text(error_title, 16));

    if (mssv.length() > 0) {
        tft->setTextSize(1);
        tft->setTextColor(COLOR_WHITE);
        tft->setCursor(20, 105);
        tft->print("MSSV: " + truncate_text(mssv, 24));
    }

    tft->setTextWrap(true);
    tft->setTextSize(1);
    tft->setTextColor(COLOR_TEXT_MUTED);
    tft->setCursor(20, 130);
    tft->print(truncate_text(reason, 75));
    tft->setTextWrap(false);
}

// Trạng thái 05: ĐÃ ĐIỂM DANH (Chống ghi nhận trùng)
void tft_show_already_attended(const String& mssv, const String& student_name) {
    if (!tft) return;
    draw_header(COLOR_AMBER_WARN, "05. DA DIEM DANH");
    draw_card(56, 144, COLOR_AMBER_WARN);

    tft->setTextSize(2);
    tft->setTextColor(COLOR_AMBER_WARN);
    tft->setCursor(20, 74);
    tft->print("DA CO MAT!");

    tft->setTextSize(2);
    tft->setTextColor(COLOR_WHITE);
    tft->setCursor(20, 106);
    tft->print(truncate_text(mssv, 15));

    tft->setTextSize(1);
    tft->setTextColor(COLOR_TEXT_MUTED);
    tft->setCursor(20, 140);
    tft->print(truncate_text(student_name, 30));

    tft->setCursor(20, 166);
    tft->print("Khong ghi nhan trung lap");
}

// Trạng thái 06: LỖI KẾT NỐI (Mất Wi-Fi hoặc mất kết nối server)
void tft_show_connection_error(const String& reason) {
    if (!tft) return;
    draw_header(COLOR_RED_ERR, "06. LOI KET NOI");
    draw_card(56, 148, COLOR_RED_ERR);

    tft->setTextSize(2);
    tft->setTextColor(0xF800);
    tft->setCursor(20, 74);
    tft->print("MAT KET NOI!");

    tft->setTextWrap(true);
    tft->setTextSize(1);
    tft->setTextColor(COLOR_WHITE);
    tft->setCursor(20, 112);
    tft->print(truncate_text(reason, 75));
    tft->setTextWrap(false);

    tft->setTextColor(COLOR_TEXT_MUTED);
    tft->setCursor(20, 174);
    tft->print("Kiem tra Wi-Fi / FastAPI");
}

void tft_run_demo_cycle() {
    tft_show_ready("SES_IOT101_ACTIVE");
    delay(2000);
    tft_show_verifying("22123456");
    delay(1500);
    tft_show_success("22123456", "Nguyen Hoang Long", 0.78f);
    delay(2000);
    tft_show_failed("SAI KHUON MAT", "22123456", "Diem khop 0.25 < nguong 0.48");
    delay(2000);
    tft_show_already_attended("22123456", "Nguyen Hoang Long");
    delay(2000);
    tft_show_connection_error("Khong ket noi duoc toi FastAPI server");
    delay(2000);
}
