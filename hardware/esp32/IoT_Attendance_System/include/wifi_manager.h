#pragma once
#include <Arduino.h>

void wifi_init();
void wifi_tick();
bool wifi_setup_active();
String wifi_setup_password();
bool wifi_is_connected();
String wifi_get_ip();
int32_t wifi_get_rssi();

bool wifi_time_ready();
