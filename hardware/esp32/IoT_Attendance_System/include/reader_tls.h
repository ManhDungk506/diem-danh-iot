#pragma once
#include <esp_err.h>

// Arduino's WiFiClientSecure shadows esp_crt_bundle.h with an Arduino-only
// adapter. Both IDF clients use the SDK's embedded CA bundle from libmbedtls.
extern "C" esp_err_t esp_crt_bundle_attach(void* conf);
