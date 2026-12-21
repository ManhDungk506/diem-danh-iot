#pragma once
#include <Arduino.h>

// The Arduino loop owns these functions. MQTT only copies the untrusted payload.
void server_config_receive(const char* data, size_t length);
bool server_config_pending();
bool server_config_received();
String server_origin();
String server_candidate();
bool server_accept();
bool server_needs_sync();
