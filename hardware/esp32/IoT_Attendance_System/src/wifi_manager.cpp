#include "wifi_manager.h"
#include "config.h"
#include "retry.h"
#include "wifi_page.h"
#include <WiFi.h>
#include <ArduinoJson.h>
#include <DNSServer.h>
#include <Preferences.h>
#include <WebServer.h>
#include <time.h>

namespace {
constexpr int BOOT_BUTTON = 0;
constexpr uint32_t SETUP_AFTER = 20000, SETUP_DURATION = 300000, TRIAL_DURATION = 60000;
constexpr size_t MAX_SAVED = 5;
struct Network {
    String name, password;
};
Network saved[MAX_SAVED], trial;
size_t count = 0;
uint8_t attempted = 0;
RetryDelay retry;
enum class State { WAITING, SCANNING, CONNECTING, ONLINE };
State state = State::WAITING;
uint32_t offlineAt, stateAt, waitMs, portalAt, trialAt;
bool portal = false, manual = false, scanRequested = false;
String apPassword, nonce, options, message;
IPAddress apIP(192, 168, 4, 1);
WebServer web(apIP, 80);
DNSServer dns;

void remember(const Network& network) {
    if (!network.name.length() || network.name.length() > 32 || network.password.length() > 63) return;
    size_t i = 0;
    while (i < count && saved[i].name != network.name) ++i;
    if (i == count && count < MAX_SAVED) ++count;
    if (i == MAX_SAVED) --i;
    for (; i > 0; --i) saved[i] = saved[i-1];
    saved[0] = network;
}

void loadNetworks() {
    remember({WIFI_SSID, WIFI_PASSWORD});
    Preferences store;
    if (!store.begin("wifi-v1", true)) return;
    JsonDocument doc;
    auto error = deserializeJson(doc, store.getString("networks", "[]"));
    store.end();
    if (error) return;
    for (JsonArray pair : doc.as<JsonArray>()) {
        remember({pair[0] | "", pair[1] | ""});
    }
}

bool persist() {
    JsonDocument doc;
    for (size_t i = count; i > 0; --i) {
        JsonArray pair = doc.add<JsonArray>();
        pair.add(saved[i-1].name);
        pair.add(saved[i-1].password);
    }
    String data;
    if (doc.overflowed() || !serializeJson(doc, data)) return false;
    Preferences store;
    if (!store.begin("wifi-v1", false)) return false;
    bool ok = store.putString("networks", data) == data.length();
    store.end();
    return ok;
}

void waitFor(uint32_t delayMs) {
    state = State::WAITING;
    stateAt = millis();
    waitMs = delayMs;
}

void connectTo(const Network& network) {
    WiFi.disconnect(false);
    WiFi.begin(network.name.c_str(), network.password.c_str());
    state = State::CONNECTING;
    stateAt = millis();
}

void home() {
    String html = FPSTR(WIFI_PAGE);
    html.replace("%NONCE%", nonce);
    html.replace("%STATUS%", message);
    html.replace("%OPTIONS%", options);
    if (trial.name.length()) web.sendHeader("Refresh", "8; url=/");
    web.sendHeader("Cache-Control", "no-store");
    web.sendHeader("Referrer-Policy", "no-referrer");
    web.sendHeader("Content-Security-Policy", "default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'");
    web.send(200, "text/html; charset=utf-8", html);
}

void saveNetwork() {
    if (web.arg("nonce") != nonce) return web.send(403);
    Network n{web.arg("ssid"), web.arg("pass")};
    if (!n.name.length() || n.name.length() > 32 || n.password.length() > 63 ||
        strlen(n.name.c_str()) != n.name.length() || strlen(n.password.c_str()) != n.password.length() ||
        (n.password.length() && n.password.length() < 8)) {
        message = "Tên mạng cần 1–32 byte. Mật khẩu cần 8–63 byte hoặc để trống cho mạng mở.";
        return home();
    }
    message = "Đang thử kết nối trong 60 giây. Nếu sai mật khẩu, bạn có thể nhập lại.";
    web.sendHeader("Location", "/");
    web.send(303);
    manual = true;
    trial = n;
    portalAt = trialAt = millis();
    scanRequested = false;
    WiFi.disconnect(false);
    if (state != State::SCANNING) waitFor(500);
}

void initRoutes() {
    web.on("/", HTTP_GET, home);
    web.on("/save", HTTP_POST, saveNetwork);
    web.on("/scan", HTTP_GET, [] {
        if (web.arg("n") != nonce) return web.send(403);
        if (!trial.name.length()) {
            scanRequested = true;
            message = "Đang quét. Tải lại trang sau vài giây.";
        }
        web.sendHeader("Refresh", "4; url=/");
        home();
    });
    web.onNotFound([] {
        web.sendHeader("Location", "http://192.168.4.1/");
        web.send(302);
    });
}

String randomHex() {
    char buf[17];
    snprintf(buf, sizeof buf, "%08X%08X", unsigned(esp_random()), unsigned(esp_random()));
    return String(buf);
}

void openPortal(bool forced) {
    if (portal) return;
    apPassword = randomHex().substring(0, 12);
    nonce = randomHex();
    if (!WiFi.mode(WIFI_AP_STA) || !WiFi.softAPConfig(apIP, apIP, IPAddress(255,255,255,0)) ||
        !WiFi.softAP("Attendance-Setup", apPassword.c_str(), 1, false, 2)) {
        WiFi.mode(WIFI_STA);
        offlineAt = millis();
        return;
    }
    manual = forced;
    if (forced) {
        WiFi.disconnect(false);
        if (state != State::SCANNING) waitFor(0);
    }
    message = "Chọn mạng có Internet. Mạch giữ nguyên cấu hình cũ nếu kết nối thất bại.";
    portal = scanRequested = true;
    portalAt = millis();
    dns.start(53, "*", apIP);
    web.begin();
    Serial.println("[WIFI] WIFI_SETUP");
}

void closePortal() {
    if (!portal) return;
    web.stop();
    dns.stop();
    WiFi.softAPdisconnect(true);
    WiFi.mode(WIFI_STA);
    portal = manual = scanRequested = false;
    apPassword = nonce = options = "";
    trial = {};
}

void finishScan(int found) {
    int best = -1, strength = -1000;
    if (portal) options = "";
    for (int i = 0; i < found; ++i) {
        String name = WiFi.SSID(i);
        if (portal && i < 24 && name.length()) {
            String escaped = name;
            escaped.replace("&", "&amp;");
            escaped.replace("<", "&lt;");
            escaped.replace(">", "&gt;");
            escaped.replace("\"", "&quot;");
            options += "<option value=\"" + escaped + "\">" + escaped + " (" +
                       String(WiFi.RSSI(i)) + " dBm)</option>";
        }
        for (size_t j = 0; j < count; ++j) {
            if (!(attempted & (1 << j)) && name == saved[j].name && WiFi.RSSI(i) > strength) {
                best = j;
                strength = WiFi.RSSI(i);
            }
        }
    }
    WiFi.scanDelete();
    if (manual) {
        if (!trial.name.length()) message = "Đã quét xong. Chọn mạng hoặc nhập tên Wi-Fi.";
        return waitFor(0);
    }
    // Also try hidden networks. Rotate after failures so a bad password cannot starve alternatives.
    if (best < 0) {
        for (size_t i = 0; i < count; ++i) {
            if (!(attempted & (1 << i))) { best = i; break; }
        }
    }
    if (best < 0) return waitFor(retry.next());
    attempted |= 1 << best;
    if (attempted == (1 << count) - 1) attempted = 0;
    connectTo(saved[best]);
}

bool heldBoot() {
    static uint32_t pressedAt = 0;
    static bool fired = false;
    if (digitalRead(BOOT_BUTTON) == HIGH) {
        pressedAt = 0;
        fired = false;
    } else if (!pressedAt) pressedAt = millis();
    else if (!fired && millis() - pressedAt >= 5000) {
        fired = true;
        return true;
    }
    return false;
}
}

bool wifi_time_ready() {
    return time(nullptr) >= 1735689600;
}

void wifi_init() {
    pinMode(BOOT_BUTTON, INPUT_PULLUP);
    WiFi.persistent(false);
    WiFi.setAutoReconnect(false);
    WiFi.mode(WIFI_STA);
    configTime(0, 0, "pool.ntp.org", "time.google.com", "time.cloudflare.com");
    loadNetworks();
    initRoutes();
    offlineAt = millis();
    waitFor(0);
}

void wifi_tick() {
    if (heldBoot()) openPortal(true);
    if (portal) {
        dns.processNextRequest();
        web.handleClient();
    }
    const uint32_t now = millis();
    if (state == State::ONLINE) {
        if (WiFi.status() == WL_CONNECTED) return;
        offlineAt = now;
        waitFor(retry.next());
        Serial.println("[WIFI] RECONNECTING");
        return;
    }
    if (state == State::CONNECTING && WiFi.status() == WL_CONNECTED &&
        (!trial.name.length() || trial.name == WiFi.SSID())) {
        if (trial.name.length()) {
            remember(trial);
            if (!persist()) Serial.println("[WIFI] NVS save failed, using RAM only.");
        }
        closePortal();
        state = State::ONLINE;
        attempted = 0;
        retry.reset();
        Serial.println("[WIFI] Connected");
        return;
    }
    if (!portal && now - offlineAt >= SETUP_AFTER) openPortal(false);
    else if (portal && now - portalAt >= SETUP_DURATION) {
        WiFi.disconnect(false);
        closePortal();
        offlineAt = now;
        attempted = 0;
        waitFor(0);
        return;
    }
    if (trial.name.length() && now - trialAt >= TRIAL_DURATION) {
        trial = {};
        message = "Chưa kết nối được. Kiểm tra tên, mật khẩu và băng tần 2,4 GHz. Mạch sẽ thử lại mạng cũ.";
        WiFi.disconnect(false);
        manual = false;
        attempted = 0;
        retry.reset();
        waitFor(10000);
        return;
    }
    if (state == State::SCANNING) {
        int found = WiFi.scanComplete();
        if (found != WIFI_SCAN_RUNNING) finishScan(found);
    } else if (state == State::CONNECTING) {
        if (now - stateAt >= WIFI_TIMEOUT_MS) {
            WiFi.disconnect(false);
            waitFor(trial.name.length() ? 2000 : retry.next());
        }
    } else if (scanRequested || (now - stateAt >= waitMs && !manual)) {
        scanRequested = false;
        state = State::SCANNING;
        int found = WiFi.scanNetworks(true);
        if (found != WIFI_SCAN_RUNNING) finishScan(found);
    } else if (trial.name.length() && now - stateAt >= waitMs) {
        connectTo(trial);
    }
}

bool wifi_setup_active() { return portal; }
String wifi_setup_password() { return apPassword; }
bool wifi_is_connected() { return state == State::ONLINE && WiFi.status() == WL_CONNECTED; }
String wifi_get_ip() { return wifi_is_connected() ? WiFi.localIP().toString() : String("0.0.0.0"); }
int32_t wifi_get_rssi() { return wifi_is_connected() ? WiFi.RSSI() : 0; }
