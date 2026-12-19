#include "api_manager.h"
#include "config.h"
#include "wifi_manager.h"
#include <WiFi.h>
#include <HTTPClient.h>
#include <ArduinoJson.h>

static void attach_device_headers(HTTPClient& http) {
    if (strlen(DEVICE_API_KEY) > 0) {
        http.addHeader("X-Device-Key", DEVICE_API_KEY);
    }
}

static String extract_error_message(const String& body, int http_code) {
    JsonDocument doc;
    if (!deserializeJson(doc, body)) {
        if (doc["detail"].is<JsonObject>()) {
            const char* msg = doc["detail"]["message"];
            if (msg && strlen(msg) > 0) return String(msg);
        } else if (doc["detail"].is<const char*>()) {
            return doc["detail"].as<String>();
        } else if (doc["message"].is<const char*>()) {
            return doc["message"].as<String>();
        }
    }
    if (http_code == 401 || http_code == 403) return "Thiet bi chua duoc cap quyen truy cap may chu.";
    if (http_code == 404) return "Khong tim thay du lieu yeu cau tren may chu.";
    if (http_code == 409) return "Yeu cau bi xung dot hoac da duoc xu ly truoc do.";
    if (http_code == 422 || http_code == 400) return "Du lieu gui len may chu khong hop le.";
    if (http_code >= 500) return "May chu dang ban hoac gap su co tam thoi.";
    return "Khong nhan duoc phan hoi hop le tu may chu.";
}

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

ApiPingResult api_ping_server() {
    ApiPingResult res;
    res.ok = false;
    res.http_code = 0;
    res.pending_job.has_job = false;
    res.pending_job.expires_in_seconds = 0;

    if (!wifi_is_connected()) {
        res.message = "Mat ket noi Wi-Fi";
        return res;
    }

    HTTPClient http;
    String full_url = String(SERVER_BASE_URL) + API_PING_PATH + "?device_code=" + String(DEVICE_CODE);
    http.setTimeout(HTTP_TIMEOUT_MS);
    http.begin(full_url);
    attach_device_headers(http);

    int code = http.GET();
    res.http_code = code;
    if (code == 200) {
        String body = http.getString();
        JsonDocument doc;
        DeserializationError err = deserializeJson(doc, body);
        if (!err) {
            res.ok = doc["online"] | false;
            res.active_session_code = doc["active_session_code"] | "";
            res.subject_name = doc["subject_name"] | "";
            res.class_name = doc["class_name"] | "";
            res.message = doc["message"] | "OK";

            if (doc["pending_issuance_job"].is<JsonObject>()) {
                JsonObject pj = doc["pending_issuance_job"].as<JsonObject>();
                res.pending_job.has_job = pj["has_job"] | false;
                res.pending_job.job_code = pj["job_code"] | "";
                res.pending_job.action_type = pj["action_type"] | "";
                res.pending_job.mssv = pj["mssv"] | "";
                res.pending_job.student_name = pj["student_name"] | "";
                res.pending_job.expires_in_seconds = pj["expires_in_seconds"] | 0;
            }
        } else {
            res.message = "Loi doc JSON phan hoi ping";
        }
    } else if (code > 0) {
        res.message = extract_error_message(http.getString(), code);
    } else {
        res.message = "Khong ket noi duoc may chu FastAPI";
    }
    http.end();
    return res;
}

bool api_send_heartbeat(const String& current_mode, bool rfid_ok, bool camera_ok) {
    if (!wifi_is_connected()) return false;
    HTTPClient http;
    http.setTimeout(2500);
    http.begin(String(SERVER_BASE_URL) + API_HEARTBEAT_PATH);
    http.addHeader("Content-Type", "application/json");
    attach_device_headers(http);

    JsonDocument body_doc;
    body_doc["device_code"] = DEVICE_CODE;
    body_doc["ip_address"] = wifi_get_ip();
    body_doc["firmware_version"] = FIRMWARE_VERSION;
    body_doc["status"] = "online";
    body_doc["current_mode"] = current_mode;
    body_doc["wifi_rssi"] = WiFi.RSSI();
    body_doc["rfid_ok"] = rfid_ok;
    body_doc["camera_ok"] = camera_ok;

    String payload;
    serializeJson(body_doc, payload);
    int code = http.POST(payload);
    http.end();
    return code == 200;
}

void api_report_device_event(const String& event_type, const String& severity, const String& message) {
    if (!wifi_is_connected()) return;
    HTTPClient http;
    http.setTimeout(3500);
    http.begin(String(SERVER_BASE_URL) + API_DEVICE_EVENT_PATH);
    http.addHeader("Content-Type", "application/json");
    attach_device_headers(http);

    JsonDocument doc;
    doc["device_code"] = DEVICE_CODE;
    doc["event_type"] = event_type;
    doc["severity"] = severity;
    doc["message"] = message;
    String payload;
    serializeJson(doc, payload);
    http.POST(payload);
    http.end();
}

ApiPrecheckResult api_precheck_card(const String& mssv, const String& card_uid) {
    ApiPrecheckResult res;
    res.network_ok = false;
    res.valid = false;
    res.http_code = 0;
    res.mssv = mssv;
    res.remaining_attempts = 3;

    if (!wifi_is_connected()) {
        res.status = "wifi_error";
        res.result_code = "WIFI_DISCONNECTED";
        res.message = "Mat ket noi Wi-Fi";
        return res;
    }

    HTTPClient http;
    http.setTimeout(HTTP_TIMEOUT_MS);
    http.begin(String(SERVER_BASE_URL) + API_PRECHECK_PATH);
    http.addHeader("Content-Type", "application/json");
    attach_device_headers(http);

    JsonDocument req_doc;
    req_doc["device_code"] = DEVICE_CODE;
    req_doc["mssv"] = mssv;
    if (card_uid.length() > 0) {
        req_doc["card_uid"] = card_uid;
    }
    String req_body;
    serializeJson(req_doc, req_body);

    int code = http.POST(req_body);
    res.http_code = code;
    if (code <= 0) {
        res.status = "server_unreachable";
        res.result_code = "SERVER_UNREACHABLE";
        res.message = "Khong ket noi duoc toi FastAPI";
        http.end();
        return res;
    }

    String resp_body = http.getString();
    http.end();

    if (code != 200) {
        res.network_ok = (code < 500);
        res.status = "http_error";
        res.result_code = "HTTP_" + String(code);
        res.message = extract_error_message(resp_body, code);
        return res;
    }

    JsonDocument doc;
    if (deserializeJson(doc, resp_body)) {
        res.status = "json_error";
        res.result_code = "JSON_ERROR";
        res.message = "Loi doc JSON precheck";
        return res;
    }

    res.network_ok = true;
    res.valid = doc["valid"] | false;
    res.result_code = doc["result_code"] | "ERROR";
    res.status = doc["status"] | "error";
    res.mssv = doc["mssv"] | mssv;
    res.student_name = doc["student_name"] | "";
    res.class_name = doc["class_name"] | "";
    res.subject_name = doc["subject_name"] | "";
    res.session_code = doc["session_code"] | "";
    res.session_id = doc["session_id"] | 0L;
    res.remaining_attempts = doc["remaining_attempts"] | 3;
    res.message = doc["message"] | "";
    return res;
}

ApiVerifyResult api_get_verify_result(const String& request_id) {
    ApiVerifyResult res{};
    if (!wifi_is_connected()) return res;
    HTTPClient http;
    http.setTimeout(2500);
    String url = String(SERVER_BASE_URL) + API_VERIFY_PATH;
    url = url.substring(0, url.lastIndexOf('/')) + "/verify-result/" + request_id +
          "?device_code=" + DEVICE_CODE;
    if (!http.begin(url)) return res;
    attach_device_headers(http);
    res.http_code = http.GET();
    if (res.http_code == 200) {
        JsonDocument data;
        if (!deserializeJson(data, http.getString())) {
            res.network_ok = true;
            res.success = data["success"] | false;
            res.mssv = data["mssv"] | "";
            res.message = data["message"] | "";
            res.student_name = data["student_name"] | "";
            res.subject_name = data["subject_name"] | "";
            res.class_name = data["class_name"] | "";
            res.attendance_status = data["attendance_status"] | "";
            res.score = data["score"] | 0.0f;
        }
    }
    http.end();
    return res;
}

ApiVerifyResult api_verify_attendance(
    const String& mssv,
    const String& card_uid,
    const String& request_id,
    const uint8_t* jpeg_buf,
    size_t jpeg_len,
    const String& transaction_id,
    uint8_t attempt,
    long session_id
) {
    ApiVerifyResult res;
    res.network_ok = false;
    res.timed_out = false;
    res.success = false;
    res.replayed = false;
    res.mssv = mssv;
    res.score = 0.0f;
    res.remaining_attempts = 3;
    res.http_code = 0;
    res.retryable = false;
    res.blur_score = 0.0f;
    res.brightness = 0.0f;
    res.num_faces = 0;

    if (!wifi_is_connected()) {
        res.status = "wifi_error";
        res.result_code = "WIFI_DISCONNECTED";
        res.message = "Mat ket noi Wi-Fi";
        return res;
    }

    if (!jpeg_buf || jpeg_len == 0) {
        res.status = "camera_error";
        res.result_code = "CAMERA_ERROR";
        res.message = "Du lieu anh JPEG rong";
        return res;
    }

    String host;
    uint16_t port = 8000;
    if (!parse_server_url(host, port)) {
        res.status = "config_error";
        res.result_code = "CONFIG_ERROR";
        res.message = "URL server khong hop le";
        return res;
    }

    WiFiClient client;
    client.setTimeout(HTTP_TIMEOUT_MS / 1000);
    if (!client.connect(host.c_str(), port)) {
        res.status = "server_unreachable";
        res.result_code = "SERVER_UNREACHABLE";
        res.message = "Khong ket noi duoc toi " + host + ":" + String(port);
        return res;
    }

    String boundary = "----ESP32S3AttendanceBoundary";
    String req_id = request_id.length() > 0 ? request_id : ("ESP32_" + String(millis()));

    String part_mssv = "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"mssv\"\r\n\r\n" +
        mssv + "\r\n";

    String part_dev = "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"device_code\"\r\n\r\n" +
        String(DEVICE_CODE) + "\r\n";

    String part_req = "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"request_id\"\r\n\r\n" +
        req_id + "\r\n";

    String part_uid = "";
    if (card_uid.length() > 0) {
        part_uid = "--" + boundary + "\r\n"
            "Content-Disposition: form-data; name=\"card_uid\"\r\n\r\n" +
            card_uid + "\r\n";
    }

    String part_tx = "";
    if (transaction_id.length() > 0) {
        part_tx = "--" + boundary + "\r\n"
            "Content-Disposition: form-data; name=\"transaction_id\"\r\n\r\n" +
            transaction_id + "\r\n";
    }

    String part_session;
    if (session_id > 0) {
        part_session = "--" + boundary + "\r\n"
            "Content-Disposition: form-data; name=\"session_id\"\r\n\r\n" +
            String(session_id) + "\r\n";
    }

    String part_att = "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"attempt\"\r\n\r\n" +
        String(attempt) + "\r\n";

    String part_img_head = "--" + boundary + "\r\n"
        "Content-Disposition: form-data; name=\"image\"; filename=\"face.jpg\"\r\n"
        "Content-Type: image/jpeg\r\n\r\n";

    String part_tail = "\r\n--" + boundary + "--\r\n";

    size_t content_length = part_mssv.length() + part_dev.length() + part_req.length() +
                            part_uid.length() + part_tx.length() + part_att.length() + part_session.length() +
                            part_img_head.length() + jpeg_len + part_tail.length();

    client.printf("POST %s HTTP/1.1\r\n", API_VERIFY_PATH);
    client.printf("Host: %s:%u\r\n", host.c_str(), port);
    if (strlen(DEVICE_API_KEY) > 0) {
        client.printf("X-Device-Key: %s\r\n", DEVICE_API_KEY);
    }
    client.printf("Content-Type: multipart/form-data; boundary=%s\r\n", boundary.c_str());
    client.printf("Content-Length: %u\r\n", (unsigned int)content_length);
    client.print("Connection: close\r\n\r\n");

    client.print(part_mssv);
    client.print(part_dev);
    client.print(part_req);
    if (part_uid.length() > 0) client.print(part_uid);
    if (part_tx.length() > 0) client.print(part_tx);
    client.print(part_att);
    client.print(part_session);
    client.print(part_img_head);

    size_t sent = 0;
    const size_t chunk_size = 2048;
    int zero_retries = 0;
    while (sent < jpeg_len) {
        size_t to_send = min(chunk_size, jpeg_len - sent);
        size_t written = client.write(jpeg_buf + sent, to_send);
        if (written == 0) {
            zero_retries++;
            if (zero_retries > 20 || !client.connected()) break;
            delay(10);
            continue;
        }
        zero_retries = 0;
        sent += written;
    }
    client.print(part_tail);

    unsigned long wait_start = millis();
    while (!client.available() && (millis() - wait_start) < HTTP_TIMEOUT_MS) {
        delay(10);
    }

    if (!client.available()) {
        client.stop();
        res.timed_out = true;
        res.status = "timeout";
        res.result_code = "HTTP_TIMEOUT";
        res.message = "Het thoi gian cho phan hoi tu server";
        return res;
    }

    String status_line = client.readStringUntil('\n');
    status_line.trim();
    int first_space = status_line.indexOf(' ');
    if (first_space > 0) {
        res.http_code = status_line.substring(first_space + 1).toInt();
    }

    while (client.connected()) {
        String line = client.readStringUntil('\n');
        if (line == "\r" || line.length() == 0) break;
    }

    String body = "";
    unsigned long body_start = millis();
    while ((client.connected() || client.available()) && (millis() - body_start) < HTTP_TIMEOUT_MS) {
        if (client.available()) {
            while (client.available()) {
                body += (char)client.read();
            }
        } else {
            delay(5);
        }
    }
    client.stop();

    int json_start = body.indexOf('{');
    int json_end = body.lastIndexOf('}');
    if (json_start >= 0 && json_end > json_start) {
        body = body.substring(json_start, json_end + 1);
    }

    Serial.printf("[API] HTTP %d\n", res.http_code);

    if (res.http_code != 200) {
        res.network_ok = (res.http_code > 0 && res.http_code < 500);
        JsonDocument error;
        deserializeJson(error, body);
        res.result_code = error["detail"]["error_code"] | "";
        if (res.result_code == "SESSION_CLOSED") res.status = "session_closed";
        else if (res.result_code == "CARD_REVOKED") res.status = "card_revoked";
        else res.status = "http_error";
        if (!res.result_code.length()) res.result_code = "HTTP_" + String(res.http_code);
        res.message = extract_error_message(body, res.http_code);
        return res;
    }

    JsonDocument doc;
    DeserializationError err = deserializeJson(doc, body);
    if (err) {
        res.status = "json_error";
        res.result_code = "JSON_ERROR";
        res.message = "Loi phan tich JSON tu server";
        return res;
    }

    res.network_ok        = true;
    res.success           = doc["success"] | false;
    res.replayed          = doc["replayed"] | false;
    res.status            = doc["status"] | "error";
    res.result_code       = doc["result_code"] | "ERROR";
    res.attendance_status = doc["attendance_status"] | "";
    res.mssv              = doc["mssv"] | mssv;
    res.student_name      = doc["student_name"] | "";
    res.class_name        = doc["class_name"] | "";
    res.subject_name      = doc["subject_name"] | "";
    res.session_code      = doc["session_code"] | "";
    res.score             = doc["score"] | 0.0f;
    res.remaining_attempts = doc["remaining_attempts"] | 3;
    res.message           = doc["message"] | "";
    res.retryable         = doc["retryable"] | false;
    res.quality_issue     = doc["quality_issue"] | "";
    res.blur_score        = doc["blur_score"] | 0.0f;
    res.brightness        = doc["brightness"] | 0.0f;
    res.num_faces         = doc["num_faces"] | 0;
    Serial.printf("[API][AI] result=%s | retryable=%d | issue=%s | blur=%.2f | bright=%.1f | faces=%d | score=%.4f\n",
                  res.result_code.c_str(), res.retryable, res.quality_issue.c_str(),
                  res.blur_score, res.brightness, res.num_faces, res.score);
    return res;
}

bool api_claim_issuance_job(const String& job_code, String& out_error) {
    if (!wifi_is_connected()) {
        out_error = "Mat ket noi Wi-Fi";
        return false;
    }
    HTTPClient http;
    String url = String(SERVER_BASE_URL) + API_RFID_JOB_BASE + "/" + job_code + "/claim?device_code=" + String(DEVICE_CODE);
    http.setTimeout(HTTP_TIMEOUT_MS);
    http.begin(url);
    attach_device_headers(http);
    int code = http.POST("");
    if (code == 200) {
        http.end();
        return true;
    }
    out_error = extract_error_message(http.getString(), code);
    http.end();
    return false;
}

ApiCheckCardResult api_check_card_before_write(const String& job_code, const String& card_uid, const String& block_mssv) {
    ApiCheckCardResult res;
    res.network_ok = false;
    res.allowed = false;
    res.http_code = 0;

    if (!wifi_is_connected()) {
        res.error_code = "WIFI_DISCONNECTED";
        res.message = "Mat ket noi Wi-Fi";
        return res;
    }

    HTTPClient http;
    String url = String(SERVER_BASE_URL) + API_RFID_JOB_BASE + "/" + job_code + "/check-card";
    http.setTimeout(HTTP_TIMEOUT_MS);
    http.begin(url);
    http.addHeader("Content-Type", "application/json");
    attach_device_headers(http);

    JsonDocument req_doc;
    req_doc["device_code"] = DEVICE_CODE;
    req_doc["card_uid"] = card_uid;
    if (block_mssv.length() > 0) {
        req_doc["current_block_mssv"] = block_mssv;
    }
    String req_body;
    serializeJson(req_doc, req_body);

    int code = http.POST(req_body);
    res.http_code = code;
    if (code <= 0) {
        res.error_code = "SERVER_UNREACHABLE";
        res.message = "Khong ket noi duoc may chu";
        http.end();
        return res;
    }
    String body = http.getString();
    http.end();

    if (code != 200) {
        res.error_code = "HTTP_" + String(code);
        res.message = extract_error_message(body, code);
        return res;
    }

    JsonDocument doc;
    if (deserializeJson(doc, body)) {
        res.error_code = "JSON_ERROR";
        res.message = "Loi JSON check-card";
        return res;
    }

    res.network_ok = true;
    res.allowed = doc["allowed"] | false;
    res.error_code = doc["error_code"] | "";
    res.message = doc["message"] | "";
    return res;
}

ApiJobReportResult api_report_issuance_job(
    const String& job_code,
    const String& request_id,
    bool success,
    const String& card_uid,
    const String& mssv_written,
    const String& failure_code,
    const String& failure_reason
) {
    ApiJobReportResult res;
    res.network_ok = false;
    res.success = false;
    res.http_code = 0;

    if (!wifi_is_connected()) {
        res.message = "Mat ket noi Wi-Fi";
        return res;
    }

    HTTPClient http;
    String url = String(SERVER_BASE_URL) + API_RFID_JOB_BASE + "/" + job_code + "/report";
    http.setTimeout(HTTP_TIMEOUT_MS);
    http.begin(url);
    http.addHeader("Content-Type", "application/json");
    attach_device_headers(http);

    JsonDocument req_doc;
    req_doc["device_code"] = DEVICE_CODE;
    req_doc["request_id"] = request_id;
    req_doc["success"] = success;
    if (card_uid.length() > 0) req_doc["card_uid"] = card_uid;
    if (mssv_written.length() > 0) req_doc["mssv_written"] = mssv_written;
    if (failure_code.length() > 0) req_doc["failure_code"] = failure_code;
    if (failure_reason.length() > 0) req_doc["failure_reason"] = failure_reason;

    String req_body;
    serializeJson(req_doc, req_body);

    int code = http.POST(req_body);
    res.http_code = code;
    if (code <= 0) {
        res.message = "Khong gui duoc bao cao cap the len server";
        http.end();
        return res;
    }
    String body = http.getString();
    http.end();

    if (code != 200) {
        res.network_ok = (code < 500);
        res.message = extract_error_message(body, code);
        return res;
    }

    JsonDocument doc;
    if (!deserializeJson(doc, body)) {
        res.network_ok = true;
        res.status = doc["status"] | "";
        res.success = (res.status == "completed" || !success);
        res.message = doc["failure_reason"] | "Da cap nhat trang thai cap the";
    } else {
        res.message = "Loi JSON phan hoi";
    }
    return res;
}
