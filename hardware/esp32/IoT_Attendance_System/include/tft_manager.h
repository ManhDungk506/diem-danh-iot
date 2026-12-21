#pragma once
#include <Arduino.h>
#include <SPI.h>

void tft_show_wifi_setup(const String& password);
void tft_init(SPIClass* spi_bus);
void tft_show_boot(const String& subtitle);
void tft_show_paused();
void tft_show_ready(const String& session_info = "");
void tft_show_camera_test(const String& message, bool saved = false);
void tft_show_card_issue(const String& mssv, const String& uid = "");
void tft_show_verifying(const String& mssv);
void tft_show_success(const String& mssv, const String& student_name, float score);
void tft_show_failed(const String& error_title, const String& mssv, const String& reason);
void tft_show_already_attended(const String& mssv, const String& student_name);
void tft_show_connection_error(const String& reason);
void tft_run_demo_cycle();
