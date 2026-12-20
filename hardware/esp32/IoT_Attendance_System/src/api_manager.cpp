#include "api_manager.h"
#include "config.h"
#include "reader_key.h"
#include "wifi_manager.h"
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

// Tách host & port từ SERVER_BASE_URL dạng "http://192.168.1.100:8000"
static bool parse_server_url(String& out_host, uint16_t& out_port) {
    String url = SERVER_BASE_URL;
    if (url.startsWith("http://")) {
        url = url.substring(7);
    } else if (url.startsWith("https://")) {
        url = url.substring(8);
    }
    int slash_idx = url.indexOf('/');
    if (slash_idx >= 0) {
        url = url.substring(0, slash_idx);
    }
    int colon_idx = url.indexOf(':');
    if (colon_idx > 0) {
        out_host = url.substring(0, colon_idx);
        out_port = (uint16_t)url.substring(colon_idx + 1).toInt();
    } else {
        out_host = url;
        out_port = 80;
    }
    return out_host.length() > 0 && out_port > 0;
}

static void identify_reader(HTTPClient& http) {
    http.addHeader("X-Reader-Code", DEVICE_CODE);
    http.addHeader("X-Reader-Key", CARD_READER_KEY);
}

ApiPingResult api_ping_server() {
    ApiPingResult res;
    res.ok = false;

    if (!wifi_is_connected()) {
        res.message = "Mất kết nối Wi-Fi";
        return res;
    }

    HTTPClient http;
    String full_url = String(SERVER_BASE_URL) + API_PING_PATH;
    http.setTimeout(HTTP_TIMEOUT_MS);
    http.begin(full_url);
    identify_reader(http);
    http.addHeader("X-Camera-Test", "1");

    int code = http.GET();
    if (code == 200) {
        String body = http.getString();
        JsonDocument doc;
        DeserializationError err = deserializeJson(doc, body);
        if (!err) {
            res.ok = doc["online"] | false;
            res.active_session_code = doc["active_session_code"] | "";
            res.class_code = doc["class_code"] | "";
            res.issue_id = doc["issue_id"] | "";
            res.issue_mssv = doc["issue_mssv"] | "";
            res.camera_test_id = doc["camera_test_id"] | "";
            res.active_count = doc["active_count"] | 0;
            res.subject_name = doc["subject_name"] | "";
            res.message = doc["message"] | "OK";
        } else {
            res.message = "Lỗi đọc JSON phản hồi ping";
        }
    } else {
        res.message = "Lỗi kết nối server (HTTP " + String(code) + ")";
    }
    http.end();
    return res;
}

int api_send_camera_test(const String& test_id, const String& uid, uint8_t* jpeg, size_t length) {
    HTTPClient http;
    http.setTimeout(HTTP_TIMEOUT_MS);
    http.begin(String(SERVER_BASE_URL) + "/api/v1/camera-tests/" + test_id + "/capture");
    identify_reader(http);
    http.addHeader("X-Card-UID", uid);
    http.addHeader("Content-Type", "image/jpeg");
    int code = http.POST(jpeg, length);
    http.end();
    return code;
}

static int post_issue(const String& issue, const char* action, JsonDocument& data, JsonDocument& response) {
    HTTPClient http;
    http.setTimeout(3500);
    http.setConnectTimeout(2500);
    http.begin(String(SERVER_BASE_URL) + "/api/v1/card-issues/" + issue + action);
    identify_reader(http);
    http.addHeader("Content-Type", "application/json");
    String body;
    serializeJson(data, body);
    int status = http.POST(body);
    if (status > 0) deserializeJson(response, http.getString());
    http.end();
    return status;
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

    if (!wifi_ensure_connected()) {
        res.status = "wifi_error";
        res.message = "Mất kết nối Wi-Fi";
        return res;
    }

    if (!jpeg_buf || jpeg_len == 0) {
        res.status = "camera_error";
        res.message = "Dữ liệu ảnh JPEG rỗng";
        return res;
    }

    String host;
    uint16_t port = 8000;
    if (!parse_server_url(host, port)) {
        res.status = "config_error";
        res.message = "URL server không hợp lệ";
        return res;
    }

    WiFiClient client;
    client.setTimeout(HTTP_TIMEOUT_MS / 1000);
    if (!client.connect(host.c_str(), port)) {
        res.status = "server_unreachable";
        res.message = "Không kết nối được tới " + host + ":" + String(port);
        return res;
    }

    String boundary = "----ESP32S3AttendanceBoundary";
    String req_id = "ESP32_" + String(millis());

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

    // Gửi HTTP Header
    client.printf("POST %s HTTP/1.1\r\n", API_VERIFY_PATH);
    client.printf("Host: %s:%u\r\n", host.c_str(), port);
    client.printf("Content-Type: multipart/form-data; boundary=%s\r\n", boundary.c_str());
    client.printf("Content-Length: %u\r\n", (unsigned int)content_length);
    client.print("Connection: close\r\n\r\n");

    // Gửi phần text form fields
    client.print(part_mssv);
    client.print(part_dev);
    client.print(part_req);
    client.print(part_img_head);

    // Stream ảnh JPEG theo từng chunk 2KB để không tốn thêm RAM
    size_t sent = 0;
    const size_t chunk_size = 2048;
    while (sent < jpeg_len) {
        size_t to_send = min(chunk_size, jpeg_len - sent);
        size_t written = client.write(jpeg_buf + sent, to_send);
        if (written == 0) break;
        sent += written;
    }
    client.print(part_tail);

    // Đọc phản hồi HTTP từ FastAPI
    unsigned long wait_start = millis();
    while (!client.available() && (millis() - wait_start) < HTTP_TIMEOUT_MS) {
        delay(10);
    }

    if (!client.available()) {
        client.stop();
        res.status = "timeout";
        res.message = "Hết thời gian chờ phản hồi từ server";
        return res;
    }

    String status_line = client.readStringUntil('\n');
    status_line.trim();
    int first_space = status_line.indexOf(' ');
    if (first_space > 0) {
        res.http_code = status_line.substring(first_space + 1).toInt();
    }

    // Bỏ qua HTTP headers
    while (client.connected()) {
        String line = client.readStringUntil('\n');
        if (line == "\r" || line.length() == 0) break;
    }

    String body = "";
    while (client.available()) {
        body += client.readString();
    }
    client.stop();

    // Xử lý trường hợp HTTP Chunked Encoding nếu có (tìm dấu '{' đầu tiên)
    int json_start = body.indexOf('{');
    int json_end = body.lastIndexOf('}');
    if (json_start >= 0 && json_end > json_start) {
        body = body.substring(json_start, json_end + 1);
    }

    Serial.printf("[API] HTTP %d | Body: %s\n", res.http_code, body.c_str());

    if (res.http_code != 200) {
        res.status = "http_error";
        res.message = "Server trả về mã lỗi HTTP " + String(res.http_code);
        return res;
    }

    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, body);
    if (err) {
        res.status = "json_error";
        res.message = "Lỗi phân tích JSON từ server";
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
