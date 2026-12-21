# Kế hoạch chạy máy điểm danh ESP32-S3 bằng pin dự phòng

**Mục tiêu nghiệm thu** — Tắt laptop, cắm pin dự phòng vào cổng USB của bo, mở buổi học trên điện thoại, quét thẻ và nhận kết quả trên TFT. Điện thoại thấy đúng một bản ghi cho mỗi sinh viên điểm danh thành công trong buổi đó.

## Kiến trúc đề xuất cho một máy điểm danh

```text
Pin dự phòng → USB → ESP32-S3 + RC522 + OV3660 + TFT
                         │ Wi-Fi 2,4 GHz có Internet
                         ▼
Điện thoại ── HTTPS ──► Caddy trên VPS
                         ├── /          → Dashboard React
                         └── /api/v1/*  → FastAPI + YuNet + SFace
                                             └── SQLite + thư mục ảnh trên ổ đĩa bền vững
```

Firmware vẫn chạy trên ESP32-S3. Mạch chủ động gọi máy chủ nên không cần mở cổng trên router lớp học. Có thể dùng Wi-Fi lớp hoặc điểm phát sóng điện thoại. Tránh mạng bắt đăng nhập bằng trình duyệt. Khi mất Internet, bản đầu chỉ báo lỗi và tự kết nối lại. Người dùng cần quét lại nếu chưa có bản ghi.

Đề xuất thử [AWS Lightsail ở Singapore](https://docs.aws.amazon.com/lightsail/latest/userguide/understanding-regions-and-availability-zones-in-amazon-lightsail.html) với Linux, IPv4 công cộng, 2 vCPU, RAM 2 GB, SSD 60 GB. [Giá niêm yết](https://aws.amazon.com/lightsail/pricing/) là **12 USD/tháng** cho máy chủ, chưa tính tên miền, sao lưu, thuế và phí vượt hạn mức nếu có. Đây là cấu hình thử, cần đo với ảnh từ camera thật. Chỉ chuyển lên 4 GB nếu đo được thiếu RAM. Nếu xử lý chậm, đo riêng thời gian tải ảnh và chạy AI trước khi nâng gói.

## Thứ tự thực hiện

### 1. Tách bài thử nguồn khỏi bài thử cloud

- [ ] Giữ backend trên laptop đang bật và cùng mạng như hiện tại. Rút cáp USB khỏi laptop, cấp nguồn bằng pin qua đúng cổng USB trên bo. Đối chiếu [hướng dẫn cấp nguồn DevKitC-1](https://docs.espressif.com/projects/esp-dev-kits/en/latest/esp32s3/esp-dev-kits-en-master-esp32s3.pdf#page=14) với bo thực tế. Giữ nguyên dây ngoại vi theo [sơ đồ mạch](../hardware/wiring.md).
- [ ] Kiểm tra TFT hiện trạng thái, đọc thẻ và chụp liên tục. Để yên 30 phút rồi quét lại để phát hiện pin tự ngắt. Nếu bo khởi động lại lúc chụp hoặc phát Wi-Fi, thử cáp khác và nguồn USB ổn định để khoanh vùng.
- [ ] Đo thời gian từ lúc chạm thẻ đến lúc có kết quả làm mốc so sánh. Chỉ qua bước tiếp khi mạch hoạt động mà không cần Serial Monitor.

### 2. Chuẩn bị bản chạy trên máy chủ

- [ ] Tạo Dockerfile cho backend và cấu hình Compose riêng cho production. [Compose hiện tại](../docker-compose.yml) chỉ chạy MySQL. Chạy Uvicorn một worker, không dùng `--reload`. Đóng gói cả hai model ONNX và thử xử lý ảnh mẫu trên Linux.
- [ ] Build React bằng `npm ci` và `npm run build`. Cho [Caddy](https://caddyserver.com/docs/automatic-https) phục vụ `dist`, chuyển nguyên đường dẫn `/api/v1/*` đến FastAPI và trả `index.html` cho các tuyến giao diện. Giữ [baseURL hiện tại](../frontend/src/services/api.js).
- [ ] Dùng SQLite cho một bo như [cấu hình mặc định](../backend/app/core/config.py). Gắn ổ lưu trữ vào `/data`, đặt `DATABASE_URL=sqlite:////data/attendance.db` và `UPLOAD_DIR=/data/faces`. Nếu không mở được dữ liệu, dừng dịch vụ để tránh [tự chuyển sang DB khác](../backend/app/db/database.py).
- [ ] Bật tự khởi động lại. Thêm kiểm tra sẵn sàng cho DB, thư mục ảnh và hai model. Hiện [FastAPI](../backend/app/main.py) vẫn báo online khi nạp AI thất bại.

### 3. Khóa quyền truy cập trước khi công khai

- [ ] Tắt tạo dữ liệu demo trong [init_db.py](../backend/app/db/init_db.py), bỏ điền sẵn mật khẩu ở [trang đăng nhập](../frontend/src/pages/LoginPage.jsx), đổi hoặc khóa tài khoản mẫu đã có. Đặt `SECRET_KEY` riêng và giới hạn CORS cho tên miền thật.
- [ ] Áp dụng [require_reader](../backend/app/api/v1/card_issues.py) cho cả [status và verify](../backend/app/api/v1/attendance.py). Đối chiếu mã thiết bị trong form với mã đã xác thực. Rà quyền đọc log, ảnh và các API quản trị. Giới hạn kích thước ảnh và tần suất gọi, có tính đến chu kỳ hỏi trạng thái 5 giây và 1,5 giây lúc cấp thẻ hoặc thử camera. Tham khảo [OWASP REST Security](https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html).
- [ ] Đặt `CARD_READER_CODE` trên server trùng với `DEVICE_CODE` trên bo. Dùng cùng một `CARD_READER_KEY` gồm 64 ký tự hex trên server và khi biên dịch firmware theo [reader_key.py](../hardware/esp32/IoT_Attendance_System/reader_key.py). Đưa thông tin Wi-Fi ra khỏi file được Git theo dõi. Đổi các bí mật từng chia sẻ. Loại trừ khóa, DB, ảnh và file môi trường khỏi Git và Docker build context.

### 4. Dựng môi trường thử và cập nhật firmware

- [ ] Tạo VPS sau khi chốt ngân sách. Gắn IP tĩnh, trỏ tên miền, cấu hình HTTPS. Chỉ mở web trên 80/443, giới hạn SSH cho quản trị viên, giữ cổng 8000 và DB nội bộ. Thử bằng dữ liệu giả trước.
- [ ] Sửa [config.h](../hardware/esp32/IoT_Attendance_System/include/config.h) để dùng `https://<tên-miền>` và giữ `SYSTEM_RUN_MODE=0`. Mạng cần hỗ trợ [Wi-Fi 2,4 GHz của ESP32-S3](https://documentation.espressif.com/esp32-s3_datasheet_en.pdf).
- [ ] Sửa [api_manager.cpp](../hardware/esp32/IoT_Attendance_System/src/api_manager.cpp). Hiện hàm gửi ảnh dùng `WiFiClient` và mặc định cổng 80. Dùng `WiFiClientSecure` trên 443, đồng bộ giờ trước khi kết nối và [xác minh chứng chỉ máy chủ](https://docs.espressif.com/projects/esp-idf/en/stable/esp32s3/api-reference/protocols/esp_tls.html) cho mọi luồng. Thêm `X-Reader-Code` và `X-Reader-Key` vào yêu cầu gửi ảnh điểm danh. Kiểm tra đọc đủ phản hồi khi mạng chậm.
- [ ] Nạp qua [upload-firmware.bat](../scripts/upload-firmware.bat). Nếu thường đổi địa điểm, ưu tiên dùng một hotspot cố định. Có thể bổ sung trang cấu hình Wi-Fi lưu trong NVS ở bản sau.

### 5. Chuyển dữ liệu và nghiệm thu

- [ ] Xác nhận DB đang sử dụng. Nếu cần giữ dữ liệu và được phép lưu ở vùng đã chọn, dừng ghi, sao lưu DB và thư mục ảnh cùng thời điểm, chuyển qua kênh mã hóa. Chuẩn hóa `FaceProfile.image_reference` từ đường dẫn Windows sang Linux trên bản sao. Kiểm tra số lượng hồ sơ, ảnh và lịch học theo giờ Việt Nam. Giữ ảnh ngoài thư mục web công khai.
- [ ] Tắt laptop hoàn toàn. Bật bo bằng pin, mở dashboard bằng điện thoại qua mạng di động. Thử mở buổi, cấp thẻ, thử camera, quét hợp lệ, quét trùng, sai mặt và quét khi buổi đã đóng. Thử 20 lượt liên tiếp, ghi nhận độ trễ và lỗi.
- [ ] Ngắt rồi bật lại Wi-Fi. Bo phải báo mất kết nối, không báo thành công giả và tự phục hồi. Thử khóa thiết bị sai phải bị từ chối. Khởi động lại VPS và bo, kiểm tra dữ liệu, ảnh và khả năng điểm danh.
- [ ] Chạy thử trọn một buổi bằng pin. Lên lịch sao lưu mã hóa hằng ngày ngoài VPS, thử khôi phục và đặt thời hạn giữ ảnh. Nếu cần quay về bản LAN, dừng ghi trên cloud, lưu các bản ghi mới, đối soát trước khi bật lại backend cũ và nạp firmware LAN.
