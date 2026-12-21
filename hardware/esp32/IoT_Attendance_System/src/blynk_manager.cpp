#include "blynk_manager.h"
#include "config.h"
#include "wifi_manager.h"
#include <ArduinoJson.h>
#include <Preferences.h>
#include "reader_tls.h"
#include "server_config.h"
#include <mqtt_client.h>
#include <atomic>

namespace {
// Only the MQTT task receives network events. The Arduino loop owns the NVS and counters.
esp_mqtt_client_handle_t client = nullptr;
QueueHandle_t redirectQueue = nullptr;
struct ServerUpdate { char data[320]; size_t length; };
QueueHandle_t updates = nullptr;
uint32_t lastConfigRequest = 0;
struct Redirect { char uri[80]; };
std::atomic<bool> online{false};
std::atomic<bool> refresh{false};
std::atomic<int> requested{-1};
Preferences prefs;
bool persistent = false;
bool enabled = true;
bool syncing = false;
uint32_t syncStarted = 0;
uint32_t successes = 0, failures = 0;
bool dirty = true;
uint32_t lastReport = 0;
String previousState;
bool previousBackend = false;

bool topicIs(esp_mqtt_event_handle_t event, const char* name) {
    return event->topic && event->topic_len == strlen(name) &&
           memcmp(event->topic, name, event->topic_len) == 0;
}

void onEvent(void*, esp_event_base_t, int32_t id, void* data) {
    auto event = static_cast<esp_mqtt_event_handle_t>(data);
    switch (id) {
        case MQTT_EVENT_CONNECTED:
            esp_mqtt_client_subscribe(event->client, "downlink/#", 1);
            break;
        case MQTT_EVENT_SUBSCRIBED:
            refresh = true;
            online = true;
            break;
        case MQTT_EVENT_DISCONNECTED:
            online = false;
            break;
        case MQTT_EVENT_DATA:
            if (event->data_len != event->total_data_len) break;
            if (topicIs(event, "downlink/ds/Attendance Enable") && event->data_len == 1) {
                char value = event->data[0];
                if (value == '0' || value == '1') requested = value - '0';
            } else if (topicIs(event, "downlink/ds/Server Config") && event->data_len > 0 &&
                       event->data_len <= 320) {
                ServerUpdate update;
                update.length = event->data_len;
                memcpy(update.data, event->data, update.length);
                xQueueOverwrite(updates, &update);
            } else if (topicIs(event, "downlink/redirect")) {
                // The token must never be sent to a third-party broker or plaintext endpoint.
                const char* regions[] = {"sgp1", "fra1", "lon1", "ny3", "blr1"};
                for (const char* region : regions) {
                    Redirect target = {};
                    int len = snprintf(target.uri, sizeof(target.uri), "mqtts://%s.blynk.cloud:8883", region);
                    if (event->data_len == len && !memcmp(event->data, target.uri, len)) {
                        xQueueOverwrite(redirectQueue, &target);
                        break;
                    }
                }
            }
            break;
    }
}

void startClient() {
    esp_mqtt_client_config_t cfg = {};
    cfg.uri = "mqtts://blynk.cloud:8883";
    cfg.username = "device";
    cfg.password = BLYNK_AUTH_TOKEN;
    cfg.keepalive = 45;
    cfg.crt_bundle_attach = esp_crt_bundle_attach;
    cfg.reconnect_timeout_ms = 10000;
    cfg.task_stack = 8192;
    client = esp_mqtt_client_init(&cfg);
    if (!client) return;
    if (esp_mqtt_client_register_event(client, MQTT_EVENT_ANY, onEvent, nullptr) != ESP_OK ||
        esp_mqtt_client_start(client) != ESP_OK) {
        esp_mqtt_client_destroy(client);
        client = nullptr;
    }
}

bool publish(const char* topic, const char* value) {
    return esp_mqtt_client_enqueue(client, topic, value, 0, 0, 0, true) >= 0;
}
}

void blynk_begin() {
    if (!strlen(BLYNK_AUTH_TOKEN)) {
        Serial.println("[Blynk] No token, dashboard disabled.");
        return;
    }
    redirectQueue = xQueueCreate(1, sizeof(Redirect));
    updates = xQueueCreate(1, sizeof(ServerUpdate));
    persistent = prefs.begin("attendance", false);
    if (persistent) enabled = prefs.getBool("enabled", true);
}

bool blynk_scan_enabled() {
    return enabled && !syncing;
}

void blynk_record(bool success) {
    if (success) ++successes;
    else ++failures;
    dirty = true;
}

void blynk_tick(bool backend, const char* state) {
    if (!redirectQueue || !updates) return;
    ServerUpdate update;
    if (xQueueReceive(updates, &update, 0) == pdTRUE) {
        server_config_receive(update.data, update.length);
    }
    if (!client) {
        static uint32_t lastTry = 0;
        if (wifi_is_connected() && wifi_time_ready() && (!lastTry || millis() - lastTry >= 10000)) {
            lastTry = millis();
            startClient();
        }
        return;
    }

    Redirect target;
    if (xQueueReceive(redirectQueue, &target, 0) == pdTRUE) {
        online = false;
        syncing = false;
        esp_mqtt_client_stop(client);
        if (esp_mqtt_client_set_uri(client, target.uri) != ESP_OK ||
            esp_mqtt_client_start(client) != ESP_OK) {
            esp_mqtt_client_destroy(client);
            client = nullptr;
        }
        return;
    }
    if (!online || !wifi_is_connected()) {
        syncing = false;
        return;
    }
    if (refresh.exchange(false)) {
        Serial.println("[Blynk] Connected, syncing Attendance Enable.");
        dirty = true;
        syncing = true;
        syncStarted = millis();
        publish("get/ds", "Attendance Enable");
        lastConfigRequest = 0;
    }
    // Also pull V6 after missed MQTT updates or an offline boot.
    if (!lastConfigRequest || millis() - lastConfigRequest >= (backend ? 600000UL : 60000UL)) {
        publish("get/ds", "Server Config");
        lastConfigRequest = millis();
    }
    int value = requested.exchange(-1);
    if (value != -1) {
        syncing = false;
        if (enabled != bool(value)) {
            enabled = bool(value);
            if (persistent) prefs.putBool("enabled", enabled);
        }
    }
    // No saved V0 value on a new device, or no reply: keep the last local setting.
    if (syncing && millis() - syncStarted < 3000) return;
    syncing = false;

    if (!enabled && backend && (!strcmp(state, "READY") || !strcmp(state, "NO_SESSION"))) {
        state = "PAUSED";
    }
    if (!dirty && previousBackend == backend && previousState == state
        && millis() - lastReport < 300000) return;

    JsonDocument report;
    report["WiFi Signal"] = wifi_get_rssi();
    report["Backend Status"] = backend ? 1 : 0;
    report["Attendance Success"] = successes;
    report["Attendance Failed"] = failures;
    report["Device Status"] = state;
    String payload;
    serializeJson(report, payload);
    if (publish("batch_ds", payload.c_str())) {
        previousBackend = backend;
        previousState = state;
        dirty = false;
        lastReport = millis();
    }
}
