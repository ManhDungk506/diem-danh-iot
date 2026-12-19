#pragma once
#include <Arduino.h>

struct PendingIssuanceInfo {
    bool has_job;
    String job_code;
    String action_type;
    String mssv;
    String student_name;
    int expires_in_seconds;
};

struct ApiPingResult {
    bool ok;
    int http_code;
    String active_session_code;
    String subject_name;
    String class_name;
    String message;
    PendingIssuanceInfo pending_job;
};

struct ApiPrecheckResult {
    long session_id = 0;
    bool network_ok;
    bool valid;
    int http_code;
    String result_code;
    String status;
    String mssv;
    String student_name;
    String class_name;
    String subject_name;
    String session_code;
    String message;
    int remaining_attempts;
};

struct ApiVerifyResult {
    bool network_ok;
    bool timed_out;
    bool success;
    bool replayed;
    String status;            // success, late, already_attended, face_mismatch, card_locked, ...
    String result_code;       // MATCH, NO_MATCH, ...
    String attendance_status; // present, late
    String mssv;
    String student_name;
    String class_name;
    String subject_name;
    String session_code;
    float score;
    String message;
    int remaining_attempts;
    int http_code;
    bool retryable;
    String quality_issue;
    float blur_score;
    float brightness;
    int num_faces;
};

struct ApiCheckCardResult {
    bool network_ok;
    bool allowed;
    String error_code;
    String message;
    int http_code;
};

struct ApiJobReportResult {
    bool network_ok;
    bool success;
    String status;
    String message;
    int http_code;
};

ApiPingResult api_ping_server();
bool api_send_heartbeat(const String& current_mode, bool rfid_ok, bool camera_ok);
void api_report_device_event(const String& event_type, const String& severity, const String& message);

ApiPrecheckResult api_precheck_card(const String& mssv, const String& card_uid);
ApiVerifyResult api_get_verify_result(const String& request_id);
ApiVerifyResult api_verify_attendance(
    const String& mssv,
    const String& card_uid,
    const String& request_id,
    const uint8_t* jpeg_buf,
    size_t jpeg_len,
    const String& transaction_id = "",
    uint8_t attempt = 1,
    long session_id = 0
);

bool api_claim_issuance_job(const String& job_code, String& out_error);
ApiCheckCardResult api_check_card_before_write(const String& job_code, const String& card_uid, const String& block_mssv);
ApiJobReportResult api_report_issuance_job(
    const String& job_code,
    const String& request_id,
    bool success,
    const String& card_uid,
    const String& mssv_written,
    const String& failure_code,
    const String& failure_reason
);
