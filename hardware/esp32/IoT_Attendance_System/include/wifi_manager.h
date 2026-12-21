#pragma once
#include <Arduino.h>

bool wifi_init();
bool wifi_is_connected();
bool wifi_ensure_connected();
String wifi_get_ip();
int32_t wifi_get_rssi();

bool wifi_time_ready();
