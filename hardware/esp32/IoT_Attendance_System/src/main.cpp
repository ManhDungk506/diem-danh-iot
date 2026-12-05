#include <Arduino.h>
#include <SPI.h>
#include "config.h"
#include "pin_config.h"
#include "wifi_manager.h"
#include "tft_manager.h"
#include "rfid_manager.h"
#include "camera_manager.h"
#include "api_manager.h"

static String active_session_code = "";
static String pending_write_mssv = "";
static unsigned long last_ping_ms = 0;

// Chống quẹt lặp / giữ thẻ lâu trên đầu đọc RC522
static String last_scanned_uid = "";
static unsigned long last_scanned_ms = 0;
static const unsigned long CARD_COOLDOWN_MS = 6000;

// Xử lý lệnh từ Serial Monitor (Ví dụ: WRITE:22123456 hoặc PING)
static void handle_serial_commands() {
    if (!Serial.available()) return;
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.length() == 0) return;

    if (cmd.startsWith("WRITE:")) {
        pending_write_mssv = cmd.substring(6);
        pending_write_mssv.trim();
        Serial.printf("[CMD] Hay cham the trang vao RC522 de ghi MSSV: '%s'\n",
                      pending_write_mssv.c_str());
    } else if (cmd.equalsIgnoreCase("CANCEL")) {
        pending_write_mssv = "";
        Serial.println("[CMD] Da huy che do ghi the.");
    } else if (cmd.equalsIgnoreCase("PING")) {
        ApiPingResult ping = api_ping_server();
        Serial.printf("[PING] OK=%d | Session=%s | Msg=%s\n",
                      ping.ok, ping.active_session_code.c_str(), ping.message.c_str());
    } else {
        Serial.println("[CMD] Lenh ho tro: WRITE:<MSSV> | CANCEL | PING");
    }
}

void setup() {
    Serial.begin(115200);
    delay(800);
    Serial.println("\n====================================================");
    Serial.println("  IOT ATTENDANCE SYSTEM - ESP32-S3-N16R8 FIRMWARE   ");
    Serial.printf ("  Mode: %d | Flash: %uMB | PSRAM: %u bytes\n",
                  SYSTEM_RUN_MODE, ESP.getFlashChipSize() / (1024 * 1024), ESP.getPsramSize());
    Serial.println("====================================================");

    // Khởi tạo bus SPI chung cho ST7789 và RC522
    SPI.begin(SHARED_SPI_SCK, SHARED_SPI_MISO, SHARED_SPI_MOSI);

#if SYSTEM_RUN_MODE == 1
    // GIAI ĐOẠN 1: Test ESP32-S3 + Serial + Wi-Fi + Ping FastAPI
    if (wifi_init()) {
        ApiPingResult ping = api_ping_server();
        Serial.printf("[MODE 1] Ping Server -> OK=%d, Msg=%s\n", ping.ok, ping.message.c_str());
    }
#elif SYSTEM_RUN_MODE == 2
    // GIAI ĐOẠN 2: Test màn hình TFT ST7789 240x240
    tft_init(&SPI);
    tft_show_boot("Che do Test TFT ST7789");
    delay(1500);
#elif SYSTEM_RUN_MODE == 3
    // GIAI ĐOẠN 3: Test đầu đọc RC522 (Đọc thẻ & Ghi MSSV)
    rfid_init(&SPI);
    Serial.println("[MODE 3] Cham the vao RC522 de doc, hoac go WRITE:<MSSV> de ghi the.");
#elif SYSTEM_RUN_MODE == 4
    // GIAI ĐOẠN 4: Test camera OV3660 & PSRAM
    camera_init();
#else
    // CHẾ ĐỘ CHÍNH (MODE 0): Tích hợp toàn bộ hệ thống
    tft_init(&SPI);
    tft_show_boot("Dang ket noi Wi-Fi...");

    bool wifi_ok = wifi_init();
    if (!wifi_ok) {
        tft_show_connection_error("Khong ket noi duoc Wi-Fi");
        delay(2500);
    }

    tft_show_boot("Khoi tao RC522...");
    bool rfid_ok = rfid_init(&SPI);
    if (!rfid_ok) {
        tft_show_failed("LOI RC522", "", "Khong thay dau doc NFC SPI");
        delay(2500);
    }

    tft_show_boot("Khoi tao OV3660...");
    bool cam_ok = camera_init();
    if (!cam_ok) {
        tft_show_failed("LOI CAMERA", "", "Khong khoi tao duoc OV3660");
        delay(2500);
    }

    if (wifi_ok) {
        ApiPingResult ping = api_ping_server();
        if (ping.ok) {
            active_session_code = ping.active_session_code;
            tft_show_ready(active_session_code);
        } else {
            tft_show_connection_error(ping.message);
        }
    }
    Serial.println("[SYS] San sang! Go WRITE:<MSSV> neu can nap MSSV vao the trang.");
#endif
}

void loop() {
    handle_serial_commands();

#if SYSTEM_RUN_MODE == 1
    // Định kỳ ping server mỗi 5 giây
    if (millis() - last_ping_ms > 5000) {
        last_ping_ms = millis();
        if (wifi_ensure_connected()) {
            ApiPingResult ping = api_ping_server();
            Serial.printf("[MODE 1] IP=%s | Server=%s | Session=%s\n",
                          wifi_get_ip().c_str(), ping.message.c_str(), ping.active_session_code.c_str());
        }
    }
    delay(50);

#elif SYSTEM_RUN_MODE == 2
    // Xoay vòng hiển thị 6 trạng thái trên ST7789
    tft_run_demo_cycle();

#elif SYSTEM_RUN_MODE == 3
    // Đọc hoặc ghi thẻ RC522
    if (pending_write_mssv.length() > 0) {
        String err;
        if (rfid_write_mssv(pending_write_mssv, err)) {
            pending_write_mssv = "";
            delay(1500);
        }
    } else {
        RfidReadResult card = rfid_poll_card();
        if (card.status == RfidStatus::OK) {
            Serial.printf("[MODE 3] UID=%s | MSSV=%s\n", card.uid.c_str(), card.mssv.c_str());
            delay(1200);
        } else if (card.status != RfidStatus::NO_CARD) {
            Serial.printf("[MODE 3] Loi doc the: %s\n", card.error_message.c_str());
            delay(1000);
        }
    }
    delay(100);

#elif SYSTEM_RUN_MODE == 4
    // Chụp ảnh thử nghiệm từ OV3660 mỗi 3 giây
    camera_fb_t* fb = camera_capture_jpeg();
    if (fb) {
        camera_release_frame(fb);
    }
    delay(3000);

#else
    // ========================================================================
    // LUỒNG ĐIỂM DANH CHÍNH (MODE 0)
    // ========================================================================

    // 1. Nếu đang ở chế độ ghi thẻ qua Serial Monitor
    if (pending_write_mssv.length() > 0) {
        String err;
        if (rfid_write_mssv(pending_write_mssv, err)) {
            tft_show_success(pending_write_mssv, "DA GHI THE NFC", 1.0f);
            pending_write_mssv = "";
            delay(RESULT_DISPLAY_MS);
            tft_show_ready(active_session_code);
        }
        delay(100);
        return;
    }

    // 2. Quét thẻ RC522
    RfidReadResult card = rfid_poll_card();
    if (card.status == RfidStatus::NO_CARD) {
        delay(80);
        return;
    }

    // Xử lý lỗi đọc thẻ
    if (card.status != RfidStatus::OK) {
        Serial.printf("[MAIN] Loi the: %s\n", card.error_message.c_str());
        tft_show_failed("LOI THE NFC", card.uid, card.error_message);
        delay(RESULT_DISPLAY_MS);
        tft_show_ready(active_session_code);
        return;
    }

    // Chống tạo request lặp khi giữ thẻ lâu hoặc quẹt liên tiếp trong 6 giây
    if (card.uid == last_scanned_uid && (millis() - last_scanned_ms) < CARD_COOLDOWN_MS) {
        Serial.printf("[MAIN] Bo qua quet lap cung the UID=%s trong thoi gian cho.\n", card.uid.c_str());
        delay(200);
        return;
    }
    last_scanned_uid = card.uid;
    last_scanned_ms = millis();

    Serial.printf("[MAIN] Quet the thanh cong! UID=%s | MSSV=%s\n",
                  card.uid.c_str(), card.mssv.c_str());

    // 3. Hiển thị trạng thái 02: ĐANG XÁC MINH & cho sinh viên 600ms nhìn camera
    tft_show_verifying(card.mssv);
    delay(600);

    // 4. Chụp ảnh khuôn mặt từ OV3660
    camera_fb_t* fb = camera_capture_jpeg();
    if (!fb) {
        tft_show_failed("LOI CAMERA", card.mssv, "Khong chup duoc anh tu OV3660");
        delay(RESULT_DISPLAY_MS);
        tft_show_ready(active_session_code);
        return;
    }

    // 5. Gửi MSSV + ảnh JPEG lên Backend FastAPI
    ApiVerifyResult api_res = api_verify_attendance(card.mssv, fb->buf, fb->len);
    camera_release_frame(fb); // Giải phóng frame buffer PSRAM ngay sau khi gửi

    // 6. Phân loại kết quả và hiển thị lên ST7789
    if (!api_res.network_ok) {
        tft_show_connection_error(api_res.message);
    } else if (api_res.success) {
        tft_show_success(api_res.mssv, api_res.student_name, api_res.score);
    } else if (api_res.status == "already_attended") {
        tft_show_already_attended(api_res.mssv, api_res.student_name);
    } else if (api_res.status == "invalid_student" || api_res.status == "student_inactive" || api_res.status == "not_in_class") {
        tft_show_failed("THE KHONG HOP LE", api_res.mssv, api_res.message);
    } else if (api_res.status == "ambiguous_session" || api_res.status == "session_closed") {
        tft_show_failed("LOI BUOI HOC", api_res.mssv, api_res.message);
    } else if (api_res.status == "face_mismatch" || api_res.status == "uncertain") {
        tft_show_failed("SAI KHUON MAT", api_res.mssv, api_res.message);
    } else if (api_res.status == "no_face" || api_res.status == "multiple_faces" || api_res.status == "low_quality") {
        tft_show_failed("ANH CHUA DAT", api_res.mssv, api_res.message);
    } else if (api_res.status == "rate_limited") {
        tft_show_failed("TAM KHOA 30S", api_res.mssv, api_res.message);
    } else {
        tft_show_failed("THAT BAI", api_res.mssv, api_res.message);
    }

    delay(RESULT_DISPLAY_MS);
    tft_show_ready(active_session_code);
#endif
}
