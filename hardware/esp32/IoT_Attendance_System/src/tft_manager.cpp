#include "tft_manager.h"
#include "pin_config.h"
#include <vector>
#include "attendance_font.h"
#include <Adafruit_GFX.h>
#include <Adafruit_ST77xx.h>

// Bảng màu RGB565 cho màn hình TFT 320x480
#define COLOR_BG_DARK      0x0841  // Xám xanh đậm
#define COLOR_HEADER_BLUE  0x0319  // Xanh dương đậm
#define COLOR_CYAN         0x07FF
#define COLOR_GREEN_OK     0x05E6  // Xanh lá đậm vừa
#define COLOR_AMBER_WARN   0xFD20  // Vàng cam
#define COLOR_RED_ERR      0xC800  // Đỏ cảnh báo
#define COLOR_WHITE        0xFFFF
#define COLOR_TEXT_MUTED   0xBDF7

// Use the panel's native address range without the ST7789 240x320 offsets.
class AttendanceDisplay : public Adafruit_ST77xx {
public:
    explicit AttendanceDisplay(SPIClass* bus)
        : Adafruit_ST77xx(TFT_WIDTH, TFT_HEIGHT, bus, TFT_PIN_CS, TFT_PIN_DC, TFT_PIN_RST) {}

    void init() {
        spiMode = TFT_PIN_CS < 0 ? SPI_MODE3 : SPI_MODE0;
        begin();
        sendCommand(ST77XX_SWRESET);
        delay(150);
        sendCommand(ST77XX_SLPOUT);
        delay(120);

        const uint8_t rgb565 = 0x55;
        const uint8_t bgr = 0x08;
        const uint8_t orientation = ST77XX_MADCTL_MX | bgr;
        sendCommand(ST77XX_COLMOD, &rgb565, 1);
        sendCommand(ST77XX_MADCTL, &orientation, 1);
        invertDisplay(false);
        sendCommand(ST77XX_NORON);
        fillScreen(COLOR_BG_DARK);
        enableDisplay(true);
    }
};

static AttendanceDisplay* tft = nullptr;
static constexpr size_t extraCount = sizeof(extraGlyphs) / sizeof(extraGlyphs[0]);
static constexpr uint8_t ellipsis = 95 + extraCount - 1;

// Mỗi phần tử là một ký tự hiển thị, kể cả khi UTF-8 dùng nhiều byte.
static std::vector<uint8_t> glyph_indices(const String& text) {
    std::vector<uint8_t> indices;
    indices.reserve(text.length());
    const char* cursor = text.c_str();
    while (*cursor) {
        const char* start = cursor++;
        const uint8_t first = *start;
        if (first < 128) {
            indices.push_back(first >= 32 && first <= 126 ? first - 32 : 0);
            continue;
        }
        while ((*cursor & 0xc0) == 0x80) ++cursor;
        uint8_t index = '?' - 32;
        for (size_t i = 0; i < extraCount; ++i) {
            if (strlen(extraGlyphs[i]) == size_t(cursor - start) &&
                !memcmp(start, extraGlyphs[i], cursor - start)) {
                index = 95 + i;
                break;
            }
        }
        indices.push_back(index);
    }
    return indices;
}

static void draw_text(const String& text, int baseline, uint16_t color,
                      const Font& font = bodyFont, int lines = 1) {
    const auto indices = glyph_indices(text);
    const int margin = 20;
    const int available = TFT_WIDTH - 2 * margin;
    size_t start = 0;
    while (start < indices.size() && lines > 0) {
        size_t end = start;
        size_t space = start;
        int width = 0;
        while (end < indices.size()) {
            const Glyph& glyph = font.glyphs[indices[end]];
            if (width + glyph.advance > available) break;
            if (indices[end] == 0) space = end;
            width += glyph.advance;
            ++end;
        }
        const bool clipped = end < indices.size() && lines == 1;
        if (clipped) {
            while (end > start && width + font.glyphs[ellipsis].advance > available)
                width -= font.glyphs[indices[--end]].advance;
        } else if (end < indices.size() && indices[end] != 0 && space > start) {
            end = space;
        }

        int x = margin;
        for (size_t i = start; i < end + clipped; ++i) {
            const Glyph& glyph = font.glyphs[i == end ? ellipsis : indices[i]];
            if (glyph.height)
                tft->drawBitmap(x + glyph.left, baseline + glyph.top,
                                font.pixels + glyph.offset, glyph.width, glyph.height, color);
            x += glyph.advance;
        }
        start = end;
        while (start < indices.size() && indices[start] == 0) ++start;
        baseline += 30;
        --lines;
    }
}

static void draw_header(uint16_t color, const String& title) {
    tft->fillScreen(COLOR_BG_DARK);
    tft->fillRect(0, 0, TFT_WIDTH, 76, color);
    draw_text(title, 48, COLOR_WHITE, headingFont);
}

static void draw_card(int y, int h, uint16_t border_color) {
    tft->fillRoundRect(10, y, TFT_WIDTH - 20, h, 8, 0x10A2);
    tft->drawRoundRect(10, y, TFT_WIDTH - 20, h, 8, border_color);
}

void tft_init(SPIClass* spi_bus) {
    if (TFT_PIN_BLK >= 0) {
        pinMode(TFT_PIN_BLK, OUTPUT);
        digitalWrite(TFT_PIN_BLK, HIGH); // Bật đèn nền
    }

    static AttendanceDisplay display(spi_bus);
    tft = &display;
    tft->init();
    Serial.println("[TFT] Khoi tao man hinh TFT 320x480 thanh cong.");
}

void tft_show_boot(const String& subtitle) {
    if (!tft) return;
    draw_header(COLOR_HEADER_BLUE, "IOT ATTENDANCE");
    draw_card(130, 230, COLOR_CYAN);

    draw_text("KHỞI ĐỘNG...", 192, COLOR_CYAN, headingFont);
    draw_text(subtitle, 245, COLOR_WHITE, bodyFont, 2);
    draw_text("ESP32-S3 / OV3660 / NFC", 322, COLOR_TEXT_MUTED);
}

void tft_show_wifi_setup(const String& password) {
    if (!tft) return;
    draw_header(COLOR_HEADER_BLUE, "CẤU HÌNH WI-FI");
    draw_card(90, 320, COLOR_CYAN);
    draw_text("Kết nối điện thoại với", 138, COLOR_TEXT_MUTED);
    draw_text("Attendance-Setup", 181, COLOR_WHITE, bodyFont);
    draw_text("Mật khẩu", 228, COLOR_TEXT_MUTED);
    draw_text(password, 265, COLOR_CYAN, bodyFont);
    draw_text("Mở trình duyệt", 324, COLOR_TEXT_MUTED);
    draw_text("192.168.4.1", 367, COLOR_WHITE, bodyFont);
}

void tft_show_paused() {
    if (!tft) return;
    draw_header(COLOR_HEADER_BLUE, "IOT ATTENDANCE");
    draw_card(130, 230, COLOR_AMBER_WARN);
    draw_text("TẠM DỪNG", 192, COLOR_AMBER_WARN, headingFont);
    draw_text("Kiểm tra Attendance Enable trên Blynk", 245, COLOR_WHITE, bodyFont, 3);
}

void tft_show_ready(const String& session_info) {
    if (!tft) return;
    draw_header(COLOR_HEADER_BLUE, "01. SẴN SÀNG");
    draw_card(106, 300, COLOR_CYAN);
    if (session_info.length()) {
        draw_text("QUÉT THẺ SV", 156, COLOR_CYAN, headingFont);
        draw_text("Đưa thẻ NFC vào RC522", 204, COLOR_WHITE);
        draw_text("và nhìn thẳng camera", 240, COLOR_WHITE);
        draw_text(session_info, 294, COLOR_AMBER_WARN, bodyFont, 4);
    } else {
        draw_text("CHỜ BUỔI HỌC", 180, COLOR_CYAN, headingFont);
        draw_text("Chưa có lớp mở điểm danh", 240, COLOR_WHITE, bodyFont, 2);
    }
    draw_text("Wi-Fi & Server: SẴN SÀNG", 440, COLOR_TEXT_MUTED);
}

void tft_show_camera_test(const String& message, bool saved) {
    if (!tft) return;
    draw_header(saved ? COLOR_GREEN_OK : COLOR_HEADER_BLUE, "TEST ẢNH");
    draw_card(106, 300, COLOR_CYAN);
    draw_text(message, 172, COLOR_CYAN, headingFont, 2);
    draw_text(saved ? "Xem ảnh trên Dashboard" : "Nhìn thẳng vào camera", 257, COLOR_WHITE);
    draw_text("Không ghi điểm danh", 324, COLOR_AMBER_WARN);
}

void tft_show_card_issue(const String& mssv, const String& uid) {
    if (!tft) return;
    const bool done = uid.length() > 0;
    draw_header(done ? COLOR_GREEN_OK : COLOR_HEADER_BLUE, done ? "ĐÃ CẤP THẺ" : "CẤP THẺ SV");
    draw_card(110, 280, COLOR_CYAN);
    draw_text("MSSV: " + mssv, 166, COLOR_CYAN, bodyFont, 2);
    if (done) {
        draw_text("UID: " + uid, 246, COLOR_WHITE, bodyFont, 2);
        draw_text("Có thể lấy thẻ ra", 334, COLOR_TEXT_MUTED);
    } else {
        draw_text("Đặt thẻ trắng lên RC522", 252, COLOR_WHITE, bodyFont, 2);
        draw_text("Giữ thẻ đến khi báo kết quả", 324, COLOR_AMBER_WARN, bodyFont, 2);
    }
}

void tft_show_verifying(const String& mssv) {
    if (!tft) return;
    draw_header(COLOR_AMBER_WARN, "02. ĐANG XÁC MINH");
    draw_card(116, 260, COLOR_AMBER_WARN);
    draw_text("MSSV:", 174, COLOR_WHITE, headingFont);
    draw_text(mssv, 228, COLOR_AMBER_WARN, headingFont);
    draw_text("Đang chụp ảnh, gửi AI", 300, COLOR_WHITE);
    draw_text("Giữ nguyên tư thế", 336, COLOR_WHITE);
}

void tft_show_success(const String& mssv, const String& student_name, float score) {
    if (!tft) return;
    draw_header(COLOR_GREEN_OK, "03. THÀNH CÔNG");
    draw_card(112, 296, COLOR_GREEN_OK);
    draw_text("ĐIỂM DANH OK!", 168, 0x07E0, headingFont);
    draw_text(mssv, 232, COLOR_WHITE, headingFont);
    draw_text(student_name, 284, COLOR_CYAN, bodyFont, 2);
    draw_text("Độ khớp AI: " + String(score * 100.0f, 2) + "%", 360, COLOR_TEXT_MUTED);
}

void tft_show_failed(const String& error_title, const String& mssv, const String& reason) {
    if (!tft) return;
    draw_header(COLOR_RED_ERR, "04. THẤT BẠI");
    draw_card(112, 308, COLOR_RED_ERR);
    draw_text(error_title, 168, 0xF800, headingFont);
    if (mssv.length()) draw_text("MSSV: " + mssv, 226, COLOR_WHITE);
    draw_text(reason, 272, COLOR_TEXT_MUTED, bodyFont, 5);
}

void tft_show_already_attended(const String& mssv, const String& student_name) {
    if (!tft) return;
    draw_header(COLOR_AMBER_WARN, "05. ĐÃ ĐIỂM DANH");
    draw_card(112, 288, COLOR_AMBER_WARN);
    draw_text("ĐÃ CÓ MẶT!", 172, COLOR_AMBER_WARN, headingFont);
    draw_text(mssv, 236, COLOR_WHITE, headingFont);
    draw_text(student_name, 286, COLOR_TEXT_MUTED, bodyFont, 2);
    draw_text("Không ghi trùng lặp", 360, COLOR_TEXT_MUTED);
}

void tft_show_connection_error(const String& reason) {
    if (!tft) return;
    draw_header(COLOR_RED_ERR, "06. LỖI KẾT NỐI");
    draw_card(112, 296, COLOR_RED_ERR);
    draw_text("MẤT KẾT NỐI!", 172, 0xF800, headingFont);
    draw_text(reason, 220, COLOR_WHITE, bodyFont, 5);
    draw_text("Kiểm tra Wi-Fi và API", 376, COLOR_TEXT_MUTED);
}

void tft_run_demo_cycle() {
    tft_show_ready("SES_IOT101_ACTIVE");
    delay(2000);
    tft_show_verifying("22123456");
    delay(1500);
    tft_show_success("22123456", "Nguyễn Hoàng Long", 0.78f);
    delay(2000);
    tft_show_failed("THẺ KHÔNG HỢP LỆ", "22123456", "Không tìm thấy sinh viên có MSSV: 22123456");
    delay(2000);
    tft_show_already_attended("22123456", "Nguyễn Hoàng Long");
    delay(2000);
    tft_show_connection_error("Không kết nối được tới FastAPI");
    delay(2000);
}
