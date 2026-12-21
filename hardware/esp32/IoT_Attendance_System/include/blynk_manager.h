#pragma once

void blynk_begin();
void blynk_tick(bool backend, const char* state);
bool blynk_scan_enabled();
void blynk_record(bool success);
