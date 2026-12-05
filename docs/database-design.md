# THIẾT KẾ CƠ SỞ DỮ LIỆU (DATABASE DESIGN)

## 1. Sơ đồ thực thể liên kết (Entity-Relationship Diagram)

```mermaid
erDiagram
    USERS ||--o{ ATTENDANCE_SESSIONS : "phụ trách"
    CLASSES ||--o{ STUDENTS : "chứa"
    CLASSES ||--o{ ATTENDANCE_SESSIONS : "áp dụng"
    SUBJECTS ||--o{ ATTENDANCE_SESSIONS : "thuộc môn"
    STUDENTS ||--o| FACE_PROFILES : "sở hữu"
    STUDENTS ||--o{ ENROLLMENTS : "đăng ký"
    STUDENTS ||--o{ ATTENDANCE_RECORDS : "có mặt"
    ATTENDANCE_SESSIONS ||--o{ ATTENDANCE_RECORDS : "ghi nhận"
    ATTENDANCE_SESSIONS ||--o{ VERIFICATION_LOGS : "nhật ký"
    DEVICES ||--o{ ATTENDANCE_RECORDS : "thực hiện tại"

    USERS {
        int id PK
        string username UK
        string password_hash
        string full_name
        string email UK
        string role
        boolean is_active
    }

    STUDENTS {
        int id PK
        string mssv UK
        string full_name
        string email UK
        int class_id FK
        string status
    }

    FACE_PROFILES {
        int id PK
        int student_id FK,UK
        string image_reference
        text embedding
        string model_name
        string model_version
        string registration_status
    }

    ATTENDANCE_RECORDS {
        int id PK
        int session_id FK
        int student_id FK
        datetime attendance_time
        string status
        float verification_score
        int device_id FK
    }

    VERIFICATION_LOGS {
        int id PK
        int session_id FK
        int student_id FK
        string request_id
        string result_code
        float verification_score
        float processing_time_ms
        string failure_reason
    }
```

---

## 2. Chi tiết các bảng và ràng buộc toàn vẹn

1. **`users`:** Lưu thông tin tài khoản Admin và Giảng viên (mật khẩu băm bằng Bcrypt).
2. **`students`:** Lưu mã sinh viên (MSSV lưu dưới dạng `VARCHAR(30)` để bảo toàn số 0 ở đầu).
3. **`face_profiles`:** Lưu vector đặc trưng 128 chiều (`JSON string` của mảng float) và đường dẫn file ảnh tham chiếu.
4. **`attendance_records`:** Bảng bản ghi điểm danh.
   - **RÀNG BUỘC CỐT LÕI:** `UNIQUE KEY (session_id, student_id)` – đảm bảo 1 sinh viên chỉ có đúng 1 bản ghi duy nhất trong 1 buổi học.
5. **`verification_logs`:** Bảng kiểm toán và đo lường hiệu năng. Lưu lại độ trễ xử lý (ms), điểm tin cậy AI và nguyên nhân chi tiết của mọi lượt thử.
