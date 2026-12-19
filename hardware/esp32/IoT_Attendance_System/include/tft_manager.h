#pragma once
#include <Arduino.h>
#include <SPI.h>

void tft_init(SPIClass* spi_bus);
void tft_invalidate_cache();
String tft_to_ascii_vi(const String& utf8);

// Các màn hình FSM 480x320 (hỗ trợ đầy đủ 18+ trạng thái, không dấu tiếng Việt, không nhấp nháy)
void tft_show_boot(const String& subtitle);
void tft_show_connecting_wifi(const String& ssid);
void tft_show_wifi_lost(const String& reason = "Dang thu ket noi lai Wi-Fi...");
void tft_show_connecting_server(const String& server_url);
void tft_show_connection_error(const String& reason);
void tft_show_no_session(const String& reason = "Chua co phien diem danh dang mo");

void tft_show_ready(
    const String& session_code = "",
    const String& subject_name = "",
    const String& class_name = "",
    const String& conn_status = "Wi-Fi & Server: ONLINE"
);
void tft_show_reading_card(const String& hint = "Dang doc UID & MSSV tu the RFID...");
void tft_show_student_info(
    const String& mssv,
    const String& student_name,
    const String& subject_name = "",
    const String& class_name = ""
);
void tft_show_look_at_camera(
    const String& mssv,
    const String& student_name,
    const String& subject_name = "",
    const String& class_name = "",
    int remain_sec = 5,
    uint8_t attempt = 1,
    uint8_t max_attempts = 3,
    const String& retry_hint = ""
);
void tft_update_camera_countdown(int remain_sec);
void tft_show_verifying(const String& mssv, const String& student_name = "", const String& subject_name = "");
void tft_show_success(
    const String& mssv,
    const String& student_name,
    float score,
    const String& subject_name = "",
    const String& class_name = ""
);
void tft_show_late(
    const String& mssv,
    const String& student_name,
    float score,
    const String& subject_name = "",
    const String& class_name = ""
);
void tft_show_already_attended(const String& mssv, const String& student_name, const String& reason = "");
void tft_show_failed(
    const String& error_title,
    const String& mssv,
    const String& reason,
    const String& student_name = ""
);
void tft_show_invalid_card(
    const String& title,
    const String& card_uid,
    const String& mssv,
    const String& reason
);

void tft_show_wait_card_removal(const String& title, const String& mssv);
void tft_show_wait_write_card(
    const String& mssv,
    const String& student_name,
    const String& action_type,
    int remain_sec,
    const String& job_code = ""
);
void tft_update_write_countdown(int remain_sec);
void tft_show_writing_card(const String& mssv, const String& card_uid);
void tft_show_write_success(const String& mssv, const String& student_name, const String& card_uid);
void tft_show_write_failed(const String& mssv, const String& card_uid, const String& reason);
void tft_show_recovering(const String& reason);
void tft_show_hardware_error(const String& component, const String& reason);

// Kiểm thử màn hình ST7796S 480x320 ở Mode 2 (màu RGB/Trắng/Đen, chữ và 6 trạng thái)
void tft_show_color_test(uint8_t test_index);
void tft_run_demo_step(uint8_t step_index);
uint16_t tft_get_demo_step_delay(uint8_t step_index);
void tft_run_demo_cycle();

// Tinh chỉnh hiển thị trực tiếp qua Serial Monitor khi test phần cứng
void tft_set_invert(bool invert);
void tft_set_color_order_bgr(bool use_bgr);
void tft_set_rotation_mode(uint8_t rot);
