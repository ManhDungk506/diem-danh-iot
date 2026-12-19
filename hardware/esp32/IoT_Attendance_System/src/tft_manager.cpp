#include "tft_manager.h"
#include "pin_config.h"
#include <TFT_eSPI.h>
#include <soc/gpio_sig_map.h>

// Bảng màu RGB565 cho ST7796S 480x320 (hiển thị ngang)
#define COLOR_BLACK        0x0000
#define COLOR_BG_DARK      0x0841  // Nền tối xanh than
#define COLOR_CARD_BG      0x10A2  // Nền thẻ nội dung
#define COLOR_HEADER_BLUE  0x0319  // Xanh dương: sẵn sàng / đang xử lý
#define COLOR_CYAN         0x07FF
#define COLOR_GREEN_OK     0x05E6  // Xanh lá: thành công
#define COLOR_GREEN_PURE   0x07E0
#define COLOR_AMBER_WARN   0xC3E0  // Vàng cam: cảnh báo / đi muộn / trùng / chưa có phiên
#define COLOR_YELLOW       0xFFE0
#define COLOR_RED_ERR      0xB000  // Đỏ: thất bại / lỗi hệ thống
#define COLOR_RED_PURE     0xF800
#define COLOR_BLUE_PURE    0x001F
#define COLOR_WHITE        0xFFFF
#define COLOR_TEXT_MUTED   0xBDF7

static TFT_eSPI tft = TFT_eSPI();
static TFT_eSprite dyn_sprite = TFT_eSprite(&tft);
static bool s_tft_ready = false;
static bool s_sprite_ready = false;
static bool s_use_bgr = true;
static bool s_invert = false;
static uint8_t s_rotation = TFT_ROTATION;
static String s_last_render_key = "";
static int s_last_countdown_sec = -1;
static int s_last_cam_countdown_sec = -1;

static inline void end_tft_spi_idle() {
#if TFT_PIN_CS >= 0
    digitalWrite(TFT_PIN_CS, HIGH);
#endif
}

// Chuyển đổi UTF-8 tiếng Việt có dấu sang ASCII sạch để hiển thị đúng trên TFT_eSPI font 1
String tft_to_ascii_vi(const String& utf8) {
    struct ViMap { const char* u; char a; };
    static const ViMap kMap[] = {
        {"á",'a'},{"à",'a'},{"ả",'a'},{"ã",'a'},{"ạ",'a'},
        {"ă",'a'},{"ắ",'a'},{"ằ",'a'},{"ẳ",'a'},{"ẵ",'a'},{"ặ",'a'},
        {"â",'a'},{"ấ",'a'},{"ầ",'a'},{"ẩ",'a'},{"ẫ",'a'},{"ậ",'a'},
        {"Á",'A'},{"À",'A'},{"Ả",'A'},{"Ã",'A'},{"Ạ",'A'},
        {"Ă",'A'},{"Ắ",'A'},{"Ằ",'A'},{"Ẳ",'A'},{"Ẵ",'A'},{"Ặ",'A'},
        {"Â",'A'},{"Ấ",'A'},{"Ầ",'A'},{"Ẩ",'A'},{"Ẫ",'A'},{"Ậ",'A'},
        {"đ",'d'},{"Đ",'D'},
        {"é",'e'},{"è",'e'},{"ẻ",'e'},{"ẽ",'e'},{"ẹ",'e'},
        {"ê",'e'},{"ế",'e'},{"ề",'e'},{"ể",'e'},{"ễ",'e'},{"ệ",'e'},
        {"É",'E'},{"È",'E'},{"Ẻ",'E'},{"Ẽ",'E'},{"Ẹ",'E'},
        {"Ê",'E'},{"Ế",'E'},{"Ề",'E'},{"Ể",'E'},{"Ễ",'E'},{"Ệ",'E'},
        {"í",'i'},{"ì",'i'},{"ỉ",'i'},{"ĩ",'i'},{"ị",'i'},
        {"Í",'I'},{"Ì",'I'},{"Ỉ",'I'},{"Ĩ",'I'},{"Ị",'I'},
        {"ó",'o'},{"ò",'o'},{"ỏ",'o'},{"õ",'o'},{"ọ",'o'},
        {"ô",'o'},{"ố",'o'},{"ồ",'o'},{"ổ",'o'},{"ỗ",'o'},{"ộ",'o'},
        {"ơ",'o'},{"ớ",'o'},{"ờ",'o'},{"ở",'o'},{"ỡ",'o'},{"ợ",'o'},
        {"Ó",'O'},{"Ò",'O'},{"Ỏ",'O'},{"Õ",'O'},{"Ọ",'O'},
        {"Ô",'O'},{"Ố",'O'},{"Ồ",'O'},{"Ổ",'O'},{"Ỗ",'O'},{"Ộ",'O'},
        {"Ơ",'O'},{"Ớ",'O'},{"Ờ",'O'},{"Ở",'O'},{"Ỡ",'O'},{"Ợ",'O'},
        {"ú",'u'},{"ù",'u'},{"ủ",'u'},{"ũ",'u'},{"ụ",'u'},
        {"ư",'u'},{"ứ",'u'},{"ừ",'u'},{"ử",'u'},{"ữ",'u'},{"ự",'u'},
        {"Ú",'U'},{"Ù",'U'},{"Ủ",'U'},{"Ũ",'U'},{"Ụ",'U'},
        {"Ư",'U'},{"Ứ",'U'},{"Ừ",'U'},{"Ử",'U'},{"Ữ",'U'},{"Ự",'U'},
        {"ý",'y'},{"ỳ",'y'},{"ỷ",'y'},{"ỹ",'y'},{"ỵ",'y'},
        {"Ý",'Y'},{"Ỳ",'Y'},{"Ỷ",'Y'},{"Ỹ",'Y'},{"Ỵ",'Y'},
        {"—",'-'},{"–",'-'},{"•",'*'}
    };
    String out;
    out.reserve(utf8.length());
    size_t n = utf8.length();
    size_t i = 0;
    while (i < n) {
        unsigned char c = (unsigned char)utf8[i];
        if (c < 0x80) {
            if (c >= 0x20 && c < 0x7F) out += (char)c;
            else if (c == '\n' || c == '\r' || c == '\t') out += ' ';
            i++;
            continue;
        }
        bool matched = false;
        for (size_t k = 0; k < sizeof(kMap) / sizeof(kMap[0]); k++) {
            const char* u = kMap[k].u;
            size_t ulen = strlen(u);
            if (i + ulen <= n && memcmp(utf8.c_str() + i, u, ulen) == 0) {
                out += kMap[k].a;
                i += ulen;
                matched = true;
                break;
            }
        }
        if (!matched) {
            // Bỏ qua trọn ký tự UTF-8 đa byte không nằm trong bảng (ví dụ dấu thanh tổ hợp)
            if ((c & 0xE0) == 0xC0) i += 2;
            else if ((c & 0xF0) == 0xE0) i += 3;
            else if ((c & 0xF8) == 0xF0) i += 4;
            else i += 1;
        }
    }
    return out;
}

// Luôn giữ CS của RC522 ở mức HIGH trước mọi giao tiếp SPI với màn hình TFT
static inline void ensure_rc522_deselected() {
    pinMode(RC522_PIN_SS, OUTPUT);
    digitalWrite(RC522_PIN_SS, HIGH);
}

static void apply_madctl_color_order() {
    ensure_rc522_deselected();
    uint8_t color_bit = s_use_bgr ? TFT_MAD_BGR : TFT_MAD_RGB;
    uint8_t madctl = TFT_MAD_MV | color_bit;
    switch (s_rotation & 3) {
        case 0: madctl = TFT_MAD_MX | color_bit; break;
        case 1: madctl = TFT_MAD_MV | color_bit; break;
        case 2: madctl = TFT_MAD_MY | color_bit; break;
        case 3: madctl = TFT_MAD_MX | TFT_MAD_MY | TFT_MAD_MV | color_bit; break;
    }
    tft.startWrite();
    tft.writecommand(TFT_MADCTL);
    tft.writedata(madctl);
    tft.endWrite();
}

static String truncate_text(const String& text, size_t max_len) {
    String clean = tft_to_ascii_vi(text);
    if (clean.length() <= max_len) return clean;
    if (max_len <= 2) return clean.substring(0, max_len);
    return clean.substring(0, max_len - 2) + "..";
}

// In nhiều dòng gọn gàng bên trong card mà không tràn viền
static void draw_wrapped_lines(
    int x,
    int y,
    int line_h,
    const String& text,
    size_t chars_per_line,
    uint8_t max_lines,
    uint16_t fg_color,
    uint16_t bg_color = COLOR_CARD_BG
) {
    String clean = tft_to_ascii_vi(text);
    clean.trim();
    tft.setTextColor(fg_color, bg_color);
    size_t pos = 0;
    uint8_t line = 0;
    while (pos < clean.length() && line < max_lines) {
        size_t remaining = clean.length() - pos;
        size_t take = (remaining > chars_per_line) ? chars_per_line : remaining;
        if (remaining > chars_per_line && line + 1 < max_lines) {
            int last_space = clean.lastIndexOf(' ', pos + take);
            if (last_space > (int)pos + 6) {
                take = (size_t)(last_space - pos);
            }
        }
        String chunk = clean.substring(pos, pos + take);
        chunk.trim();
        if (line + 1 == max_lines && pos + take < clean.length()) {
            chunk = truncate_text(chunk + "...", chars_per_line);
        }
        tft.setCursor(x, y + (int)line * line_h);
        tft.print(chunk);
        pos += take;
        while (pos < clean.length() && clean[pos] == ' ') pos++;
        line++;
    }
}

static void draw_header(uint16_t bg_color, const String& title, const String& badge = "") {
    ensure_rc522_deselected();
    int w = tft.width();
    tft.fillScreen(COLOR_BG_DARK);
    tft.fillRect(0, 0, w, 56, bg_color);
    tft.setTextWrap(false);
    tft.setTextFont(1);
    tft.setTextColor(COLOR_WHITE, bg_color);
    tft.setTextSize(3);
    tft.setCursor(18, 16);
    tft.print(truncate_text(title, badge.length() > 0 ? 18 : 24));

    if (badge.length() > 0) {
        tft.setTextSize(2);
        int bx = w - (int)badge.length() * 12 - 16;
        if (bx < 310) bx = 310;
        tft.setCursor(bx, 20);
        tft.print(truncate_text(badge, 12));
    }
}

static void draw_card(int y, int h, uint16_t border_color, uint16_t fill_color = COLOR_CARD_BG) {
    int w = tft.width();
    tft.fillRoundRect(18, y, w - 36, h, 12, fill_color);
    tft.drawRoundRect(18, y, w - 36, h, 12, border_color);
}

static void draw_footer(const String& text, uint16_t color = COLOR_TEXT_MUTED) {
    tft.setTextWrap(false);
    tft.setTextFont(1);
    tft.setTextSize(2);
    tft.setTextColor(color, COLOR_BG_DARK);
    tft.setCursor(18, tft.height() - 28);
    tft.print(truncate_text(text, 37));
    end_tft_spi_idle();
}

static bool begin_screen_if_changed(const String& key) {
    if (!s_tft_ready) return false;
    if (s_last_render_key == key) return false;
    s_last_render_key = key;
    Serial.printf("[TFT] Draw screen: %s\n", tft_to_ascii_vi(key).c_str());
    return true;
}

void tft_invalidate_cache() {
    s_last_render_key = "";
    s_last_countdown_sec = -1;
    s_last_cam_countdown_sec = -1;
}

void tft_init(SPIClass* spi_bus) {
    (void)spi_bus;
    ensure_rc522_deselected();
    pinMode(TFT_PIN_CS, OUTPUT);
    digitalWrite(TFT_PIN_CS, HIGH);

#if TFT_PIN_BL >= 0
    pinMode(TFT_PIN_BL, OUTPUT);
    digitalWrite(TFT_PIN_BL, HIGH);
    Serial.printf("[TFT] Den nen dieu khien qua GPIO%d = HIGH.\n", TFT_PIN_BL);
#else
    Serial.println("[TFT] TFT_BL = -1 (LED den nen cap nguon rieng, khong dieu khien bang GPIO).");
#endif

    tft.init();
    // Khôi phục MISO=GPIO47 cho bus FSPI (vì TFT_MISO=-1 khiến TFT_eSPI gắn tạm MISO sang GPIO13)
    pinMode(SHARED_SPI_MISO, INPUT);
    pinMatrixInAttach(SHARED_SPI_MISO, FSPIQ_OUT_IDX, false);
    tft.invertDisplay(s_invert);
    tft.setRotation(s_rotation);
    if (!s_use_bgr) {
        apply_madctl_color_order();
    }
    tft.fillScreen(COLOR_BG_DARK);
    // Tạo sprite nhỏ (410x28 ~ 23KB) trong PSRAM/RAM để cập nhật đếm ngược không nhấp nháy
    dyn_sprite.setColorDepth(16);
    s_sprite_ready = (dyn_sprite.createSprite(410, 28) != nullptr);
    s_tft_ready = true;
    tft_invalidate_cache();
    end_tft_spi_idle();

    Serial.printf("[TFT] Khoi tao TFT_eSPI ST7796S OK: %dx%d | Sprite=%s (SCLK=%d, MOSI=%d, CS=%d, DC=%d, RST=%d, rot=%u, SPI=%dHz)\n",
                  tft.width(), tft.height(), s_sprite_ready ? "OK" : "OFF",
                  SHARED_SPI_SCK, SHARED_SPI_MOSI, TFT_PIN_CS, TFT_PIN_DC, TFT_PIN_RST,
                  s_rotation, SPI_FREQUENCY);
}

void tft_set_invert(bool invert) {
    s_invert = invert;
    if (!s_tft_ready) return;
    ensure_rc522_deselected();
    tft.invertDisplay(s_invert);
    tft_invalidate_cache();
    Serial.printf("[TFT] Da dat invertDisplay(%s)\n", s_invert ? "true" : "false");
}

void tft_set_color_order_bgr(bool use_bgr) {
    s_use_bgr = use_bgr;
    if (!s_tft_ready) return;
    apply_madctl_color_order();
    tft_invalidate_cache();
    Serial.printf("[TFT] Da dat colorOrder=%s\n", s_use_bgr ? "BGR" : "RGB");
}

void tft_set_rotation_mode(uint8_t rot) {
    s_rotation = (uint8_t)(rot & 3);
    if (!s_tft_ready) return;
    ensure_rc522_deselected();
    tft.setRotation(s_rotation);
    if (!s_use_bgr) {
        apply_madctl_color_order();
    }
    tft_invalidate_cache();
    Serial.printf("[TFT] Da dat rotation=%u (%dx%d)\n", s_rotation, tft.width(), tft.height());
}

void tft_show_boot(const String& subtitle) {
    if (!begin_screen_if_changed("BOOT|" + subtitle)) return;
    draw_header(COLOR_HEADER_BLUE, "IOT ATTENDANCE", "BOOT");
    draw_card(72, 204, COLOR_CYAN);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 96);
    tft.print("KHOI DONG HE THONG...");

    tft.setTextSize(2);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 148);
    tft.print(truncate_text(subtitle, 34));

    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 194);
    tft.print("ESP32-S3 + OV3660 + RC522");
    tft.setCursor(34, 226);
    tft.print("TFT ST7796S 4.0\" 480x320 SPI");

    draw_footer("Dang kiem tra linh kien...");
}

void tft_show_connecting_wifi(const String& ssid) {
    if (!begin_screen_if_changed("WIFI_CONN|" + ssid)) return;
    draw_header(COLOR_HEADER_BLUE, "KET NOI WI-FI", "INIT");
    draw_card(72, 204, COLOR_CYAN);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 98);
    tft.print("DANG KET NOI WI-FI...");

    tft.setTextSize(2);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 154);
    tft.print(truncate_text("Mang: " + ssid, 34));
    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 194);
    tft.print("Vui long cho trong giay lat");

    draw_footer("Wi-Fi: DANG KET NOI...");
}

void tft_show_wifi_lost(const String& reason) {
    if (!begin_screen_if_changed("WIFI_LOST|" + reason)) return;
    draw_header(COLOR_RED_ERR, "MAT KET NOI WI-FI", "OFFLINE");
    draw_card(72, 204, COLOR_RED_PURE);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_RED_PURE, COLOR_CARD_BG);
    tft.setCursor(34, 96);
    tft.print("KHONG CO MANG WI-FI!");

    tft.setTextSize(2);
    draw_wrapped_lines(34, 150, 28, reason, 34, 3, COLOR_WHITE);

    draw_footer("He thong se tu dong ket noi lai");
}

void tft_show_connecting_server(const String& server_url) {
    if (!begin_screen_if_changed("SRV_CONN|" + server_url)) return;
    draw_header(COLOR_HEADER_BLUE, "KET NOI MAY CHU", "SYNC");
    draw_card(72, 204, COLOR_CYAN);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 96);
    tft.print("KET NOI FASTAPI SERVER");

    tft.setTextSize(2);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 150);
    tft.print(truncate_text(server_url, 34));
    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 190);
    tft.print("Dang dong bo phien diem danh...");

    draw_footer("Wi-Fi: DA KET NOI | Server: CHO...");
}

void tft_show_connection_error(const String& reason) {
    if (!begin_screen_if_changed("SRV_ERR|" + reason)) return;
    draw_header(COLOR_RED_ERR, "MAT KET NOI SERVER", "OFFLINE");
    draw_card(72, 204, COLOR_RED_PURE);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_RED_PURE, COLOR_CARD_BG);
    tft.setCursor(34, 94);
    tft.print("SERVER KHONG PHAN HOI!");

    tft.setTextSize(2);
    draw_wrapped_lines(34, 148, 28, reason, 34, 3, COLOR_WHITE);

    draw_footer("Kiem tra Backend FastAPI / Wi-Fi");
}

void tft_show_no_session(const String& reason) {
    if (!begin_screen_if_changed("NO_SES|" + reason)) return;
    draw_header(COLOR_AMBER_WARN, "CHUA CO PHIEN MO", "WAIT");
    draw_card(72, 204, COLOR_YELLOW);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_YELLOW, COLOR_CARD_BG);
    tft.setCursor(34, 96);
    tft.print("CHUA MO DIEM DANH");

    tft.setTextSize(2);
    draw_wrapped_lines(34, 148, 28, reason, 34, 3, COLOR_WHITE);

    draw_footer("GV vui long mo buoi hoc tren Web");
}

void tft_show_ready(
    const String& session_code,
    const String& subject_name,
    const String& class_name,
    const String& conn_status
) {
    String key = "READY|" + session_code + "|" + subject_name + "|" + class_name + "|" + conn_status;
    if (!begin_screen_if_changed(key)) return;

    draw_header(COLOR_HEADER_BLUE, "SAN SANG DIEM DANH", "READY");
    draw_card(72, 204, COLOR_CYAN);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print("MOI QUET THE SINH VIEN");

    tft.setTextSize(2);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 134);
    tft.print("Cham the RFID vao dau doc RC522");

    if (subject_name.length() > 0) {
        tft.setTextColor(COLOR_YELLOW, COLOR_CARD_BG);
        tft.setCursor(34, 174);
        tft.print(truncate_text("Mon: " + subject_name, 34));
    }

    String ses_line = "Phien: " + (session_code.length() > 0 ? session_code : String("DANG MO"));
    if (class_name.length() > 0) {
        ses_line += " | " + class_name;
    }
    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 212);
    tft.print(truncate_text(ses_line, 34));

    draw_footer(conn_status, COLOR_GREEN_PURE);
}

void tft_show_reading_card(const String& hint) {
    if (!begin_screen_if_changed("READ_CARD|" + hint)) return;
    draw_header(COLOR_HEADER_BLUE, "DANG DOC THE RFID", "RC522");
    draw_card(72, 204, COLOR_CYAN);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 100);
    tft.print("DANG DOC DU LIEU THE...");

    tft.setTextSize(2);
    draw_wrapped_lines(34, 154, 28, hint, 34, 3, COLOR_WHITE);

    draw_footer("Vui long giu yen the 1 giay");
}

void tft_show_student_info(
    const String& mssv,
    const String& student_name,
    const String& subject_name,
    const String& class_name
) {
    String key = "STUINFO|" + mssv + "|" + student_name + "|" + subject_name + "|" + class_name;
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_HEADER_BLUE, "THONG TIN SINH VIEN", "HOP LE");
    draw_card(72, 204, COLOR_GREEN_PURE);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_GREEN_PURE, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print("THE HOP LE!");

    tft.setTextSize(3);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 134);
    tft.print(truncate_text("MSSV: " + mssv, 22));

    tft.setTextSize(2);
    tft.setTextColor(COLOR_YELLOW, COLOR_CARD_BG);
    tft.setCursor(34, 178);
    tft.print(truncate_text("Ho ten: " + student_name, 34));

    if (subject_name.length() > 0 || class_name.length() > 0) {
        tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
        tft.setCursor(34, 214);
        tft.print(truncate_text(subject_name + (class_name.length() ? " | " + class_name : ""), 34));
    }

    draw_footer("Chuan bi xac minh khuon mat...", COLOR_CYAN);
}

void tft_show_look_at_camera(
    const String& mssv,
    const String& student_name,
    const String& subject_name,
    const String& class_name,
    int remain_sec,
    uint8_t attempt,
    uint8_t max_attempts,
    const String& retry_hint
) {
    String key = "CAM|" + mssv + "|" + student_name + "|" + subject_name + "|" + String(attempt) + "|" + retry_hint;
    if (!begin_screen_if_changed(key)) {
        tft_update_camera_countdown(remain_sec);
        return;
    }
    bool is_retry = (attempt > 1);
    String badge = "LAN " + String(attempt) + "/" + String(max_attempts);
    draw_header(is_retry ? COLOR_AMBER_WARN : COLOR_HEADER_BLUE, is_retry ? "CHUP LAI KHUON MAT" : "CHUP KHUON MAT", badge);
    draw_card(72, 204, is_retry ? COLOR_YELLOW : COLOR_CYAN);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(is_retry ? COLOR_YELLOW : COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 88);
    tft.print(is_retry ? "VUI LONG CHUP LAI!" : "NHIN THANG VAO CAMERA!");

    tft.setTextSize(2);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 130);
    tft.print(truncate_text(mssv + (student_name.length() ? " - " + student_name : ""), 34));

    if (is_retry && retry_hint.length() > 0) {
        draw_wrapped_lines(34, 162, 26, retry_hint, 34, 2, COLOR_YELLOW);
    } else if (subject_name.length() > 0 || class_name.length() > 0) {
        tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
        tft.setCursor(34, 166);
        tft.print(truncate_text(subject_name + (class_name.length() ? " - " + class_name : ""), 34));
    }

    s_last_cam_countdown_sec = -1;
    tft_update_camera_countdown(remain_sec);

    draw_footer(is_retry ? "Khong can quet lai the | Chup tu dong" : "Giu khuon mat ro trong khung hinh");
}

void tft_update_camera_countdown(int remain_sec) {
    if (!s_tft_ready || s_last_cam_countdown_sec == remain_sec) return;
    s_last_cam_countdown_sec = remain_sec;
    ensure_rc522_deselected();
    String msg = (remain_sec > 0)
        ? ("Chuan bi chup anh sau: " + String(remain_sec) + " giay...")
        : String("Dang chup anh khuon mat...");

    if (s_sprite_ready) {
        dyn_sprite.fillSprite(COLOR_CARD_BG);
        dyn_sprite.setTextFont(1);
        dyn_sprite.setTextSize(2);
        dyn_sprite.setTextColor(COLOR_GREEN_PURE, COLOR_CARD_BG);
        dyn_sprite.setCursor(0, 4);
        dyn_sprite.print(msg);
        dyn_sprite.pushSprite(34, 232);
    } else {
        tft.setTextFont(1);
        tft.setTextWrap(false);
        tft.fillRect(34, 232, 410, 28, COLOR_CARD_BG);
        tft.setTextSize(2);
        tft.setTextColor(COLOR_GREEN_PURE, COLOR_CARD_BG);
        tft.setCursor(34, 236);
        tft.print(msg);
    }
    end_tft_spi_idle();
}

void tft_show_verifying(const String& mssv, const String& student_name, const String& subject_name) {
    String key = "VERIFY|" + mssv + "|" + student_name + "|" + subject_name;
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_HEADER_BLUE, "DANG XAC MINH AI", "AI");
    draw_card(72, 204, COLOR_CYAN);

    tft.setTextFont(1);
    tft.setTextSize(2);
    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print("SINH VIEN:");

    tft.setTextSize(3);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 120);
    tft.print(truncate_text(mssv + (student_name.length() ? " - " + student_name : ""), 24));

    tft.setTextSize(2);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 174);
    tft.print("Dang gui anh len YuNet + SFace...");

    if (subject_name.length() > 0) {
        tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
        tft.setCursor(34, 214);
        tft.print(truncate_text("Mon: " + subject_name, 34));
    }

    draw_footer("Dang cho ket qua tu Backend...");
}

void tft_show_success(
    const String& mssv,
    const String& student_name,
    float score,
    const String& subject_name,
    const String& class_name
) {
    String key = "OK|" + mssv + "|" + student_name + "|" + String(score, 2);
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_GREEN_OK, "DIEM DANH THANH CONG", "DUNG GIO");
    draw_card(72, 204, COLOR_GREEN_PURE);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_GREEN_PURE, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print("XAC MINH HOP LE!");

    tft.setTextSize(3);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 134);
    tft.print(truncate_text("MSSV: " + mssv, 22));

    tft.setTextSize(2);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 180);
    tft.print(truncate_text("Ho ten: " + student_name, 34));

    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 216);
    if (subject_name.length() > 0) {
        tft.print(truncate_text(subject_name + " | AI: " + String(score * 100.0f, 1) + "%", 34));
    } else {
        tft.printf("Do khop khuon mat AI: %.2f%%", score * 100.0f);
    }
    (void)class_name;

    draw_footer("Da luu diem danh | Moi rut the", COLOR_GREEN_PURE);
}

void tft_show_late(
    const String& mssv,
    const String& student_name,
    float score,
    const String& subject_name,
    const String& class_name
) {
    String key = "LATE|" + mssv + "|" + student_name + "|" + String(score, 2);
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_AMBER_WARN, "DIEM DANH DI MUON", "DI MUON");
    draw_card(72, 204, COLOR_YELLOW);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_YELLOW, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print("GHI NHAN DI MUON!");

    tft.setTextSize(3);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 134);
    tft.print(truncate_text("MSSV: " + mssv, 22));

    tft.setTextSize(2);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 180);
    tft.print(truncate_text("Ho ten: " + student_name, 34));

    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 216);
    if (subject_name.length() > 0) {
        tft.print(truncate_text(subject_name + " | AI: " + String(score * 100.0f, 1) + "%", 34));
    } else {
        tft.printf("Do khop AI: %.2f%% (Qua gio vao lop)", score * 100.0f);
    }
    (void)class_name;

    draw_footer("Da luu trang thai MUON | Moi rut the", COLOR_YELLOW);
}

void tft_show_already_attended(const String& mssv, const String& student_name, const String& reason) {
    String key = "DUP|" + mssv + "|" + student_name + "|" + reason;
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_AMBER_WARN, "DA DIEM DANH ROI", "TRUNG");
    draw_card(72, 204, COLOR_YELLOW);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_YELLOW, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print("DA CO MAT TRUOC DO!");

    tft.setTextSize(3);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 136);
    tft.print(truncate_text("MSSV: " + mssv, 22));

    tft.setTextSize(2);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 182);
    tft.print(truncate_text(student_name, 34));

    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 218);
    tft.print(truncate_text(reason.length() > 0 ? reason : String("Khong ghi nhan diem danh trung lap"), 34));

    draw_footer("Moi rut the de nguoi khac quet", COLOR_YELLOW);
}

void tft_show_failed(
    const String& error_title,
    const String& mssv,
    const String& reason,
    const String& student_name
) {
    String key = "FAIL|" + error_title + "|" + mssv + "|" + reason;
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_RED_ERR, "DIEM DANH THAT BAI", "FAILED");
    draw_card(72, 204, COLOR_RED_PURE);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_RED_PURE, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print(truncate_text(error_title, 22));

    if (mssv.length() > 0) {
        tft.setTextSize(2);
        tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
        tft.setCursor(34, 136);
        String line = "MSSV: " + mssv + (student_name.length() ? " - " + student_name : "");
        tft.print(truncate_text(line, 34));
    }

    tft.setTextSize(2);
    draw_wrapped_lines(34, 174, 28, reason, 34, 3, COLOR_TEXT_MUTED);

    draw_footer("Vui long thu lai hoac bao GV");
}

void tft_show_invalid_card(
    const String& title,
    const String& card_uid,
    const String& mssv,
    const String& reason
) {
    String key = "INVCARD|" + title + "|" + card_uid + "|" + mssv + "|" + reason;
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_RED_ERR, "THE KHONG HOP LE", "RFID");
    draw_card(72, 204, COLOR_RED_PURE);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_RED_PURE, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print(truncate_text(title, 22));

    tft.setTextSize(2);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 134);
    String info = "UID: " + (card_uid.length() ? card_uid : String("N/A"));
    if (mssv.length() > 0) info += " | MSSV: " + mssv;
    tft.print(truncate_text(info, 34));

    draw_wrapped_lines(34, 172, 28, reason, 34, 3, COLOR_TEXT_MUTED);
    draw_footer("Lien he Admin de kiem tra/cap the");
}

void tft_show_wait_card_removal(const String& title, const String& mssv) {
    String key = "REMOVE|" + title + "|" + mssv;
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_AMBER_WARN, "MOI RUT THE RA", "WAIT");
    draw_card(72, 204, COLOR_YELLOW);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_YELLOW, COLOR_CARD_BG);
    tft.setCursor(34, 98);
    tft.print("VUI LONG LAY THE RA!");

    tft.setTextSize(2);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 150);
    tft.print(truncate_text(title + (mssv.length() ? " (" + mssv + ")" : ""), 34));

    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 190);
    tft.print("He thong se san sang cho luot sau");

    draw_footer("Dang cho rut the khoi RC522...");
}

void tft_show_wait_write_card(
    const String& mssv,
    const String& student_name,
    const String& action_type,
    int remain_sec,
    const String& job_code
) {
    String key = "WRITE_WAIT|" + job_code + "|" + mssv + "|" + action_type;
    if (!begin_screen_if_changed(key)) {
        tft_update_write_countdown(remain_sec);
        return;
    }

    draw_header(COLOR_HEADER_BLUE, "DANG KY THE RFID", action_type == "reissue" ? "CAP LAI" : "CAP MOI");
    draw_card(72, 204, COLOR_CYAN);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 88);
    tft.print("DAT THE TRANG VAO RC522");

    tft.setTextSize(3);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 132);
    tft.print(truncate_text("MSSV: " + mssv, 22));

    tft.setTextSize(2);
    tft.setTextColor(COLOR_YELLOW, COLOR_CARD_BG);
    tft.setCursor(34, 178);
    tft.print(truncate_text("Ho ten: " + student_name, 34));

    s_last_countdown_sec = -1;
    tft_update_write_countdown(remain_sec);

    draw_footer("Tam dung diem danh | Dang cho ghi the");
}

void tft_update_write_countdown(int remain_sec) {
    if (!s_tft_ready || s_last_countdown_sec == remain_sec) return;
    s_last_countdown_sec = remain_sec;
    ensure_rc522_deselected();
    String msg = "Thoi gian cho con lai: " + String(remain_sec > 0 ? remain_sec : 0) + " giay";
    if (s_sprite_ready) {
        dyn_sprite.fillSprite(COLOR_CARD_BG);
        dyn_sprite.setTextFont(1);
        dyn_sprite.setTextSize(2);
        dyn_sprite.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
        dyn_sprite.setCursor(0, 4);
        dyn_sprite.print(msg);
        dyn_sprite.pushSprite(34, 218);
    } else {
        tft.setTextFont(1);
        tft.setTextWrap(false);
        tft.fillRect(34, 218, 410, 26, COLOR_CARD_BG);
        tft.setTextSize(2);
        tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
        tft.setCursor(34, 222);
        tft.print(msg);
    }
    end_tft_spi_idle();
}

void tft_show_writing_card(const String& mssv, const String& card_uid) {
    String key = "WRITING|" + mssv + "|" + card_uid;
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_HEADER_BLUE, "DANG GHI THE RFID", "WRITING");
    draw_card(72, 204, COLOR_CYAN);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 96);
    tft.print("DANG GHI BLOCK 4...");

    tft.setTextSize(2);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 148);
    tft.print(truncate_text("MSSV: " + mssv + " | UID: " + card_uid, 34));
    tft.setTextColor(COLOR_YELLOW, COLOR_CARD_BG);
    tft.setCursor(34, 188);
    tft.print("KHONG NHAC THE KHOI DAU DOC!");

    draw_footer("Dang xac minh du lieu sau khi ghi...");
}

void tft_show_write_success(const String& mssv, const String& student_name, const String& card_uid) {
    String key = "WRITE_OK|" + mssv + "|" + card_uid;
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_GREEN_OK, "CAP THE THANH CONG", "OK");
    draw_card(72, 204, COLOR_GREEN_PURE);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_GREEN_PURE, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print("DA GHI & LIEN KET THE!");

    tft.setTextSize(3);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 134);
    tft.print(truncate_text("MSSV: " + mssv, 22));

    tft.setTextSize(2);
    tft.setTextColor(COLOR_CYAN, COLOR_CARD_BG);
    tft.setCursor(34, 180);
    tft.print(truncate_text("Ho ten: " + student_name, 34));

    tft.setTextColor(COLOR_TEXT_MUTED, COLOR_CARD_BG);
    tft.setCursor(34, 218);
    tft.print(truncate_text("UID The: " + card_uid, 34));

    draw_footer("Da dong bo len Dashboard | Moi rut the", COLOR_GREEN_PURE);
}

void tft_show_write_failed(const String& mssv, const String& card_uid, const String& reason) {
    String key = "WRITE_FAIL|" + mssv + "|" + card_uid + "|" + reason;
    if (!begin_screen_if_changed(key)) return;
    draw_header(COLOR_RED_ERR, "GHI THE THAT BAI", "ERROR");
    draw_card(72, 204, COLOR_RED_PURE);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_RED_PURE, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print("KHONG CAP DUOC THE!");

    tft.setTextSize(2);
    tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
    tft.setCursor(34, 134);
    tft.print(truncate_text("MSSV: " + mssv + (card_uid.length() ? " | UID: " + card_uid : ""), 34));

    draw_wrapped_lines(34, 172, 28, reason, 34, 3, COLOR_TEXT_MUTED);
    draw_footer("Kiem tra lai the hoac tao lenh moi");
}

void tft_show_recovering(const String& reason) {
    if (!begin_screen_if_changed("RECOVER|" + reason)) return;
    draw_header(COLOR_AMBER_WARN, "DANG KHOI PHUC", "RETRY");
    draw_card(72, 204, COLOR_YELLOW);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_YELLOW, COLOR_CARD_BG);
    tft.setCursor(34, 96);
    tft.print("DANG TU KHOI PHUC...");

    tft.setTextSize(2);
    draw_wrapped_lines(34, 150, 28, reason, 34, 3, COLOR_WHITE);

    draw_footer("Vui long cho he thong on dinh...");
}

void tft_show_hardware_error(const String& component, const String& reason) {
    if (!begin_screen_if_changed("HWERR|" + component + "|" + reason)) return;
    draw_header(COLOR_RED_ERR, "LOI PHAN CUNG", "HW ERR");
    draw_card(72, 204, COLOR_RED_PURE);

    tft.setTextFont(1);
    tft.setTextSize(3);
    tft.setTextColor(COLOR_RED_PURE, COLOR_CARD_BG);
    tft.setCursor(34, 90);
    tft.print(truncate_text("LOI: " + component, 22));

    tft.setTextSize(2);
    draw_wrapped_lines(34, 146, 28, reason, 34, 3, COLOR_WHITE);

    draw_footer("Kiem tra day cam / nguon 3.3V / reset");
}

void tft_show_color_test(uint8_t test_index) {
    if (!s_tft_ready) return;
    tft_invalidate_cache();
    ensure_rc522_deselected();
    int w = tft.width();
    int h = tft.height();
    tft.setTextFont(1);
    tft.setTextWrap(false);

    switch (test_index) {
        case 0: {
            tft.fillScreen(COLOR_RED_PURE);
            tft.fillRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_BLACK);
            tft.drawRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_WHITE);
            tft.setTextSize(3);
            tft.setTextColor(COLOR_WHITE, COLOR_BLACK);
            tft.setCursor(66, h / 2 - 26);
            tft.print("TEST 1: MAU DO (RED)");
            tft.setTextSize(2);
            tft.setCursor(66, h / 2 + 12);
            tft.print("RGB565 = 0xF800 | Kiem tra BGR/RGB");
            break;
        }
        case 1: {
            tft.fillScreen(COLOR_GREEN_PURE);
            tft.fillRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_BLACK);
            tft.drawRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_WHITE);
            tft.setTextSize(3);
            tft.setTextColor(COLOR_GREEN_PURE, COLOR_BLACK);
            tft.setCursor(52, h / 2 - 26);
            tft.print("TEST 2: XANH LA (GREEN)");
            tft.setTextSize(2);
            tft.setTextColor(COLOR_WHITE, COLOR_BLACK);
            tft.setCursor(66, h / 2 + 12);
            tft.print("RGB565 = 0x07E0 | 480x320 Landscape");
            break;
        }
        case 2: {
            tft.fillScreen(COLOR_BLUE_PURE);
            tft.fillRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_BLACK);
            tft.drawRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_WHITE);
            tft.setTextSize(3);
            tft.setTextColor(COLOR_WHITE, COLOR_BLACK);
            tft.setCursor(44, h / 2 - 26);
            tft.print("TEST 3: XANH DUONG (BLUE)");
            tft.setTextSize(2);
            tft.setCursor(66, h / 2 + 12);
            tft.print("RGB565 = 0x001F | Kiem tra BGR/RGB");
            break;
        }
        case 3: {
            tft.fillScreen(COLOR_WHITE);
            tft.fillRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_BLACK);
            tft.drawRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_BLUE_PURE);
            tft.setTextSize(3);
            tft.setTextColor(COLOR_WHITE, COLOR_BLACK);
            tft.setCursor(54, h / 2 - 26);
            tft.print("TEST 4: MAU TRANG (WHITE)");
            tft.setTextSize(2);
            tft.setCursor(66, h / 2 + 12);
            tft.print("RGB565 = 0xFFFF | Kiem tra invert");
            break;
        }
        case 4: {
            tft.fillScreen(COLOR_BLACK);
            tft.drawRect(0, 0, w, h, COLOR_WHITE);
            tft.fillRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_CARD_BG);
            tft.drawRoundRect(36, h / 2 - 48, w - 72, 96, 10, COLOR_WHITE);
            tft.setTextSize(3);
            tft.setTextColor(COLOR_WHITE, COLOR_CARD_BG);
            tft.setCursor(64, h / 2 - 26);
            tft.print("TEST 5: MAU DEN (BLACK)");
            tft.setTextSize(2);
            tft.setCursor(66, h / 2 + 12);
            tft.print("RGB565 = 0x0000 | Kiem tra do tuong phan");
            break;
        }
        default: {
            tft.fillScreen(COLOR_BLACK);
            tft.drawRect(0, 0, w, h, COLOR_WHITE);
            tft.drawRect(2, 2, w - 4, h - 4, COLOR_CYAN);

            const uint16_t bars[6] = {
                COLOR_RED_PURE, COLOR_GREEN_PURE, COLOR_BLUE_PURE,
                COLOR_YELLOW, COLOR_CYAN, COLOR_WHITE
            };
            int bar_w = (w - 32) / 6;
            for (int i = 0; i < 6; i++) {
                tft.fillRect(16 + i * bar_w, 16, bar_w - 4, 44, bars[i]);
            }

            tft.setTextSize(3);
            tft.setTextColor(COLOR_WHITE, COLOR_BLACK);
            tft.setCursor(20, 78);
            tft.print("TEST 6: CHU & KHUNG 480x320");

            tft.setTextSize(2);
            tft.setTextColor(COLOR_CYAN, COLOR_BLACK);
            tft.setCursor(20, 122);
            tft.printf("Kich thuoc: %dx%d | Rotation=%u", w, h, s_rotation);

            tft.setTextColor(COLOR_YELLOW, COLOR_BLACK);
            tft.setCursor(20, 152);
            tft.printf("Order: %s | Invert: %s | SPI=10MHz", s_use_bgr ? "BGR" : "RGB", s_invert ? "ON" : "OFF");

            tft.setTextSize(1);
            tft.setTextColor(COLOR_TEXT_MUTED, COLOR_BLACK);
            tft.setCursor(20, 190);
            tft.print("Size 1: ABCDEFGHIJKLMNOPQRSTUVWXYZ 0123456789");

            tft.setTextSize(2);
            tft.setTextColor(COLOR_WHITE, COLOR_BLACK);
            tft.setCursor(20, 214);
            tft.print("Size 2: Diem danh IoT ST7796S (TFT_eSPI)");

            tft.setTextSize(3);
            tft.setTextColor(COLOR_GREEN_PURE, COLOR_BLACK);
            tft.setCursor(20, 250);
            tft.print("Size 3: MSSV 22123456");
            break;
        }
    }
}

uint16_t tft_get_demo_step_delay(uint8_t step_index) {
    switch (step_index) {
        case 0: return 1400;
        case 1: return 1400;
        case 2: return 1400;
        case 3: return 1400;
        case 4: return 1400;
        case 5: return 2400;
        case 6: return 2000;
        case 7: return 1800;
        case 8: return 2200;
        case 9: return 2200;
        case 10: return 2200;
        case 11: return 2200;
        default: return 1500;
    }
}

void tft_run_demo_step(uint8_t step_index) {
    switch (step_index % 12) {
        case 0: tft_show_color_test(0); break;
        case 1: tft_show_color_test(1); break;
        case 2: tft_show_color_test(2); break;
        case 3: tft_show_color_test(3); break;
        case 4: tft_show_color_test(4); break;
        case 5: tft_show_color_test(5); break;
        case 6: tft_show_ready("IOT101_BUOI01", "Lap trinh IoT", "D21_CNTT01"); break;
        case 7: tft_show_verifying("22123456", "Nguyen Hoang Long", "Lap trinh IoT"); break;
        case 8: tft_show_success("22123456", "Nguyen Hoang Long", 0.78f, "Lap trinh IoT"); break;
        case 9: tft_show_failed("SAI KHUON MAT", "22123456", "Diem khop 0.25 < nguong 0.48", "Nguyen Hoang Long"); break;
        case 10: tft_show_already_attended("22123456", "Nguyen Hoang Long"); break;
        case 11: tft_show_connection_error("Khong ket noi duoc toi FastAPI server"); break;
    }
}

void tft_run_demo_cycle() {
    for (uint8_t step = 0; step < 12; step++) {
        tft_run_demo_step(step);
        delay(tft_get_demo_step_delay(step));
    }
}
