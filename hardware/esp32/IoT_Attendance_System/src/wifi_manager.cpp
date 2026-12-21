#include "wifi_manager.h"
#include "config.h"
#include <WiFi.h>
#include <time.h>

bool wifi_time_ready() {
    return time(nullptr) >= 1735689600; // Reject the unsynchronized epoch at boot.
}

bool wifi_init() {
    WiFi.mode(WIFI_STA);
    WiFi.setAutoReconnect(true);
    WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
    static bool clockStarted = false;
    if (!clockStarted) {
        configTime(0, 0, "pool.ntp.org", "time.google.com", "time.cloudflare.com");
        clockStarted = true;
    }

    Serial.printf("[WIFI] Dang ket noi toi SSID: %s", WIFI_SSID);
    unsigned long start = millis();
    while (WiFi.status() != WL_CONNECTED && (millis() - start) < WIFI_TIMEOUT_MS) {
        delay(400);
        Serial.print(".");
    }
    Serial.println();

    if (WiFi.status() == WL_CONNECTED) {
        Serial.printf("[WIFI] Ket noi thanh cong! IP: %s | RSSI: %d dBm\n",
                      WiFi.localIP().toString().c_str(), WiFi.RSSI());
        return true;
    }

    Serial.println("[WIFI] Loi: Het thoi gian ket noi Wi-Fi!");
    return false;
}

bool wifi_is_connected() {
    return WiFi.status() == WL_CONNECTED;
}

bool wifi_ensure_connected() {
    if (wifi_is_connected()) {
        return true;
    }
    Serial.println("[WIFI] Mat ket noi, dang thu ket noi lai...");
    WiFi.disconnect(false);
    return wifi_init();
}

String wifi_get_ip() {
    if (!wifi_is_connected()) {
        return "0.0.0.0";
    }
    return WiFi.localIP().toString();
}

int32_t wifi_get_rssi() {
    if (!wifi_is_connected()) {
        return 0;
    }
    return WiFi.RSSI();
}
