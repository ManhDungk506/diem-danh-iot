#include <esp_system.h>
#include <Preferences.h>
#include <ArduinoJson.h>
#include <Arduino.h>
#include <SPI.h>
#include <WiFi.h>
#include "config.h"
#include "pin_config.h"
#include "wifi_manager.h"
#include "tft_manager.h"
#include "rfid_manager.h"
#include "camera_manager.h"
#include "api_manager.h"

// ============================================================================
// FINITE STATE MACHINE (FSM) CHO SYSTEM_RUN_MODE == 0
// ============================================================================
enum class SystemFsmState {
    BOOTING,
    CONNECTING_WIFI,
    CONNECTING_SERVER,
    NO_ACTIVE_SESSION,
    READY,
    READING_CARD,
    VALIDATING_CARD,
    STUDENT_INFO,
    CAPTURING_FACE,
    VERIFYING_FACE,
    ATTENDANCE_SUCCESS,
    ATTENDANCE_LATE,
    ATTENDANCE_DUPLICATE,
    ATTENDANCE_FAILED,
    WAIT_CARD_REMOVAL,
    WAIT_WRITE_CARD,
    WRITING_CARD,
    WRITE_SUCCESS,
    WRITE_FAILED,
    RECOVERING,
    HARDWARE_ERROR
};

static const char* fsm_name(SystemFsmState st) {
    switch (st) {
        case SystemFsmState::BOOTING:              return "BOOTING";
        case SystemFsmState::CONNECTING_WIFI:      return "CONNECTING_WIFI";
        case SystemFsmState::CONNECTING_SERVER:    return "CONNECTING_SERVER";
        case SystemFsmState::NO_ACTIVE_SESSION:    return "NO_ACTIVE_SESSION";
        case SystemFsmState::READY:                return "READY";
        case SystemFsmState::READING_CARD:         return "READING_CARD";
        case SystemFsmState::VALIDATING_CARD:      return "VALIDATING_CARD";
        case SystemFsmState::STUDENT_INFO:         return "STUDENT_INFO";
        case SystemFsmState::CAPTURING_FACE:       return "CAPTURING_FACE";
        case SystemFsmState::VERIFYING_FACE:       return "VERIFYING_FACE";
        case SystemFsmState::ATTENDANCE_SUCCESS:   return "ATTENDANCE_SUCCESS";
        case SystemFsmState::ATTENDANCE_LATE:      return "ATTENDANCE_LATE";
        case SystemFsmState::ATTENDANCE_DUPLICATE: return "ATTENDANCE_DUPLICATE";
        case SystemFsmState::ATTENDANCE_FAILED:    return "ATTENDANCE_FAILED";
        case SystemFsmState::WAIT_CARD_REMOVAL:    return "WAIT_CARD_REMOVAL";
        case SystemFsmState::WAIT_WRITE_CARD:      return "WAIT_WRITE_CARD";
        case SystemFsmState::WRITING_CARD:         return "WRITING_CARD";
        case SystemFsmState::WRITE_SUCCESS:        return "WRITE_SUCCESS";
        case SystemFsmState::WRITE_FAILED:         return "WRITE_FAILED";
        case SystemFsmState::RECOVERING:           return "RECOVERING";
        case SystemFsmState::HARDWARE_ERROR:       return "HARDWARE_ERROR";
        default:                                   return "UNKNOWN";
    }
}

static SystemFsmState fsm_state = SystemFsmState::BOOTING;
static unsigned long fsm_entered_ms = 0;

// Trạng thái phiên & kết nối
static String active_session_code = "";
static String active_subject_name = "";
static String active_class_name = "";
static unsigned long last_ping_ms = 0;
static unsigned long last_heartbeat_ms = 0;
static unsigned long last_health_ms = 0;
static unsigned long last_rfid_poll_ms = 0;
static unsigned long wifi_connect_start_ms = 0;
static unsigned long last_recover_try_ms = 0;
static uint8_t hardware_retry_count = 0;
static uint8_t consecutive_ping_fails = 0;
static uint8_t card_read_retry_count = 0;
static unsigned long last_card_retry_ms = 0;
static bool cam_hardware_ok = false;
static bool rfid_hardware_ok = false;
static String recover_reason = "";

// Dữ liệu lượt điểm danh hiện tại
static String cur_card_uid = "";
static String cur_mssv = "";
static String cur_student_name = "";
static String cur_subject_name = "";
static String cur_class_name = "";
static String cur_transaction_id = "";
static uint32_t tx_seq = 0;
static uint32_t verify_seq = 0;
static uint32_t boot_nonce = 0;
static long cur_session_id = 0;
static String pending_verify_id;
static uint8_t verify_status_checks = 0;

static void save_pending_verify(const String& request_id) {
    pending_verify_id = request_id;
    verify_status_checks = 0;
    Preferences flash;
    if (!flash.begin("iot-attend", false) || !flash.putString("verify", request_id)) {
        Serial.println("[VERIFY] Khong the luu ma giao dich vao NVS");
    }
}

static void clear_pending_verify() {
    pending_verify_id = "";
    Preferences flash;
    if (flash.begin("iot-attend", false) && flash.isKey("verify")) flash.remove("verify");
}

static void restore_pending_verify() {
    Preferences flash;
    if (flash.begin("iot-attend", true)) pending_verify_id = flash.getString("verify");
}
static unsigned long last_cam_countdown_ms = 0;
static uint8_t capture_attempt = 1;
static unsigned long capture_prepare_ms = CAMERA_PREPARE_MS;
static String capture_retry_hint = "";

// Chống quẹt lặp khi giữ thẻ hoặc rút ra đưa vào quá nhanh
static String last_scanned_uid = "";
static unsigned long last_scanned_ms = 0;
static const unsigned long CARD_COOLDOWN_MS = 3500;
static uint8_t card_absent_streak = 0;
static unsigned long last_removal_poll_ms = 0;
static String removal_title = "";
static String removal_mssv = "";

// Dữ liệu cấp thẻ RFID từ Web Dashboard (hoặc WRITE:<MSSV> cục bộ)
static PendingIssuanceInfo cur_job;
static unsigned long write_job_timeout_ms = WRITE_CARD_TIMEOUT_MS;
static unsigned long last_write_check_ms = 0;
static unsigned long last_countdown_draw_ms = 0;
static bool is_local_serial_write = false;
static uint8_t write_retry_count = 0;
static unsigned long next_write_retry_ms = 0;
static bool write_checked_allowed = false;
static String write_checked_uid = "";

// Lưu báo cáo cấp thẻ phòng trường hợp ghi xong thẻ thì mất Wi-Fi/timeout Backend
static bool has_pending_job_report = false;
static String pend_rep_job_code = "";
static String pend_rep_req_id = "";
static bool pend_rep_success = false;
static String pend_rep_uid = "";
static String pend_rep_mssv = "";
static String pend_rep_fail_code = "";
static String pend_rep_fail_reason = "";

static bool store_pending_card_result() {
    Preferences saved;
    if (!saved.begin("iot-rfid", false)) return false;
    JsonDocument payload;
    payload["job"] = pend_rep_job_code;
    payload["req"] = pend_rep_req_id;
    payload["uid"] = pend_rep_uid;
    payload["mssv"] = pend_rep_mssv;
    String encoded;
    serializeJson(payload, encoded);
    return saved.putString("pending", encoded) == encoded.length();
}

static void load_pending_card_result() {
    Preferences saved;
    if (!saved.begin("iot-rfid", true)) return;
    JsonDocument payload;
    String encoded = saved.getString("pending");
    if (!encoded.length() || deserializeJson(payload, encoded)) return;
    pend_rep_job_code = payload["job"] | "";
    pend_rep_req_id = payload["req"] | "";
    pend_rep_uid = payload["uid"] | "";
    pend_rep_mssv = payload["mssv"] | "";
    pend_rep_success = true;
    has_pending_job_report = pend_rep_job_code.length() && pend_rep_uid.length();
}

static void clear_pending_card_result() {
    Preferences saved;
    if (saved.begin("iot-rfid", false) && saved.isKey("pending")) saved.remove("pending");
}

// Biến cho Mode 2 / Mode 3
static String pending_write_mssv = "";
static unsigned long write_wait_start_ms = 0;
static unsigned long last_write_log_ms = 0;
static unsigned long last_idle_log_ms = 0;
static const unsigned long WRITE_WAIT_TIMEOUT_MS = 30000;
static uint8_t tft_demo_step = 0;
static unsigned long last_tft_step_ms = 0;
static bool tft_demo_paused = false;

static void transition_to(SystemFsmState next_state) {
    if (fsm_state != next_state) {
        Serial.printf("[FSM] %s -> %s\n", fsm_name(fsm_state), fsm_name(next_state));
    }
    fsm_state = next_state;
    fsm_entered_ms = millis();
}

static void enter_wait_card_removal(const String& title, const String& mssv) {
    removal_title = title;
    removal_mssv = mssv;
    card_absent_streak = 0;
    last_removal_poll_ms = 0;
    tft_show_wait_card_removal(removal_title, removal_mssv);
    transition_to(SystemFsmState::WAIT_CARD_REMOVAL);
}

static void sync_ready_or_no_session() {
    if (active_session_code.length() > 0) {
        tft_show_ready(active_session_code, active_subject_name, active_class_name, "Wi-Fi & Server: ONLINE");
        transition_to(SystemFsmState::READY);
    } else {
        tft_show_no_session("Chua co buoi diem danh dang mo cho " + String(DEVICE_CODE));
        transition_to(SystemFsmState::NO_ACTIVE_SESSION);
    }
}

static void start_dashboard_issuance_job(const PendingIssuanceInfo& job) {
    cur_job = job;
    is_local_serial_write = false;
    String claim_err;
    if (!api_claim_issuance_job(job.job_code, claim_err)) {
        Serial.printf("[RFID-JOB] Khong claim duoc lenh %s: %s\n", job.job_code.c_str(), claim_err.c_str());
        sync_ready_or_no_session();
        return;
    }
    // Ép thời gian chờ đặt thẻ tối đa 30s theo quy trình chuẩn vận hành thực tế
    int secs = WRITE_CARD_TIMEOUT_MS / 1000;
    if (job.expires_in_seconds > 5 && job.expires_in_seconds < secs) {
        secs = job.expires_in_seconds;
    }
    write_job_timeout_ms = (unsigned long)secs * 1000UL;
    last_write_check_ms = millis();
    last_countdown_draw_ms = 0;
    write_retry_count = 0;
    next_write_retry_ms = 0;
    write_checked_allowed = false;
    write_checked_uid = "";
    tft_invalidate_cache();
    tft_show_wait_write_card(job.mssv, job.student_name, job.action_type, secs, job.job_code);
    transition_to(SystemFsmState::WAIT_WRITE_CARD);
}

// Xử lý lệnh từ Serial Monitor (hỗ trợ tất cả Mode 0..4)
static void handle_serial_commands() {
    if (!Serial.available()) return;
    String cmd = Serial.readStringUntil('\n');
    cmd.trim();
    if (cmd.length() == 0) return;

    if (cmd.length() >= 6 && cmd.substring(0, 6).equalsIgnoreCase("WRITE:")) {
        String target_mssv = cmd.substring(6);
        target_mssv.trim();
        if (target_mssv.length() < 4 || target_mssv.length() > 16) {
            Serial.printf("[CMD][LOI] MSSV '%s' khong hop le (phai dai 4..16 ky tu).\n", target_mssv.c_str());
            return;
        }
#if SYSTEM_RUN_MODE == 0
        Serial.println("[CMD] Dung Dashboard de cap the trong che do diem danh.");
        return;
#elif SYSTEM_RUN_MODE == 3
        pending_write_mssv = target_mssv;
        write_wait_start_ms = millis();
        last_write_log_ms = 0;
        Serial.printf("[CMD] Dat the thu de ghi MSSV='%s'.\n", pending_write_mssv.c_str());
#else
        Serial.println("[CMD] Lenh WRITE chi dung trong che do kiem tra RFID.");
#endif
    } else if (cmd.equalsIgnoreCase("CANCEL")) {
        pending_write_mssv = "";
        Serial.println("[CMD] Da huy che do ghi the.");
    } else if (cmd.equalsIgnoreCase("DIAG")) {
        rfid_print_diagnostics();
    } else if (cmd.length() >= 8 && cmd.substring(0, 8).equalsIgnoreCase("TFT_INV:")) {
        bool inv = (cmd.substring(8).toInt() != 0);
        tft_set_invert(inv);
        if (SYSTEM_RUN_MODE == 2) tft_run_demo_step(tft_demo_step);
    } else if (cmd.length() >= 8 && cmd.substring(0, 8).equalsIgnoreCase("TFT_BGR:")) {
        bool bgr = (cmd.substring(8).toInt() != 0);
        tft_set_color_order_bgr(bgr);
        if (SYSTEM_RUN_MODE == 2) tft_run_demo_step(tft_demo_step);
    } else if (cmd.length() >= 8 && cmd.substring(0, 8).equalsIgnoreCase("TFT_ROT:")) {
        int rot = cmd.substring(8).toInt();
        tft_set_rotation_mode((uint8_t)rot);
        if (SYSTEM_RUN_MODE == 2) tft_run_demo_step(tft_demo_step);
    } else if (cmd.length() >= 9 && cmd.substring(0, 9).equalsIgnoreCase("TFT_STEP:")) {
        int st = cmd.substring(9).toInt();
        tft_demo_step = (uint8_t)(constrain(st, 0, 11));
        tft_run_demo_step(tft_demo_step);
        last_tft_step_ms = millis();
    } else if (cmd.length() >= 9 && cmd.substring(0, 9).equalsIgnoreCase("TFT_HOLD:")) {
        tft_demo_paused = (cmd.substring(9).toInt() != 0);
        Serial.printf("[TFT] Auto-cycle: %s\n", tft_demo_paused ? "TAM DUNG" : "TIEP TUC");
    } else if (cmd.length() >= 5 && cmd.substring(0, 5).equalsIgnoreCase("GAIN:")) {
        int lvl = cmd.substring(5).toInt();
        if (lvl < 0 || lvl > 7) {
            Serial.println("[CMD][LOI] GAIN phai tu 0 den 7 (vd: GAIN:4 = 33dB mac dinh, GAIN:7 = 48dB max).");
        } else {
            rfid_set_gain((byte)lvl);
        }
    } else if (cmd.equalsIgnoreCase("PING")) {
        ApiPingResult ping = api_ping_server();
        Serial.printf("[PING] OK=%d | Session=%s | Msg=%s\n",
                      ping.ok, ping.active_session_code.c_str(), ping.message.c_str());
    } else if (cmd.equalsIgnoreCase("CAM_BENCH")) {
        camera_run_benchmark();
    } else if (cmd.equalsIgnoreCase("CAM_SVGA_8")) {
        camera_set_profile(FRAMESIZE_SVGA, 8, 2);
    } else if (cmd.equalsIgnoreCase("CAM_SVGA_10")) {
        camera_set_profile(FRAMESIZE_SVGA, 10, 2);
    } else if (cmd.equalsIgnoreCase("CAM_VGA_8")) {
        camera_set_profile(FRAMESIZE_VGA, 8, 2);
    } else if (cmd.equalsIgnoreCase("CAM_VGA_10")) {
        camera_set_profile(FRAMESIZE_VGA, 10, 2);
    } else {
        Serial.println("[CMD] Lenh ho tro: WRITE:<MSSV> | CANCEL | DIAG | CAM_BENCH | CAM_VGA_8/10 | CAM_SVGA_8/10 | PING");
    }
}

void setup() {
    boot_nonce = esp_random();
#if SYSTEM_RUN_MODE == 0
    load_pending_card_result();
    restore_pending_verify();
#endif
    Serial.begin(115200);
    delay(800);
    Serial.println("\n====================================================");
    Serial.println("  IOT ATTENDANCE SYSTEM - ESP32-S3-N16R8 FIRMWARE   ");
    Serial.printf ("  Mode: %d | Flash: %uMB | PSRAM: %u bytes | FW: %s\n",
                  SYSTEM_RUN_MODE, ESP.getFlashChipSize() / (1024 * 1024), ESP.getPsramSize(), FIRMWARE_VERSION);
    Serial.println("====================================================");

    // Giữ CS của TFT và RC522 ở mức HIGH trước khi khởi tạo bus SPI dùng chung
#if TFT_PIN_CS >= 0
    pinMode(TFT_PIN_CS, OUTPUT);
    digitalWrite(TFT_PIN_CS, HIGH);
#endif
    pinMode(RC522_PIN_SS, OUTPUT);
    digitalWrite(RC522_PIN_SS, HIGH);

    // Khởi tạo bus SPI chung cho ST7796S (10MHz) và RC522 (1MHz)
    SPI.begin(SHARED_SPI_SCK, SHARED_SPI_MISO, SHARED_SPI_MOSI, RC522_PIN_SS);
    Serial.printf("[SPI] Khoi tao SPI.begin(SCK=%d, MISO=%d, MOSI=%d, SS=%d) | TFT_CS=%d | RC522_RST=%d\n",
                  SHARED_SPI_SCK, SHARED_SPI_MISO, SHARED_SPI_MOSI, RC522_PIN_SS, TFT_PIN_CS, RC522_PIN_RST);

#if SYSTEM_RUN_MODE == 1
    if (wifi_init()) {
        ApiPingResult ping = api_ping_server();
        Serial.printf("[MODE 1] Ping Server -> OK=%d, Msg=%s\n", ping.ok, ping.message.c_str());
    }
#elif SYSTEM_RUN_MODE == 2
    tft_init(&SPI);
    tft_show_boot("Che do Test TFT ST7796S 480x320");
    delay(1200);
    tft_demo_step = 0;
    tft_run_demo_step(tft_demo_step);
    last_tft_step_ms = millis();
    Serial.println("[MODE 2] Lenh ho tro: TFT_INV:0/1 | TFT_BGR:0/1 | TFT_ROT:1/3 | TFT_STEP:0..11 | TFT_HOLD:0/1");
#elif SYSTEM_RUN_MODE == 3
    if (!rfid_init(&SPI)) {
        Serial.println("[MODE 3][LOI] Khoi tao RC522 THAT BAI! Kiem tra day SPI/nguon 3.3V hoac go DIAG.");
    }
    Serial.println("[MODE 3] Cham the vao RC522 de doc, hoac go WRITE:<MSSV> | CANCEL | DIAG");
#elif SYSTEM_RUN_MODE == 4
    camera_init();
#else
    // ========================================================================
    // CHẾ ĐỘ CHÍNH (MODE 0): TÍCH HỢP FSM TOÀN HỆ THỐNG (KHÔNG BLOCKING)
    // ========================================================================
    transition_to(SystemFsmState::BOOTING);
    tft_init(&SPI);
    tft_show_boot("Kiem tra RC522 & Camera OV3660");

    rfid_hardware_ok = rfid_init(&SPI);
    cam_hardware_ok = camera_init();

    if (!rfid_hardware_ok || !cam_hardware_ok) {
        recover_reason = !rfid_hardware_ok ? "RC522 khong phan hoi SPI" : "Camera OV3660 khoi tao that bai";
        Serial.printf("[BOOT][LOI] %s -> Chuyen RECOVERING\n", recover_reason.c_str());
        tft_show_recovering(recover_reason);
        transition_to(SystemFsmState::RECOVERING);
        last_recover_try_ms = millis();
    } else {
        WiFi.mode(WIFI_STA);
        WiFi.setAutoReconnect(true);
        WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
        wifi_connect_start_ms = millis();
        tft_show_connecting_wifi(WIFI_SSID);
        transition_to(SystemFsmState::CONNECTING_WIFI);
    }
    Serial.println("[SYS] Mode 0 FSM da khoi dong! Ho tro DIAG | PING | WRITE:<MSSV>.");
#endif
}

#if SYSTEM_RUN_MODE == 0
static void maybe_send_background_heartbeat(unsigned long now) {
    if (!wifi_is_connected()) return;
    if (now - last_heartbeat_ms < 15000) return;

    // Không gửi heartbeat khi đang chụp frame trực tiếp hoặc đang bận đọc/ghi SPI
    if (fsm_state == SystemFsmState::CAPTURING_FACE && (now - fsm_entered_ms) >= capture_prepare_ms) {
        return;
    }

    switch (fsm_state) {
        case SystemFsmState::NO_ACTIVE_SESSION:
        case SystemFsmState::READY:
        case SystemFsmState::STUDENT_INFO:
        case SystemFsmState::CAPTURING_FACE:
        case SystemFsmState::ATTENDANCE_SUCCESS:
        case SystemFsmState::ATTENDANCE_LATE:
        case SystemFsmState::ATTENDANCE_DUPLICATE:
        case SystemFsmState::ATTENDANCE_FAILED:
        case SystemFsmState::WAIT_CARD_REMOVAL:
        case SystemFsmState::WAIT_WRITE_CARD:
        case SystemFsmState::WRITE_SUCCESS:
        case SystemFsmState::WRITE_FAILED: {
            last_heartbeat_ms = now;
            bool ok = api_send_heartbeat(fsm_name(fsm_state), rfid_hardware_ok, cam_hardware_ok);
            Serial.printf("[HEARTBEAT] state=%s | ok=%d | FreeHeap=%u | FreePSRAM=%u\n",
                          fsm_name(fsm_state), ok ? 1 : 0, ESP.getFreeHeap(), ESP.getFreePsram());
            break;
        }
        default:
            break;
    }
}

static void run_mode0_fsm() {
    unsigned long now = millis();
    // Heartbeat chạy độc lập hoàn toàn với render TFT và không ghi đè trạng thái FSM
    maybe_send_background_heartbeat(now);

    switch (fsm_state) {
        case SystemFsmState::CONNECTING_WIFI: {
            if (wifi_is_connected()) {
                Serial.printf("[WIFI] Da ket noi! IP=%s | RSSI=%d dBm\n", wifi_get_ip().c_str(), wifi_get_rssi());
                tft_show_connecting_server(SERVER_BASE_URL);
                transition_to(SystemFsmState::CONNECTING_SERVER);
                last_ping_ms = 0;
            } else if (now - wifi_connect_start_ms >= WIFI_TIMEOUT_MS) {
                tft_show_wifi_lost("Het thoi gian ket noi Wi-Fi " + String(WIFI_SSID));
                recover_reason = "Mat ket noi Wi-Fi";
                last_recover_try_ms = now;
                transition_to(SystemFsmState::RECOVERING);
            }
            break;
        }

        case SystemFsmState::CONNECTING_SERVER: {
            if (!wifi_is_connected()) {
                tft_show_wifi_lost("Mat song Wi-Fi khi ket noi server");
                recover_reason = "Mat ket noi Wi-Fi";
                last_recover_try_ms = now;
                transition_to(SystemFsmState::RECOVERING);
                break;
            }
            if (last_ping_ms == 0 || (now - last_ping_ms) >= 2500) {
                last_ping_ms = now;
                api_send_heartbeat("MODE_0_INIT", rfid_hardware_ok, cam_hardware_ok);
                if (has_pending_job_report || pending_verify_id.length()) {
                    recover_reason = "Dang doi soat giao dich...";
                    last_recover_try_ms = now;
                    transition_to(SystemFsmState::RECOVERING);
                    break;
                }
                ApiPingResult ping = api_ping_server();
                if (ping.ok) {
                    active_session_code = ping.active_session_code;
                    active_subject_name = ping.subject_name;
                    active_class_name = ping.class_name;
                    last_heartbeat_ms = now;
                    last_health_ms = now;
                    if (ping.pending_job.has_job) {
                        start_dashboard_issuance_job(ping.pending_job);
                    } else {
                        sync_ready_or_no_session();
                    }
                } else {
                    tft_show_connection_error(ping.message);
                    recover_reason = ping.message;
                    last_recover_try_ms = now;
                    transition_to(SystemFsmState::RECOVERING);
                }
            }
            break;
        }

        case SystemFsmState::NO_ACTIVE_SESSION:
        case SystemFsmState::READY: {
            if (!wifi_is_connected()) {
                tft_show_wifi_lost("Mat ket noi Wi-Fi trong luc cho");
                recover_reason = "Mat ket noi Wi-Fi";
                last_recover_try_ms = now;
                transition_to(SystemFsmState::RECOVERING);
                break;
            }

            // Kiểm tra sức khỏe RC522 định kỳ mỗi 10 giây (giảm tải SPI ở trạng thái chờ)
            if (now - last_health_ms >= 10000) {
                last_health_ms = now;
                if (!rfid_check_health()) {
                    recover_reason = "RC522 mat phan hoi SPI/Anten";
                    api_report_device_event("rfid_spi_lost", "error", recover_reason);
                    tft_show_recovering(recover_reason);
                    last_recover_try_ms = now;
                    transition_to(SystemFsmState::RECOVERING);
                    break;
                }
            }

            // Đồng bộ buổi học & kiểm tra lệnh cấp thẻ từ Dashboard mỗi 5 giây (tránh sụt áp Wi-Fi dày)
            if (now - last_ping_ms >= 5000) {
                last_ping_ms = now;
                ApiPingResult ping = api_ping_server();
                if (!ping.ok) {
                    consecutive_ping_fails++;
                    Serial.printf("[API] Ping that bai (%u/2): %s\n", consecutive_ping_fails, ping.message.c_str());
                    if (consecutive_ping_fails >= 2) {
                        consecutive_ping_fails = 0;
                        tft_show_connection_error(ping.message);
                        recover_reason = ping.message;
                        last_recover_try_ms = now;
                        transition_to(SystemFsmState::RECOVERING);
                    }
                    break;
                }
                consecutive_ping_fails = 0;
                bool session_changed = (ping.active_session_code != active_session_code) ||
                                       (ping.subject_name != active_subject_name) ||
                                       (ping.class_name != active_class_name);
                active_session_code = ping.active_session_code;
                active_subject_name = ping.subject_name;
                active_class_name = ping.class_name;

                if (ping.pending_job.has_job) {
                    start_dashboard_issuance_job(ping.pending_job);
                    break;
                }
                if (session_changed ||
                    (active_session_code.length() > 0 && fsm_state == SystemFsmState::NO_ACTIVE_SESSION) ||
                    (active_session_code.length() == 0 && fsm_state == SystemFsmState::READY)) {
                    sync_ready_or_no_session();
                    break;
                }
            }

            // Chỉ quét thẻ điểm danh mỗi 220ms khi ở READY (giảm tải SPI/RF trên nguồn 3.3V nhưng vẫn nhạy ~0.2s)
            if (fsm_state == SystemFsmState::READY && (now - last_rfid_poll_ms) >= 220) {
                last_rfid_poll_ms = now;
                RfidReadResult card = rfid_poll_card();
                if (card.status == RfidStatus::NO_CARD) {
                    break;
                }
                if (card.status == RfidStatus::EMPTY_OR_INVALID) {
                    last_scanned_uid = card.uid;
                    last_scanned_ms = now;
                    tft_show_invalid_card("THE CHUA DANG KY", card.uid, "", "The trang hoac chua duoc ghi MSSV hop le");
                    api_report_device_event("blank_card_tap", "warning", "Quet the trang UID=" + card.uid);
                    transition_to(SystemFsmState::ATTENDANCE_FAILED);
                    break;
                }
                if (card.status != RfidStatus::OK) {
                    // Cho phép retry tối đa 3 lần khi gặp lỗi giao tiếp RF tạm thời
                    card_read_retry_count = 1;
                    last_card_retry_ms = now;
                    tft_show_reading_card("Dang doc lai du lieu the...");
                    transition_to(SystemFsmState::READING_CARD);
                    break;
                }

                // Chống quẹt lặp quá nhanh cùng 1 thẻ trong thời gian cooldown
                if (card.uid == last_scanned_uid && (now - last_scanned_ms) < CARD_COOLDOWN_MS) {
                    Serial.printf("[FSM] Bo qua quet lap UID=%s trong cooldown.\n", card.uid.c_str());
                    sync_ready_or_no_session();
                    break;
                }

                cur_card_uid = card.uid;
                cur_mssv = card.mssv;
                cur_student_name = "";
                cur_subject_name = active_subject_name;
                cur_class_name = active_class_name;
                tft_show_reading_card("Da nhan the. Dang kiem tra thong tin...");
                transition_to(SystemFsmState::VALIDATING_CARD);
            }
            break;
        }

        case SystemFsmState::READING_CARD: {
            // Retry đọc thẻ tối đa 3 lần (cách 110ms) để chống nhiễu SPI/RF thoáng qua
            if (now - last_card_retry_ms < 110) {
                break;
            }
            last_card_retry_ms = now;
            RfidReadResult card = rfid_poll_card();
            if (card.status == RfidStatus::OK) {
                if (card.uid == last_scanned_uid && (now - last_scanned_ms) < CARD_COOLDOWN_MS) {
                    sync_ready_or_no_session();
                    break;
                }
                cur_card_uid = card.uid;
                cur_mssv = card.mssv;
                cur_student_name = "";
                cur_subject_name = active_subject_name;
                cur_class_name = active_class_name;
                tft_show_reading_card("Da nhan the. Dang kiem tra thong tin...");
                transition_to(SystemFsmState::VALIDATING_CARD);
                break;
            }
            if (card.status == RfidStatus::EMPTY_OR_INVALID) {
                last_scanned_uid = card.uid;
                last_scanned_ms = now;
                tft_show_invalid_card("THE CHUA DANG KY", card.uid, "", "The trang hoac chua duoc ghi MSSV hop le");
                api_report_device_event("blank_card_tap", "warning", "Quet the trang UID=" + card.uid);
                transition_to(SystemFsmState::ATTENDANCE_FAILED);
                break;
            }
            card_read_retry_count++;
            if (card_read_retry_count >= 3) {
                tft_show_failed("KHONG DOC DUOC THE", card.uid, "Vui long giu yen the cach dau doc 1cm roi thu lai");
                api_report_device_event("rfid_read_error", "warning", card.error_message);
                transition_to(SystemFsmState::ATTENDANCE_FAILED);
            }
            break;
        }

        case SystemFsmState::VALIDATING_CARD: {
            ApiPrecheckResult pre = api_precheck_card(cur_mssv, cur_card_uid);
            if (!pre.network_ok) {
                tft_show_connection_error(pre.message);
                recover_reason = pre.message;
                last_recover_try_ms = now;
                transition_to(SystemFsmState::RECOVERING);
                break;
            }
            cur_mssv = pre.mssv;
            cur_student_name = pre.student_name;
            if (pre.subject_name.length() > 0) cur_subject_name = pre.subject_name;
            if (pre.class_name.length() > 0) cur_class_name = pre.class_name;

            if (!pre.valid) {
                last_scanned_uid = cur_card_uid;
                last_scanned_ms = now;
                if (pre.result_code == "ALREADY_ATTENDED") {
                    tft_show_already_attended(cur_mssv, cur_student_name, pre.message);
                    transition_to(SystemFsmState::ATTENDANCE_DUPLICATE);
                } else if (pre.result_code == "CARD_NOT_REGISTERED" ||
                           pre.result_code == "CARD_LOCKED" ||
                           pre.result_code == "CARD_REVOKED" ||
                           pre.result_code == "CARD_UID_MISMATCH") {
                    String card_title = "THE KHONG HOP LE";
                    if (pre.result_code == "CARD_NOT_REGISTERED") card_title = "THE CHUA DANG KY";
                    else if (pre.result_code == "CARD_LOCKED") card_title = "THE DANG BI KHOA";
                    else if (pre.result_code == "CARD_REVOKED") card_title = "THE DA THU HOI";
                    else if (pre.result_code == "CARD_UID_MISMATCH") card_title = "SAI CHU THE RFID";
                    tft_show_invalid_card(card_title, cur_card_uid, cur_mssv, pre.message);
                    transition_to(SystemFsmState::ATTENDANCE_FAILED);
                } else {
                    String fail_title = "KHONG HOP LE";
                    if (pre.result_code == "NOT_ENROLLED") fail_title = "KHONG THUOC LOP";
                    else if (pre.result_code == "FACE_NOT_REGISTERED") fail_title = "CHUA CO ANH AI";
                    else if (pre.result_code == "STUDENT_NOT_FOUND") fail_title = "SAI MA SINH VIEN";
                    else if (pre.result_code == "STUDENT_INACTIVE") fail_title = "TAI KHOAN BI KHOA";
                    else if (pre.result_code == "RATE_LIMITED") fail_title = "TAM KHOA 30 GIAY";
                    else if (pre.result_code == "SESSION_CLOSED" || pre.result_code == "AMBIGUOUS_SESSION" || pre.result_code == "NO_ACTIVE_SESSION") {
                        fail_title = "PHIEN DA DONG";
                        active_session_code = "";
                    }
                    tft_show_failed(fail_title, cur_mssv, pre.message, cur_student_name);
                    transition_to(SystemFsmState::ATTENDANCE_FAILED);
                }
                break;
            }

            capture_attempt = 1;
            capture_prepare_ms = CAMERA_PREPARE_MS;
            capture_retry_hint = "";
            cur_session_id = pre.session_id;
            cur_transaction_id = String(DEVICE_CODE) + "_TX_" + String(boot_nonce, HEX) + "_" + String(++tx_seq);
            tft_show_student_info(cur_mssv, cur_student_name, cur_subject_name, cur_class_name);
            transition_to(SystemFsmState::STUDENT_INFO);
            break;
        }

        case SystemFsmState::STUDENT_INFO: {
            if (!wifi_is_connected()) {
                tft_show_wifi_lost("Mat ket noi Wi-Fi truoc khi chup anh");
                recover_reason = "Mat ket noi Wi-Fi";
                last_recover_try_ms = now;
                transition_to(SystemFsmState::RECOVERING);
                break;
            }
            if (now - fsm_entered_ms < STUDENT_INFO_DISPLAY_MS) {
                break;
            }
            last_cam_countdown_ms = 0;
            tft_show_look_at_camera(
                cur_mssv, cur_student_name, cur_subject_name, cur_class_name,
                (int)(capture_prepare_ms / 1000), capture_attempt, MAX_CAPTURE_ATTEMPTS, capture_retry_hint
            );
            transition_to(SystemFsmState::CAPTURING_FACE);
            break;
        }

        case SystemFsmState::CAPTURING_FACE: {
            if (!wifi_is_connected()) {
                tft_show_wifi_lost("Mat ket noi Wi-Fi truoc khi chup anh");
                recover_reason = "Mat ket noi Wi-Fi";
                last_recover_try_ms = now;
                transition_to(SystemFsmState::RECOVERING);
                break;
            }
            // Đếm ngược non-blocking (5s lần đầu, 3s cho các lần tự động chụp lại)
            unsigned long elapsed_cam = now - fsm_entered_ms;
            if (elapsed_cam < capture_prepare_ms) {
                if (last_cam_countdown_ms == 0 || (now - last_cam_countdown_ms) >= 250) {
                    last_cam_countdown_ms = now;
                    int remain_s = (int)((capture_prepare_ms - elapsed_cam + 999) / 1000);
                    tft_update_camera_countdown(remain_s);
                }
                break;
            }
            tft_update_camera_countdown(0);
            if (!cam_hardware_ok || !camera_is_ready()) {
                tft_show_hardware_error("CAMERA OV3660", "Camera chua san sang de chup anh");
                api_report_device_event("camera_not_ready", "error", "OV3660 chua san sang");
                transition_to(SystemFsmState::ATTENDANCE_FAILED);
                break;
            }

            camera_fb_t* fb = camera_capture_jpeg();
            if (!fb) {
                api_report_device_event("camera_capture_failed", "error", "Khong lay duoc frame JPEG hop le");
                if (capture_attempt < MAX_CAPTURE_ATTEMPTS) {
                    capture_attempt++;
                    capture_prepare_ms = CAMERA_RETRY_PREPARE_MS;
                    capture_retry_hint = "Camera chua lay duoc anh, dang thu chup lai...";
                    last_cam_countdown_ms = 0;
                    tft_show_look_at_camera(
                        cur_mssv, cur_student_name, cur_subject_name, cur_class_name,
                        (int)(capture_prepare_ms / 1000), capture_attempt, MAX_CAPTURE_ATTEMPTS, capture_retry_hint
                    );
                    transition_to(SystemFsmState::CAPTURING_FACE);
                } else {
                    tft_show_failed("LOI CAMERA", cur_mssv, "Khong chup duoc anh JPEG tu OV3660 sau 3 lan thu", cur_student_name);
                    transition_to(SystemFsmState::ATTENDANCE_FAILED);
                }
                break;
            }

            transition_to(SystemFsmState::VERIFYING_FACE);
            tft_show_verifying(cur_mssv, cur_student_name, cur_subject_name);

            String req_id = String(DEVICE_CODE) + "_" + String(boot_nonce, HEX) + "_" + String(++verify_seq);
            save_pending_verify(req_id);
            ApiVerifyResult api_res = api_verify_attendance(
                cur_mssv, cur_card_uid, req_id, fb->buf, fb->len, cur_transaction_id, capture_attempt, cur_session_id
            );

            // Nếu timeout (Backend có thể đã xử lý & lưu thành công), thử gửi lại đúng 1 lần cùng request_id (idempotent)
            if (!api_res.network_ok && wifi_is_connected()) {
                Serial.printf("[API] Timeout -> Retry 1 lan voi cung request_id=%s\n", req_id.c_str());
                api_res = api_verify_attendance(
                    cur_mssv, cur_card_uid, req_id, fb->buf, fb->len, cur_transaction_id, capture_attempt, cur_session_id
                );
            }

            // Luôn giải phóng framebuffer PSRAM ngay sau khi gửi xong
            camera_release_frame(fb);
            fb = nullptr;

            last_scanned_uid = cur_card_uid;
            last_scanned_ms = millis();

            if (!api_res.network_ok) {
                tft_show_recovering("Dang xac nhan ket qua diem danh...");
                recover_reason = api_res.message;
                last_recover_try_ms = millis();
                transition_to(SystemFsmState::RECOVERING);
                break;
            }

            clear_pending_verify();
            if (api_res.success) {
                String disp_name = api_res.student_name.length() ? api_res.student_name : cur_student_name;
                String disp_sub = api_res.subject_name.length() ? api_res.subject_name : cur_subject_name;
                String disp_cls = api_res.class_name.length() ? api_res.class_name : cur_class_name;
                if (api_res.attendance_status == "late" || api_res.status == "late") {
                    tft_show_late(api_res.mssv, disp_name, api_res.score, disp_sub, disp_cls);
                    transition_to(SystemFsmState::ATTENDANCE_LATE);
                } else {
                    tft_show_success(api_res.mssv, disp_name, api_res.score, disp_sub, disp_cls);
                    transition_to(SystemFsmState::ATTENDANCE_SUCCESS);
                }
            } else if (api_res.status == "already_attended") {
                tft_show_already_attended(api_res.mssv, api_res.student_name.length() ? api_res.student_name : cur_student_name, api_res.message);
                transition_to(SystemFsmState::ATTENDANCE_DUPLICATE);
            } else if (api_res.status == "card_not_registered" ||
                       api_res.status == "card_locked" ||
                       api_res.status == "card_revoked" ||
                       api_res.status == "card_uid_mismatch") {
                tft_show_invalid_card("THE KHONG HOP LE", cur_card_uid, api_res.mssv, api_res.message);
                transition_to(SystemFsmState::ATTENDANCE_FAILED);
            } else if ((api_res.retryable || api_res.result_code == "LOW_QUALITY" || api_res.result_code == "NO_FACE" || api_res.result_code == "INVALID_IMAGE") &&
                       capture_attempt < MAX_CAPTURE_ATTEMPTS) {
                // Tự động chụp lại tối đa 2 lần (tổng 3 lần) cho lỗi mờ/tối/sáng/không thấy mặt mà không quét lại thẻ
                capture_attempt++;
                capture_prepare_ms = CAMERA_RETRY_PREPARE_MS;
                if (api_res.quality_issue == "BLUR") {
                    capture_retry_hint = "Anh bi mo! Giu yen khuon mat va khong rung tay";
                } else if (api_res.quality_issue == "TOO_DARK") {
                    capture_retry_hint = "Anh qua toi! Huong mat ve phia co anh sang";
                } else if (api_res.quality_issue == "TOO_BRIGHT") {
                    capture_retry_hint = "Anh bi choi sang! Tranh anh den chieu thang";
                } else if (api_res.result_code == "NO_FACE") {
                    capture_retry_hint = "Khong thay khuon mat! Dua mat vao giua camera";
                } else {
                    capture_retry_hint = "Anh chua dat, he thong dang chup lai...";
                }
                Serial.printf("[FSM] Tu dong chup lai lan %u/%u | Ly do: %s\n",
                              capture_attempt, MAX_CAPTURE_ATTEMPTS, capture_retry_hint.c_str());
                last_cam_countdown_ms = 0;
                tft_show_look_at_camera(
                    cur_mssv, cur_student_name, cur_subject_name, cur_class_name,
                    (int)(capture_prepare_ms / 1000), capture_attempt, MAX_CAPTURE_ATTEMPTS, capture_retry_hint
                );
                transition_to(SystemFsmState::CAPTURING_FACE);
            } else {
                String err_title = "DIEM DANH THAT BAI";
                if (api_res.status == "face_mismatch" || api_res.status == "uncertain") err_title = "SAI KHUON MAT";
                else if (api_res.status == "multiple_faces") err_title = "NHIEU KHUON MAT";
                else if (api_res.status == "no_face" || api_res.status == "low_quality" || api_res.status == "invalid_image") err_title = "ANH CHUA DAT";
                else if (api_res.status == "rate_limited") err_title = "TAM KHOA 30 GIAY";
                else if (api_res.status == "not_in_class") err_title = "KHONG THUOC LOP";
                else if (api_res.status == "session_closed" || api_res.status == "ambiguous_session") {
                    err_title = "PHIEN DA DONG";
                    active_session_code = "";
                }
                String disp_msg = api_res.message;
                if (capture_attempt >= MAX_CAPTURE_ATTEMPTS &&
                    (api_res.status == "low_quality" || api_res.status == "no_face")) {
                    disp_msg = "Da thu chup 3 lan khong dat. " + disp_msg;
                }
                tft_show_failed(err_title, api_res.mssv, disp_msg, api_res.student_name.length() ? api_res.student_name : cur_student_name);
                transition_to(SystemFsmState::ATTENDANCE_FAILED);
            }
            break;
        }

        case SystemFsmState::ATTENDANCE_SUCCESS:
        case SystemFsmState::ATTENDANCE_LATE:
        case SystemFsmState::ATTENDANCE_DUPLICATE:
        case SystemFsmState::ATTENDANCE_FAILED:
        case SystemFsmState::WRITE_SUCCESS:
        case SystemFsmState::WRITE_FAILED: {
            unsigned long display_duration_ms = SUCCESS_DISPLAY_MS;
            if (fsm_state == SystemFsmState::ATTENDANCE_LATE) display_duration_ms = LATE_DISPLAY_MS;
            else if (fsm_state == SystemFsmState::ATTENDANCE_DUPLICATE) display_duration_ms = DUPLICATE_DISPLAY_MS;
            else if (fsm_state == SystemFsmState::ATTENDANCE_FAILED) display_duration_ms = FAILED_DISPLAY_MS;
            else if (fsm_state == SystemFsmState::WRITE_SUCCESS) display_duration_ms = WRITE_SUCCESS_DISPLAY_MS;
            else if (fsm_state == SystemFsmState::WRITE_FAILED) display_duration_ms = WRITE_FAILED_DISPLAY_MS;

            if (now - fsm_entered_ms >= display_duration_ms) {
                enter_wait_card_removal(
                    (fsm_state == SystemFsmState::WRITE_SUCCESS || fsm_state == SystemFsmState::WRITE_FAILED)
                        ? String("Da xong thao tac ghi the")
                        : String("Da xong luot diem danh"),
                    (fsm_state == SystemFsmState::WRITE_SUCCESS || fsm_state == SystemFsmState::WRITE_FAILED)
                        ? cur_job.mssv
                        : cur_mssv
                );
            }
            break;
        }

        case SystemFsmState::WAIT_CARD_REMOVAL: {
            if (now - last_removal_poll_ms >= 150) {
                last_removal_poll_ms = now;
                if (rfid_is_card_still_present()) {
                    card_absent_streak = 0;
                } else {
                    card_absent_streak++;
                    if (card_absent_streak >= 3) {
                        last_scanned_ms = millis();
                        last_ping_ms = 0;
                        sync_ready_or_no_session();
                    }
                }
            }
            break;
        }

        case SystemFsmState::WAIT_WRITE_CARD: {
            unsigned long elapsed = now - fsm_entered_ms;
            if (elapsed >= write_job_timeout_ms) {
                if (!is_local_serial_write && cur_job.job_code.length() > 0) {
                    String req_id = "JOBREP_" + cur_job.job_code + "_" + String(millis());
                    api_report_issuance_job(cur_job.job_code, req_id, false, "", "", "TIMEOUT", "Het 30 giay cho dat the len RC522");
                }
                cur_job.has_job = false;
                tft_show_write_failed(cur_job.mssv, "", "Het 30 giay cho dat the trang len RC522");
                transition_to(SystemFsmState::WRITE_FAILED);
                break;
            }

            // Cập nhật đếm ngược mỗi 1 giây trên TFT (chỉ vẽ vùng đếm ngược, không nháy màn hình)
            if (now - last_countdown_draw_ms >= 1000) {
                last_countdown_draw_ms = now;
                int remain_s = (int)((write_job_timeout_ms - elapsed + 999) / 1000);
                tft_update_write_countdown(remain_s);
            }

            // Kiểm tra Dashboard có hủy lệnh không mỗi 2.5 giây (khi chưa bước vào retry ghi)
            if (!is_local_serial_write && write_retry_count == 0 && (now - last_write_check_ms >= 2500)) {
                last_write_check_ms = now;
                ApiPingResult ping = api_ping_server();
                if (ping.ok && (!ping.pending_job.has_job || ping.pending_job.job_code != cur_job.job_code)) {
                    Serial.printf("[RFID-JOB] Lenh %s da bi huy hoac het han tren Backend.\n", cur_job.job_code.c_str());
                    cur_job.has_job = false;
                    sync_ready_or_no_session();
                    break;
                }
            }

            if (next_write_retry_ms > 0 && now < next_write_retry_ms) {
                break;
            }

            // Quét xem người dùng đã đặt thẻ trắng vào RC522 chưa (hoặc đang retry ghi lại)
            if (now - last_rfid_poll_ms >= 120) {
                last_rfid_poll_ms = now;
                String card_uid = write_checked_uid;
                String block_mssv, inspect_err;

                if (!write_checked_allowed) {
                    bool detected = false;
                    if (!rfid_inspect_card_for_write(card_uid, block_mssv, inspect_err, &detected)) {
                        if (detected) {
                            write_retry_count++;
                            if (write_retry_count < 3) {
                                Serial.printf("[RFID-JOB] Doc kiem tra the chom chon lan %u/3, thu lai sau 250ms...\n", write_retry_count);
                                next_write_retry_ms = now + 250;
                                break;
                            }
                            if (!is_local_serial_write) {
                                String req_id = "JOBREP_" + cur_job.job_code + "_" + String(millis());
                                api_report_issuance_job(cur_job.job_code, req_id, false, card_uid, "", "CARD_INSPECT_FAILED", inspect_err);
                            }
                            cur_job.has_job = false;
                            tft_show_write_failed(cur_job.mssv, card_uid, inspect_err);
                            transition_to(SystemFsmState::WRITE_FAILED);
                        }
                        break;
                    }

                    // Kiểm tra chống ghi đè thẻ của sinh viên khác trên Backend (1 lần cho UID này)
                    if (!is_local_serial_write) {
                        ApiCheckCardResult chk = api_check_card_before_write(cur_job.job_code, card_uid, block_mssv);
                        if (!chk.network_ok) {
                            tft_show_connection_error(chk.message);
                            recover_reason = chk.message;
                            last_recover_try_ms = millis();
                            transition_to(SystemFsmState::RECOVERING);
                            break;
                        }
                        if (!chk.allowed) {
                            String req_id = "JOBREP_" + cur_job.job_code + "_" + String(millis());
                            api_report_issuance_job(cur_job.job_code, req_id, false, card_uid, "", chk.error_code, chk.message);
                            cur_job.has_job = false;
                            tft_show_write_failed(cur_job.mssv, card_uid, chk.message);
                            transition_to(SystemFsmState::WRITE_FAILED);
                            break;
                        }
                    }
                    write_checked_allowed = true;
                    write_checked_uid = card_uid;
                    write_retry_count = 0;
                    tft_show_writing_card(cur_job.mssv, card_uid);
                }

                // Thực hiện ghi MSSV vào Block 4 + đọc lại xác minh (retry tối đa 3 lần nếu giao tiếp RF thoáng qua)
                String write_err, written_uid;
                bool write_detected = false;
                bool write_ok = rfid_write_mssv(cur_job.mssv, write_err, &write_detected, &written_uid,
                                                    is_local_serial_write ? "" : write_checked_uid);
                String final_uid = written_uid.length() ? written_uid : card_uid;

                if (!write_ok) {
                    write_retry_count++;
                    if (write_retry_count < 3 && (millis() - fsm_entered_ms + 400) < write_job_timeout_ms) {
                        Serial.printf("[RFID-JOB] Ghi Block 4 thu lai lan %u/3...\n", write_retry_count + 1);
                        next_write_retry_ms = millis() + 300;
                        break;
                    }
                    if (!is_local_serial_write) {
                        String req_id = "JOBREP_" + cur_job.job_code + "_" + String(millis());
                        api_report_issuance_job(cur_job.job_code, req_id, false, final_uid, "", "WRITE_BLOCK4_FAILED", write_err);
                    }
                    cur_job.has_job = false;
                    tft_show_write_failed(cur_job.mssv, final_uid, write_err);
                    transition_to(SystemFsmState::WRITE_FAILED);
                    break;
                }

                if (is_local_serial_write) {
                    cur_job.has_job = false;
                    tft_show_write_success(cur_job.mssv, cur_job.student_name, final_uid);
                    transition_to(SystemFsmState::WRITE_SUCCESS);
                    break;
                }

                String req_id = "JOBREP_" + cur_job.job_code + "_" + String(millis());
                has_pending_job_report = true;
                pend_rep_job_code = cur_job.job_code;
                pend_rep_req_id = req_id;
                pend_rep_success = true;
                pend_rep_uid = final_uid;
                pend_rep_mssv = cur_job.mssv;
                pend_rep_fail_code = "";
                pend_rep_fail_reason = "";
                if (!store_pending_card_result()) Serial.println("[RFID-JOB] Khong ghi duoc ket qua vao NVS");
                ApiJobReportResult rep = api_report_issuance_job(cur_job.job_code, req_id, true, final_uid, cur_job.mssv, "", "");
                if (!rep.network_ok) {
                    recover_reason = "Da ghi the nhung mat ket noi Server. Dang dong bo lai...";
                    tft_show_recovering(recover_reason);
                    last_recover_try_ms = millis();
                    transition_to(SystemFsmState::RECOVERING);
                    break;
                }

                cur_job.has_job = false;
                has_pending_job_report = false;
                clear_pending_card_result();
                if (rep.success) {
                    last_scanned_uid = final_uid;
                    last_scanned_ms = millis();
                    tft_show_write_success(cur_job.mssv, cur_job.student_name, final_uid);
                    transition_to(SystemFsmState::WRITE_SUCCESS);
                } else {
                    tft_show_write_failed(cur_job.mssv, final_uid, rep.message);
                    transition_to(SystemFsmState::WRITE_FAILED);
                }
            }
            break;
        }

        case SystemFsmState::WRITING_CARD:
            // Trạng thái chuyển tiếp đồng bộ trong case WAIT_WRITE_CARD
            break;

        case SystemFsmState::RECOVERING: {
            if (now - last_recover_try_ms < 3000) {
                break;
            }
            last_recover_try_ms = now;

            // 1. Khôi phục phần cứng RC522 / Camera nếu cần
            if (!rfid_hardware_ok || !rfid_check_health()) {
                rfid_hardware_ok = rfid_init(&SPI);
                if (!rfid_hardware_ok) {
                    hardware_retry_count++;
                    if (hardware_retry_count >= 5) {
                        tft_show_hardware_error("RC522 SPI", "Khong giao tiep duoc voi RC522 sau nhieu lan thu");
                        transition_to(SystemFsmState::HARDWARE_ERROR);
                    }
                    break;
                }
            }
            if (!cam_hardware_ok) {
                cam_hardware_ok = camera_init();
                if (!cam_hardware_ok) {
                    hardware_retry_count++;
                    if (hardware_retry_count >= 5) {
                        tft_show_hardware_error("CAMERA OV3660", "Khong khoi tao duoc camera OV3660");
                        transition_to(SystemFsmState::HARDWARE_ERROR);
                    }
                    break;
                }
            }
            hardware_retry_count = 0;

            // 2. Khôi phục Wi-Fi
            if (!wifi_is_connected()) {
                WiFi.disconnect(false);
                WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
                wifi_connect_start_ms = now;
                tft_show_connecting_wifi(WIFI_SSID);
                transition_to(SystemFsmState::CONNECTING_WIFI);
                break;
            }

            // 3. Nếu có báo cáo ghi thẻ đang chờ đồng bộ sau khi mất mạng -> gửi lại ngay (idempotent)
            if (has_pending_job_report) {
                ApiJobReportResult rep = api_report_issuance_job(
                    pend_rep_job_code, pend_rep_req_id, pend_rep_success,
                    pend_rep_uid, pend_rep_mssv, pend_rep_fail_code, pend_rep_fail_reason
                );
                if (rep.network_ok) {
                    has_pending_job_report = false;
                    clear_pending_card_result();
                    cur_job.has_job = false;
                    if (rep.success) {
                        tft_show_write_success(pend_rep_mssv, cur_job.student_name, pend_rep_uid);
                        transition_to(SystemFsmState::WRITE_SUCCESS);
                    } else {
                        tft_show_write_failed(pend_rep_mssv, pend_rep_uid, rep.message);
                        transition_to(SystemFsmState::WRITE_FAILED);
                    }
                    break;
                }
            }

            if (pending_verify_id.length()) {
                ApiVerifyResult result = api_get_verify_result(pending_verify_id);
                if (result.network_ok && result.success) {
                    clear_pending_verify();
                    if (result.attendance_status == "late") {
                        tft_show_late(result.mssv, result.student_name, result.score, result.subject_name, result.class_name);
                        transition_to(SystemFsmState::ATTENDANCE_LATE);
                    } else {
                        tft_show_success(result.mssv, result.student_name, result.score, result.subject_name, result.class_name);
                        transition_to(SystemFsmState::ATTENDANCE_SUCCESS);
                    }
                } else if (result.network_ok) {
                    clear_pending_verify();
                    tft_show_failed("DIEM DANH THAT BAI", result.mssv, result.message, result.student_name);
                    transition_to(SystemFsmState::ATTENDANCE_FAILED);
                } else if (result.http_code >= 400 && result.http_code < 500 && ++verify_status_checks >= 3) {
                    clear_pending_verify();
                    tft_show_failed("CHUA XAC NHAN", cur_mssv, "Vui long quet lai the de kiem tra ket qua.");
                    transition_to(SystemFsmState::ATTENDANCE_FAILED);
                }
                break;
            }

            // 4. Kết nối lại Server
            transition_to(SystemFsmState::CONNECTING_SERVER);
            last_ping_ms = 0;
            break;
        }

        case SystemFsmState::HARDWARE_ERROR: {
            // Cố gắng tự phục hồi chậm mỗi 15 giây, không treo vĩnh viễn
            if (now - last_recover_try_ms >= 15000) {
                last_recover_try_ms = now;
                hardware_retry_count = 0;
                transition_to(SystemFsmState::RECOVERING);
            }
            break;
        }

        default:
            sync_ready_or_no_session();
            break;
    }
}
#endif

void loop() {
    handle_serial_commands();

#if SYSTEM_RUN_MODE == 1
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
    if (!tft_demo_paused && (millis() - last_tft_step_ms >= tft_get_demo_step_delay(tft_demo_step))) {
        tft_demo_step = (uint8_t)((tft_demo_step + 1) % 12);
        tft_run_demo_step(tft_demo_step);
        last_tft_step_ms = millis();
    }
    delay(20);

#elif SYSTEM_RUN_MODE == 3
    if (pending_write_mssv.length() > 0) {
        if (!rfid_is_ready()) {
            Serial.printf("[MODE 3][LOI] Huy lenh WRITE:%s vi RC522 chua ket noi (VersionReg/Anten loi). Go DIAG de kiem tra.\n",
                          pending_write_mssv.c_str());
            pending_write_mssv = "";
            delay(1000);
            return;
        }

        unsigned long elapsed_ms = millis() - write_wait_start_ms;
        if (elapsed_ms >= WRITE_WAIT_TIMEOUT_MS) {
            Serial.printf("[MODE 3][TIMEOUT] Het %lus cho nhung khong phat hien duoc the tren RC522! Huy lenh WRITE:%s.\n",
                          WRITE_WAIT_TIMEOUT_MS / 1000, pending_write_mssv.c_str());
            pending_write_mssv = "";
            delay(500);
            return;
        }

        String err;
        bool card_detected = false;
        if (rfid_write_mssv(pending_write_mssv, err, &card_detected)) {
            pending_write_mssv = "";
            Serial.println("[MODE 3] Hoan tat ghi the. Hay nhac the ra roi cham lai de kiem tra doc.");
            delay(1500);
        } else if (card_detected) {
            Serial.printf("[MODE 3][LOI GHI THE] %s (Giu/cham lai the de thu lai hoac go CANCEL)\n", err.c_str());
            delay(1200);
        } else if (millis() - last_write_log_ms >= 2500) {
            last_write_log_ms = millis();
            unsigned long remain_s = (WRITE_WAIT_TIMEOUT_MS - elapsed_ms + 999) / 1000;
            Serial.printf("[MODE 3][CHO THE] Dang cho cham the MIFARE 1K de ghi '%s' (con %lus, go CANCEL de huy)...\n",
                          pending_write_mssv.c_str(), remain_s);
        }
    } else if (!rfid_is_ready()) {
        if (millis() - last_idle_log_ms >= 3000) {
            last_idle_log_ms = millis();
            Serial.println("[MODE 3][CANH BAO] RC522 KHONG SAN SANG (loi giao tiep SPI hoac anten tat). Go DIAG de xem thanh ghi.");
        }
        delay(200);
    } else {
        RfidReadResult card = rfid_poll_card();
        if (card.status == RfidStatus::OK) {
            last_idle_log_ms = millis();
            Serial.printf("[MODE 3] DOC THE OK -> UID=%s | Loai=%s | MSSV=%s\n",
                          card.uid.c_str(), card.card_type.c_str(), card.mssv.c_str());
            delay(1200);
        } else if (card.status != RfidStatus::NO_CARD) {
            last_idle_log_ms = millis();
            Serial.printf("[MODE 3][LOI DOC THE] UID=%s | Loai=%s | %s\n",
                          card.uid.c_str(), card.card_type.c_str(), card.error_message.c_str());
            delay(1000);
        } else if (millis() - last_idle_log_ms >= 5000) {
            last_idle_log_ms = millis();
            Serial.println("[MODE 3][CHO THE] Chua phat hien the tren RC522 (Anten dang bat, dang quet...). Cham the sat mat anten hoac go DIAG.");
        }
    }
    delay(100);

#elif SYSTEM_RUN_MODE == 4
    camera_fb_t* fb = camera_capture_jpeg();
    if (fb) {
        camera_release_frame(fb);
    }
    delay(3000);

#else
    run_mode0_fsm();
    delay(15);
#endif
}
