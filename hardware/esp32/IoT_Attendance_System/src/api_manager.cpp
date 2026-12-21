#include "api_manager.h"
#include "config.h"
#include "reader_key.h"
#include "wifi_manager.h"
#include <WiFi.h>
#include <ArduinoJson.h>
#include "reader_tls.h"
#include "server_config.h"
#include <esp_http_client.h>
#include <esp_system.h>

namespace {
// Keep the original LAN demo available only on private IPv4 addresses.
bool allowed_origin(const String& origin) {
    if (origin.startsWith("https://")) {
        String host = origin.substring(8);
        return host.length() && host.indexOf('/') < 0 && host.indexOf('@') < 0 &&
               host.indexOf('?') < 0 && host.indexOf('#') < 0;
    }
    if (!ALLOW_LAN_HTTP || !origin.startsWith("http://")) return false;
    String host = origin.substring(7);
    int colon = host.indexOf(':');
    if (colon >= 0) {
        String port = host.substring(colon + 1);
        if (port.toInt() <= 0 || port.toInt() > 65535 || String(port.toInt()) != port) return false;
        host.remove(colon);
    }
    IPAddress ip;
    if (!ip.fromString(host) || ip.toString() != host) return false;
    return ip[0] == 10 || (ip[0] == 192 && ip[1] == 168) ||
           (ip[0] == 172 && ip[1] >= 16 && ip[1] <= 31);
}

// One request per instance. Stream the camera buffer without duplicating it in RAM.
class ReaderRequest {
    esp_http_client_handle_t client = nullptr;
public:
    ReaderRequest() = default;
    ReaderRequest(const ReaderRequest&) = delete;
    ReaderRequest& operator=(const ReaderRequest&) = delete;
    ~ReaderRequest() {
        if (client) esp_http_client_cleanup(client);
    }

    bool open(const String& path, const String& contentType = "", size_t size = 0,
              const String& cardUid = "", const String& origin = server_origin()) {
        if (!allowed_origin(origin) || !wifi_is_connected()) return false;
        bool secure = origin.startsWith("https://");
        if (secure && !wifi_time_ready()) return false;
        String url = origin + path;
        esp_http_client_config_t cfg = {};
        cfg.url = url.c_str();
        cfg.method = contentType.length() ? HTTP_METHOD_POST : HTTP_METHOD_GET;
        cfg.timeout_ms = HTTP_TIMEOUT_MS;
        cfg.disable_auto_redirect = true;
        cfg.buffer_size_tx = 1024;
        if (secure) cfg.crt_bundle_attach = esp_crt_bundle_attach;
        client = esp_http_client_init(&cfg);
        if (!client) return false;
        if (esp_http_client_set_header(client, "X-Reader-Code", DEVICE_CODE) != ESP_OK ||
            esp_http_client_set_header(client, "X-Reader-Key", CARD_READER_KEY) != ESP_OK) return false;
        if (contentType.length()) {
            esp_http_client_set_header(client, "Content-Type", contentType.c_str());
        } else {
            esp_http_client_set_header(client, "X-Camera-Test", "1");
        }
        if (cardUid.length()) esp_http_client_set_header(client, "X-Card-UID", cardUid.c_str());
        return esp_http_client_open(client, size) == ESP_OK;
    }

    bool send(const uint8_t* data, size_t len) {
        while (len) {
            int written = esp_http_client_write(client, (const char*)data, len > 2048 ? 2048 : len);
            if (written <= 0) return false;
            data += written;
            len -= written;
        }
        return true;
    }

    bool send(const String& data) {
        return send((const uint8_t*)data.c_str(), data.length());
    }

    int response(JsonDocument& doc) {
        int length = esp_http_client_fetch_headers(client);
        if (length < 0) return -1;
        int code = esp_http_client_get_status_code(client);
        if (length > 4096) return code == 200 ? -2 : code;
        String body;
        char chunk[384];
        // The IDF client removes chunk framing. Never interpret an incomplete 200 as success.
        // fetch_headers may already have buffered part or all of the body.
        for (;;) {
            int n = esp_http_client_read(client, chunk, sizeof(chunk));
            if (n <= 0) break;
            if (body.length() + n > 4096 || !body.concat(chunk, n)) return code == 200 ? -2 : code;
            if (length > 0 && body.length() == length) break;
        }
        if (!esp_http_client_is_complete_data_received(client) || deserializeJson(doc, body) ||
            !doc.is<JsonObject>()) return code == 200 ? -2 : code;
        return code;
    }
};
}

static ApiPingResult ping_origin(const String& origin) {
    ApiPingResult res;
    res.ok = false;

    if (!wifi_is_connected()) {
        res.message = "Mất kết nối Wi-Fi";
        return res;
    }

    if (!allowed_origin(origin)) {
        res.message = "Đang chờ Server Config V6";
        return res;
    }
    if (origin.startsWith("https://") && !wifi_time_ready()) {
        res.message = "Đang đồng bộ giờ NTP";
        return res;
    }

    ReaderRequest request;
    JsonDocument doc;
    int code = request.open(API_PING_PATH, "", 0, "", origin) ? request.response(doc) : -1;
    if (code == 200) {
        res.ok = doc["online"] | false;
        res.active_session_code = doc["active_session_code"] | "";
        res.class_code = doc["class_code"] | "";
        res.issue_id = doc["issue_id"] | "";
        res.issue_mssv = doc["issue_mssv"] | "";
        res.camera_test_id = doc["camera_test_id"] | "";
        res.active_count = doc["active_count"] | 0;
        res.subject_name = doc["subject_name"] | "";
        res.message = doc["message"] | "OK";
    } else if (code == 403) {
        res.message = "Sai khóa đầu đọc";
    } else if (code < 0) {
        res.message = code == -2 ? "Phản hồi API không hợp lệ" : "Kiểm tra mạng và TLS";
    } else {
        res.message = "Lỗi máy chủ HTTP " + String(code);
    }
    return res;
}

ApiPingResult api_ping_server() {
    static uint32_t lastTrial = 0;
    static String lastUrl;
    if (wifi_is_connected() && server_config_pending()) {
        String url = server_candidate();
        if (url != lastUrl || millis() - lastTrial >= 15000) {
            lastUrl = url;
            lastTrial = millis();
            ApiPingResult trial = ping_origin(url);
            if (trial.ok && server_accept()) {
                Serial.println("[API] Signed origin verified and saved.");
                return trial;
            }
            Serial.println("[API] Candidate not activated, keeping previous origin.");
        }
    }
    return ping_origin(server_origin());
}

int api_send_camera_test(const String& test_id, const String& uid, uint8_t* jpeg, size_t length) {
    ReaderRequest request;
    JsonDocument response;
    String path = "/api/v1/camera-tests/" + test_id + "/capture";
    if (!request.open(path, "image/jpeg", length, uid) || !request.send(jpeg, length)) return -1;
    int code = request.response(response);
    return code == 200 && !(response["saved"] | false) ? -2 : code;
}

static int post_issue(const String& issue, const char* action, JsonDocument& data, JsonDocument& response) {
    ReaderRequest request;
    String body;
    serializeJson(data, body);
    String path = "/api/v1/card-issues/" + issue + action;
    if (!request.open(path, "application/json", body.length()) || !request.send(body)) return -1;
    return request.response(response);
}

bool api_reserve_card(const String& issue, const String& uid, const String& mssv, String& error) {
    JsonDocument data, response;
    data["card_uid"] = uid;
    int status = post_issue(issue, "/reserve", data, response);
    if (status == 200 && mssv == (response["mssv"] | "")) return true;
    error = response["detail"] | "Không thể xác nhận UID với máy chủ.";
    return false;
}

bool api_report_card(const String& issue, const String& uid, const String& readback, const String& error) {
    JsonDocument data;
    data["card_uid"] = uid;
    data["readback"] = readback;
    data["error"] = error;
    for (int i = 0; i < 3; ++i) {
        JsonDocument response;
        int status = post_issue(issue, "/result", data, response);
        if (status == 200) return response["status"] == "completed";
        if (status >= 400 && status < 500) return false;
        delay(400);
    }
    return false;
}

ApiVerifyResult api_verify_attendance(const String& mssv, const String& uid, const uint8_t* jpeg_buf, size_t jpeg_len) {
    ApiVerifyResult res;
    res.network_ok = false;
    res.success = false;
    res.mssv = mssv;
    res.score = 0.0f;
    res.http_code = 0;

    if (!wifi_is_connected()) {
        res.status = "wifi_error";
        res.message = "Mất kết nối Wi-Fi";
        return res;
    }

    if (!jpeg_buf || jpeg_len == 0) {
        res.status = "camera_error";
        res.message = "Dữ liệu ảnh JPEG rỗng";
        return res;
    }

    String boundary = "----ESP32S3AttendanceBoundary";
    String req_id = "ESP32_" + String(esp_random(), HEX) + "_" + String(millis());

    String part_mssv = "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"mssv\"\r\n\r\n" +
        mssv + "\r\n";

    part_mssv += "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"card_uid\"\r\n\r\n" + uid + "\r\n";

    String part_dev = "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"device_code\"\r\n\r\n" +
        String(DEVICE_CODE) + "\r\n";

    String part_req = "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"request_id\"\r\n\r\n" +
        req_id + "\r\n";

    String part_img_head = "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"image\"; filename=\"face.jpg\"\r\n"
        "Content-Type: image/jpeg\r\n\r\n";

    String part_tail = "\r\n--" + boundary + "--\r\n";

    size_t content_length = part_mssv.length() + part_dev.length() + part_req.length() +
                            part_img_head.length() + jpeg_len + part_tail.length();

    ReaderRequest request;
    if (!request.open(API_VERIFY_PATH, "multipart/form-data; boundary=" + boundary, content_length)) {
        res.status = "server_unreachable";
        res.message = "Không kết nối được API";
        return res;
    }
    JsonDocument doc;
    if (request.send(part_mssv) && request.send(part_dev) && request.send(part_req) &&
        request.send(part_img_head) && request.send(jpeg_buf, jpeg_len) && request.send(part_tail)) {
        res.http_code = request.response(doc);
    }
    if (res.http_code >= 400 && res.http_code < 500) {
        res.status = "http_error";
        res.message = res.http_code == 403 ? "Sai khóa đầu đọc" : "Lỗi HTTP " + String(res.http_code);
        return res;
    }
    if (res.http_code != 200 || !doc["success"].is<bool>() || !doc["status"].is<const char*>()) {
        res.status = "check_result";
        res.message = "Chưa rõ kết quả, kiểm tra dashboard";
        return res;
    }

    res.network_ok   = true;
    res.success      = doc["success"] | false;
    res.status       = doc["status"] | "error";
    res.mssv         = doc["mssv"] | mssv;
    res.student_name = doc["student_name"] | "";
    res.score        = doc["score"] | 0.0f;
    res.message      = doc["message"] | "";
    return res;
}
