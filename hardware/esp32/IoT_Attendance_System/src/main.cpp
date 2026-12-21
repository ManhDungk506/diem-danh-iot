#include <Arduino.h>
#include <SPI.h>
#include "config.h"
#include "pin_config.h"
#include "wifi_manager.h"
#include "tft_manager.h"
#include "rfid_manager.h"
#include "camera_manager.h"
#include "api_manager.h"
#include "blynk_manager.h"
#include "server_config.h"
#include "retry.h"

static String ready_message = "";
static bool server_online = false;
static String pending_write_mssv = "";
static unsigned long last_ping_ms = 0;
static String issue_id, issue_mssv;
static String camera_test_id;
static bool check_result = false;
static RetryDelay api_retry;
static uint32_t retry_ms = 0;
static bool was_connected = false;

static const char* dashboard_state() {
    if (wifi_setup_active()) return "WIFI_SETUP";
    if (!wifi_is_connected()) return was_connected ? "RECONNECTING" : "WIFI_CONNECTING";
    if (!server_online && server_needs_sync()) return "SYNCING_SERVER";
    if (!server_online) return "API_DOWN";
    if (issue_id.length()) return "CARD_ISSUE";
    if (camera_test_id.length()) return "CAMERA_TEST";
    if (check_result) return "CHECK_RESULT";
    return ready_message.length() ? "READY" : "NO_SESSION";
}

// Xử lý lệnh từ Serial Monitor (Ví dụ: WRITE:22123456 hoặc PING)
static void handle_serial_commands() {
    if (!Serial.available()) return;
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.length() == 0) return;

    if (cmd.startsWith("WRITE:")) {
        pending_write_mssv = cmd.substring(6);
        pending_write_mssv.trim();
        Serial.println("[CMD] Hay cham the trang vao RC522 de ghi MSSV.");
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

static void show_reader_state() {
    if (issue_id.length()) tft_show_card_issue(issue_mssv);
    else if (camera_test_id.length()) tft_show_camera_test("QUÉT THẺ");
    else if (server_online && !blynk_scan_enabled()) tft_show_paused();
    else if (server_online) tft_show_ready(ready_message);
    else tft_show_connection_error(ready_message);
}

static void refresh_schedule() {
    ApiPingResult ping = api_ping_server();
    if (ping.ok) api_retry.reset();
    retry_ms = ping.ok ? 0 : api_retry.next();
    String label = ping.message;
    if (ping.ok) {
        if (ping.active_count > 1) label = String(ping.active_count) + " lớp đang mở - tự chọn theo thẻ";
        else if (ping.active_session_code.length())
            label = ping.class_code + " - " + ping.subject_name;
        else label = "";
    }
    if (!last_ping_ms || server_online != ping.ok || ready_message != label ||
        issue_id != ping.issue_id || camera_test_id != ping.camera_test_id) {
        issue_id = ping.issue_id;
        camera_test_id = ping.camera_test_id;
        issue_mssv = ping.issue_mssv;
        ready_message = label;
        server_online = ping.ok;
        show_reader_state();
    }
    last_ping_ms = millis();
}

static void poll_card_issue() {
    const auto result = rfid_issue_card(issue_mssv, [](const String& uid, String& error) {
        return api_reserve_card(issue_id, uid, issue_mssv, error);
    });
    if (result.status == RfidStatus::NO_CARD) {
        delay(65);
        return;
    }
    bool bound = api_report_card(issue_id, result.uid, result.mssv, result.error_message);
    if (bound) {
        tft_show_card_issue(result.mssv, result.uid);
    } else {
        String reason = result.error_message;
        if (!reason.length()) reason = "Đã ghi thẻ nhưng chưa xác nhận lưu UID. Kiểm tra dashboard.";
        tft_show_failed("LỖI CẤP THẺ", issue_mssv, reason);
    }
    delay(RESULT_DISPLAY_MS);
    issue_id = "";
    issue_mssv = "";
    last_ping_ms = 0;
    refresh_schedule();
}

void setup() {
    Serial.begin(115200);
    delay(800);
    Serial.println("\n====================================================");
    Serial.println("  IOT ATTENDANCE SYSTEM - ESP32-S3-N16R8 FIRMWARE   ");
    Serial.printf ("  Mode: %d | Flash: %uMB | PSRAM: %u bytes\n",
                  SYSTEM_RUN_MODE, ESP.getFlashChipSize() / (1024 * 1024), ESP.getPsramSize());
    Serial.println("====================================================");

    // Khởi tạo bus SPI chung cho TFT và RC522
    SPI.begin(SHARED_SPI_SCK, SHARED_SPI_MISO, SHARED_SPI_MOSI);

#if SYSTEM_RUN_MODE == 1
    // GIAI ĐOẠN 1: Test ESP32-S3 + Serial + Wi-Fi + Ping FastAPI
    wifi_init();
    blynk_begin();
#elif SYSTEM_RUN_MODE == 2
    // GIAI ĐOẠN 2: Test màn hình TFT 320x480
    tft_init(&SPI);
    tft_show_boot("Chế độ test TFT 320x480");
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
    tft_show_boot("Đang kết nối Wi-Fi...");

    wifi_init();

    tft_show_boot("Khởi tạo RC522...");
    bool rfid_ok = rfid_init(&SPI);
    if (!rfid_ok) {
        tft_show_failed("LỖI RC522", "", "Không thấy đầu đọc NFC SPI");
        delay(2500);
    }

    tft_show_boot("Khởi tạo OV3660...");
    bool cam_ok = camera_init();
    if (!cam_ok) {
        tft_show_failed("LỖI CAMERA", "", "Không khởi tạo được OV3660");
        delay(2500);
    }

    blynk_begin();
    tft_show_boot("Đang kết nối Wi-Fi...");
    Serial.println("[SYS] San sang! Go WRITE:<MSSV> neu can nap MSSV vao the trang.");
#endif
}

void loop() {
#if SYSTEM_RUN_MODE == 0 || SYSTEM_RUN_MODE == 1
    wifi_tick();
#endif
    handle_serial_commands();

#if SYSTEM_RUN_MODE == 1
    blynk_tick(server_online, dashboard_state());
    // Định kỳ ping server mỗi 5 giây
    if (millis() - last_ping_ms > 5000) {
        last_ping_ms = millis();
        if (wifi_is_connected()) {
            ApiPingResult ping = api_ping_server();
            server_online = ping.ok;
            Serial.printf("[MODE 1] IP=%s | Server=%s | Session=%s\n",
                          wifi_get_ip().c_str(), ping.message.c_str(), ping.active_session_code.c_str());
        }
    }
    delay(50);

#elif SYSTEM_RUN_MODE == 2
    // Xoay vòng hiển thị 6 trạng thái trên TFT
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
            Serial.println("[MODE 3] Doc the thanh cong.");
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

    static bool connected = false;
    static bool showing_setup = false;
    if (!wifi_is_connected()) {
        if (connected || showing_setup != wifi_setup_active()) {
            showing_setup = wifi_setup_active();
            if (showing_setup) tft_show_wifi_setup(wifi_setup_password());
            else tft_show_boot("Đang kết nối lại Wi-Fi...");
        }
        connected = server_online = false;
        issue_id = issue_mssv = camera_test_id = ready_message = "";
        last_ping_ms = 0;
        blynk_tick(false, dashboard_state());
        delay(10);
        return;
    }
    if (!connected) {
        connected = was_connected = true;
        showing_setup = false;
        api_retry.reset();
        tft_show_boot("Đang đồng bộ máy chủ...");
    }
    // Only status GETs are retried. A failed attendance POST may already have committed.
    const uint32_t interval = server_online ?
        (issue_id.length() || camera_test_id.length() ? 1500UL : 5000UL) : retry_ms;
    if (!last_ping_ms || server_config_received() || millis() - last_ping_ms >= interval)
        refresh_schedule();
    blynk_tick(server_online, dashboard_state());
    static bool last_enabled = true;
    if (last_enabled != blynk_scan_enabled()) {
        last_enabled = blynk_scan_enabled();
        show_reader_state();
    }
    if (issue_id.length()) {
        pending_write_mssv = "";
        poll_card_issue();
        return;
    }

    // 1. Nếu đang ở chế độ ghi thẻ qua Serial Monitor
    if (camera_test_id.length()) pending_write_mssv = "";
    if (pending_write_mssv.length() > 0) {
        String err;
        if (rfid_write_mssv(pending_write_mssv, err)) {
            tft_show_success(pending_write_mssv, "ĐÃ GHI THẺ NFC", 1.0f);
            pending_write_mssv = "";
            delay(RESULT_DISPLAY_MS);
            show_reader_state();
        }
        delay(100);
        return;
    }

    if (!server_online || (!camera_test_id.length() && (!ready_message.length() || !blynk_scan_enabled()))) {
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
    if (card.status != RfidStatus::OK && !card.uid.length()) {
        Serial.printf("[MAIN] Loi the: %s\n", card.error_message.c_str());
        tft_show_failed("LỖI THẺ NFC", card.uid, card.error_message);
        delay(RESULT_DISPLAY_MS);
        show_reader_state();
        return;
    }

    Serial.println("[MAIN] Quet the thanh cong.");

    // 3. Hiển thị trạng thái 02: ĐANG XÁC MINH & cho sinh viên 600ms nhìn camera
    if (camera_test_id.length()) tft_show_camera_test("ĐANG CHỤP");
    else tft_show_verifying(card.mssv.length() ? card.mssv : card.uid);
    delay(600);

    // 4. Chụp ảnh khuôn mặt từ OV3660
    camera_fb_t* fb = camera_capture_jpeg();
    if (!fb) {
        tft_show_failed("LỖI CAMERA", card.mssv, "Không chụp được ảnh từ OV3660");
        delay(RESULT_DISPLAY_MS);
        show_reader_state();
        return;
    }

    // Ảnh test không đi qua API điểm danh, kể cả khi phiên test vừa hết hạn.
    if (camera_test_id.length()) {
        int code = api_send_camera_test(camera_test_id, card.uid, fb->buf, fb->len);
        camera_release_frame(fb);
        Serial.printf("[TEST] HTTP %d\n", code);
        if (code == 200) tft_show_camera_test("ĐÃ LƯU ẢNH", true);
        else tft_show_failed("TEST ẢNH", "", code == 409 ? "Đã dừng test" : "Không lưu được ảnh");
        delay(RESULT_DISPLAY_MS);
        last_ping_ms = 0;
        refresh_schedule();
        return;
    }

    // 5. Gửi MSSV + ảnh JPEG lên Backend FastAPI
    ApiVerifyResult api_res = api_verify_attendance(card.mssv, card.uid, fb->buf, fb->len);
    camera_release_frame(fb); // Giải phóng frame buffer PSRAM ngay sau khi gửi
    check_result = api_res.status == "check_result";
    if (!api_res.network_ok) last_ping_ms = 0;
    if (api_res.network_ok && api_res.status != "already_attended") {
        blynk_record(api_res.success);
    }
    blynk_tick(server_online, dashboard_state());

    // 6. Phân loại kết quả và hiển thị lên TFT
    if (!api_res.network_ok) {
        tft_show_connection_error(api_res.message);
    } else if (api_res.success) {
        tft_show_success(api_res.mssv, api_res.student_name, api_res.score);
    } else if (api_res.status == "already_attended") {
        tft_show_already_attended(api_res.mssv, api_res.student_name);
    } else if (api_res.status == "invalid_student" || api_res.status == "student_inactive") {
        tft_show_failed("THẺ KHÔNG HỢP LỆ", api_res.mssv, api_res.message);
    } else if (api_res.status == "face_mismatch" || api_res.status == "uncertain") {
        tft_show_failed("SAI KHUÔN MẶT", api_res.mssv, api_res.message);
    } else if (api_res.status == "no_face" || api_res.status == "multiple_faces" || api_res.status == "low_quality") {
        tft_show_failed("ẢNH CHƯA ĐẠT", api_res.mssv, api_res.message);
    } else if (api_res.status == "rate_limited") {
        tft_show_failed("TẠM KHÓA 30S", api_res.mssv, api_res.message);
    } else {
        tft_show_failed("THẤT BẠI", api_res.mssv, api_res.message);
    }

    delay(RESULT_DISPLAY_MS);
    show_reader_state();
#endif
}
