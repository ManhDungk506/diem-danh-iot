# TÍCH HỢP PHẦN CỨNG IOT (HARDWARE INTEGRATION)

Thư mục này chứa toàn bộ tài liệu thiết kế, sơ đồ kết nối chân (pinout wiring) và mã nguồn firmware phục vụ giai đoạn mở rộng sang thiết bị vật lý thật (Giai đoạn 2).

---

## 1. Cấu trúc thư mục phần cứng
```text
hardware/
├── README.md              # Giới thiệu tổng quan và lộ trình phần cứng
├── wiring.md              # Sơ đồ kết nối chân chi tiết (BOM & Pinout)
└── esp32/
    ├── README.md          # Hướng dẫn nạp code ESP32 qua Arduino IDE
    └── firmware/
        └── main.ino       # Mã nguồn C++ hoàn chỉnh cho vi điều khiển ESP32
```

---

## 2. Nguyên tắc kiến trúc phần cứng - phần mềm
- **Tách biệt nghiệp vụ (Separation of Concerns):** ESP32 đóng vai trò là thiết bị đầu cuối thu thập (edge device), hiển thị trạng thái màn hình LCD, phát tín hiệu đèn LED và còi Buzzer.
- **AI chạy tại Máy chủ / Laptop:** Mô hình AI (YuNet và SFace) chạy hoàn toàn trên laptop hoặc máy chủ FastAPI, **không** ép buộc vi điều khiển ESP32 phải chạy mạng nơ-ron nặng nề.
- **Giao thức chuẩn HTTP JSON:** ESP32 và Web Frontend dùng chung 100% chuẩn API của Backend (`/api/v1/attendance/...`). Do đó khi chuyển từ mô phỏng sang phần cứng thật, backend không cần phải viết lại.
