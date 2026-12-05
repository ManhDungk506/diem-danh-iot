# TÀI LIỆU KIẾN TRÚC HỆ THỐNG (SYSTEM ARCHITECTURE)

Hệ thống điểm danh và quản lý sinh viên bằng quét QR Code kết hợp AI xác minh khuôn mặt và thiết bị IoT được thiết kế theo mô hình kiến trúc phân lớp (Layered Clean Architecture), bảo đảm tính độc lập giữa nghiệp vụ, giao tiếp phần cứng và thuật toán AI.

---

## 1. Sơ đồ kiến trúc tổng thể

```mermaid
graph TD
    subgraph Frontend["Frontend Client (React + Vite)"]
        UI["Giao diện Quản trị & Điểm danh"]
        WebcamClient["Webcam Client (HTML5 Canvas + jsQR)"]
        LCDSim["Mô phỏng LCD 20x4 & LED/Buzzer (Web Audio)"]
    end

    subgraph Hardware["Phần cứng IoT (Giai đoạn 2)"]
        ESP32["Vi điều khiển ESP32"]
        PhysicalLCD["Màn hình LCD I2C 2004"]
        PhysicalLED["LED Xanh / Đỏ & Buzzer"]
        GM65["Đầu đọc mã vạch 2D QR"]
    end

    subgraph Backend["Backend Server (FastAPI Python 3.13)"]
        API["REST API Router (/api/v1)"]
        AuthModule["Xác thực & Phân quyền (JWT + Bcrypt)"]
        AttendanceService["Nghiệp vụ Điểm danh & Chống trùng"]
        DeviceAdapter["IoT Device Adapter"]
        
        subgraph AI_Engine["AI Vision Subsystem"]
            QualityCheck["Kiểm tra chất lượng ảnh (Laplacian & Brightness)"]
            YuNet["OpenCV YuNet (Face Detection & Landmarks)"]
            SFace["OpenCV SFace (128-dim Face Embedding)"]
            Matcher["Cosine Similarity Matcher"]
        end
    end

    subgraph Storage["Cơ sở dữ liệu"]
        MySQL["MySQL 8.0 / SQLite (InnoDB, Transactions)"]
        FaceStore["Lưu trữ ảnh tham chiếu an toàn (data/faces)"]
    end

    UI -->|HTTP REST / JSON| API
    WebcamClient -->|Frame Base64 / QR Text| API
    ESP32 -->|HTTP REST Client| API
    API --> AuthModule
    API --> AttendanceService
    AttendanceService --> AI_Engine
    AttendanceService --> Storage
    DeviceAdapter --> LCDSim
    DeviceAdapter --> PhysicalLCD
    DeviceAdapter --> PhysicalLED
```

---

## 2. Nguyên tắc phân chia trách nhiệm (Separation of Concerns)

1. **Frontend:**
   - Chỉ chịu trách nhiệm lấy luồng camera, giải mã QR sơ bộ và gửi ảnh lên server.
   - **Tuyệt đối không** cho phép client tự gửi cờ `is_match=true` để tự ý điểm danh thành công.
2. **Backend FastAPI:**
   - Là nguồn chân lý duy nhất (Single Source of Truth) quyết định kết quả điểm danh.
   - Kiểm tra điều kiện buổi học, kiểm tra lớp, điều phối kiểm tra AI và mở transaction lưu bản ghi.
3. **Module AI:**
   - Nạp sẵn vào RAM khi backend khởi động (`lifespan`), nạp 1 lần duy nhất để tối ưu thời gian phản hồi (chỉ 20–50ms).
   - Chỉ tính toán vector đặc trưng và điểm tương đồng Cosine, trả về các mã kết quả chuẩn (`MATCH`, `NO_MATCH`, `UNCERTAIN`, `NO_FACE`, `MULTIPLE_FACES`, `LOW_QUALITY`, `MODEL_ERROR`).
4. **Cơ sở dữ liệu (MySQL / SQLite):**
   - Đảm bảo tính toàn vẹn thông qua khóa ngoại và ràng buộc cứng `UNIQUE (session_id, student_id)`.
   - Chặn đứng 100% việc ghi đè hoặc điểm danh 2 lần cho 1 sinh viên trong cùng 1 buổi học.
