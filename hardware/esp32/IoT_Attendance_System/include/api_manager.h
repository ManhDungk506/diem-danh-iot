#pragma once
#include <Arduino.h>

struct ApiPingResult {
    bool ok;
    String active_session_code;
    String subject_name;
    String class_code;
    int active_count = 0;
    String message;
};

struct ApiVerifyResult {
    bool network_ok;
    bool success;
    String status;        // success, already_attended, face_mismatch, invalid_student, ...
    String mssv;
    String student_name;
    float score;
    String message;
    int http_code;
};

ApiPingResult api_ping_server();
ApiVerifyResult api_verify_attendance(const String& mssv, const String& uid, const uint8_t* jpeg_buf, size_t jpeg_len);
