# Kế hoạch triển khai Blynk + Cloudflare Tunnel + backend local

> **Cập nhật phase 1–4** — Xem [hướng dẫn vận hành bản V6](tu-dong-hoa-diem-danh.md) cho firmware có xác minh chữ ký và launcher `START-SYSTEM.bat`. Các bước sửa URL và nạp lại mỗi khi Quick Tunnel đổi địa chỉ trong kế hoạch ban đầu bên dưới chỉ áp dụng cho firmware cũ.

**Mục tiêu** — ESP32-S3 dùng pin dự phòng và hotspot điện thoại 2,4 GHz. Laptop ở mạng khác vẫn nhận ảnh, xác minh khuôn mặt và lưu điểm danh. Người vận hành xem trạng thái và tạm dừng quét từ Blynk Web Dashboard.

**Giới hạn vận hành** — Laptop phải bật, không ngủ và có Internet trong buổi điểm danh. FastAPI, bộ lọc đường dẫn và tunnel phải cùng hoạt động. React chỉ cần khi quản lý buổi học. Khi laptop tắt, Blynk vẫn có thể thấy bo online nhưng bo không thể xác minh hay ghi điểm danh.

Đây là kế hoạch cho một bo và một laptop Windows. Các ô chưa đánh dấu là việc cần làm. Các lệnh minh họa chạy bằng PowerShell tại thư mục gốc repo, mỗi tiến trình chạy lâu dùng một cửa sổ riêng.

> **Trạng thái triển khai** — Đã kiểm tra Caddy và FastAPI trên loopback với DB tạm, nạp cả hai model AI, build React và firmware. Đã tích hợp MQTT qua TLS cho Blynk và HTTPS cho 5 API. Chưa nạp bo hay kiểm tra kết nối thật. Giữ tunnel đóng cho tới khi hoàn thành các bước kiểm tra local. Firmware cũ gửi ảnh thiếu khóa sẽ bị backend mới từ chối với HTTP 403, kể cả trên LAN. Khi thử LAN, nạp firmware cùng phiên bản với backend và chỉ dùng dữ liệu thử trên mạng tin cậy.

## 1. Kiến trúc và phạm vi

```text
Pin dự phòng → USB → ESP32-S3 + RC522 + OV3660 + TFT
                         │ Hotspot điện thoại → Internet
                         ├── TLS ── Blynk Cloud ↔ Web Dashboard
                         └── HTTPS ── Cloudflare
                                          │ Tunnel do laptop kết nối ra
Laptop Windows                            ▼
  cloudflared → Caddy 127.0.0.1:8081 → FastAPI 127.0.0.1:8000
                                             ↑          ├── YuNet + SFace
  Trình duyệt → React/Vite localhost:5173 ───┘          └── SQLite + ảnh local
```

| Thành phần | Trách nhiệm |
|---|---|
| ESP32-S3 | Đọc thẻ, chụp JPEG, gửi yêu cầu, hiển thị kết quả, báo tình trạng thiết bị. |
| Blynk | Giám sát bo, nhận số đếm và gửi lệnh cho phép quét. Không nhận ảnh, UID, MSSV, tên hay điểm xác minh. |
| Cloudflare Tunnel | Chuyển tiếp yêu cầu của bo qua Internet đến laptop. Cloudflare xử lý lưu lượng HTTPS tại biên, bao gồm ảnh gửi lên. Không mở cổng router. |
| Caddy | Lọc phương thức, đường dẫn và kích thước yêu cầu ngay trên laptop. Dùng cùng chính sách cho cả hai loại tunnel. |
| FastAPI và React | Giữ logic buổi học, AI, dữ liệu và quyền quản trị hiện tại. Chỉ kết quả do backend xác nhận mới được tính là điểm danh thành công. |

**Chọn cách chạy trước khi nạp firmware**

| Tình huống | Lựa chọn | Hệ quả với bo |
|---|---|---|
| Demo miễn phí, chưa có tên miền | [Quick Tunnel](https://developers.cloudflare.com/tunnel/get-started/quick-tunnels/) | Không cần tài khoản Cloudflare. Mỗi lần tạo tunnel có hostname mới. Phải cập nhật địa chỉ trên bo trước buổi demo. |
| Dùng thường xuyên, muốn chỉ cắm pin | [Tunnel có tên và hostname cố định](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/get-started/create-remote-tunnel/) | Cần tên miền quản lý trên Cloudflare cho cách cấu hình này. Có thể phát sinh phí tên miền. Nạp hostname một lần và dùng lại khi khởi động tunnel. |

Ưu tiên Quick Tunnel với dữ liệu thử trước. Khi cần mang mạch đi mà không có cáp hay laptop bên cạnh, dùng hostname cố định hoặc giữ nguyên tiến trình Quick Tunnel trong suốt buổi. Không tự đổi URL từ Blynk vì địa chỉ đó sẽ nhận ảnh và khóa đầu đọc.

## 2. Chuẩn bị và kiểm tra mốc ban đầu

- [x] Sao lưu nhất quán DB đang sử dụng và thư mục ảnh khi đã dừng ghi. Với cấu hình mặc định, đó là `backend/attendance.db` và `backend/data/faces/`. Bản sao nằm trong `backend/backups/` ngoài Git. Đã kiểm tra SQLite và đối chiếu từng tệp ảnh.
- [ ] Giữ bản firmware LAN đã chạy tốt để so sánh.
- [ ] Chạy [backend](../scripts/start-backend.bat) và [frontend](../scripts/start-frontend.bat). Kiểm tra cả hai model nạp thành công trong log, thử điểm danh bằng hồ sơ thử. Trang gốc báo online chưa chứng minh AI hoạt động.
- [ ] Giữ mạng LAN hiện tại, chuyển nguồn từ laptop sang pin qua cổng USB của bo. Thử quét, để yên 30 phút rồi quét lại. Ghi thời gian chạm thẻ đến khi TFT báo kết quả, kiểm tra pin có tự ngắt hoặc bo có reset lúc chụp hay không.
- [ ] Chuẩn bị Blynk Web Dashboard, PlatformIO, [cloudflared cho Windows](https://developers.cloudflare.com/cloudflare-one/networks/connectors/cloudflare-tunnel/downloads/) và [Caddy](https://caddyserver.com/download). Kiểm tra bằng `cloudflared --version` và `caddy version`.
- [ ] Chọn hồ sơ thử được phép sử dụng. Trước khi dùng ảnh thật, xác nhận phạm vi cho phép truyền ảnh qua Cloudflare, quyền xem và thời gian lưu ảnh. Nếu yêu cầu ảnh chỉ đi trong LAN, dừng ở cấu hình LAN.

**Điều kiện qua bước** — Xác minh đã hoạt động bằng pin trên LAN. Chưa mở tunnel.

## 3. Khóa API dành cho mạch

### 3.1. Những thay đổi ở backend

- [x] Trong [attendance.py](../backend/app/api/v1/attendance.py), thêm `Depends(require_reader)` từ [card_issues.py](../backend/app/api/v1/card_issues.py) cho cả `esp32/status` và `esp32/verify`. Trả 403 khi thiếu hoặc sai mã/khóa. Kiểm tra trước khi chạy AI hay ghi DB.
- [x] Yêu cầu `X-Reader-Code` trùng `CARD_READER_CODE` và `X-Reader-Key` trùng `CARD_READER_KEY`. Lấy mã thiết bị từ header đã xác thực, từ chối nếu `device_code` trong form khác mã này. Tái sử dụng cơ chế ghép cặp ở bước 5.
- [x] Giới hạn JPEG 1 MiB cho verify như [camera_tests.py](../backend/app/api/v1/camera_tests.py), kiểm tra dữ liệu ảnh và giới hạn số lần thử. Chấp nhận tối đa 6 lượt verify trong 10 giây cho một đầu đọc trên một worker. Cho phép chu kỳ status 5 giây bình thường và 1,5 giây khi cấp thẻ hoặc thử camera.
- [x] Thêm `Cache-Control: no-store` cho phản hồi thành công của 5 API thiết bị. Giới hạn CORS ở hai địa chỉ Vite local trong [main.py](../backend/app/main.py).
- [ ] Đổi khóa JWT mặc định và mật khẩu tài khoản mẫu trước khi vận hành. Rà soát log trên laptop và bo.
- [x] Tạo [scripts/start-backend-tunnel.bat](../scripts/start-backend-tunnel.bat) dựa trên script hiện tại, chạy Uvicorn với `--host 127.0.0.1 --port 8000`, bỏ `--reload` trong buổi demo. Giữ script LAN riêng. [Vite](../frontend/vite.config.js) đã chuyển tiếp `/api` vào đúng địa chỉ này.

### 3.2. Danh sách duy nhất được đi qua tunnel

Mọi yêu cầu đều phải có hai header xác thực. Các ID cấp thẻ và thử camera hiện do backend tạo bằng `uuid4().hex`.

| Phương thức | Đường dẫn | Nội dung cần giữ |
|---|---|---|
| GET | `/api/v1/attendance/esp32/status` | `X-Camera-Test: 1` để nhận lệnh thử camera, thông tin buổi học và lệnh cấp thẻ. |
| POST | `/api/v1/attendance/esp32/verify` | Multipart gồm `mssv`, `card_uid`, `device_code`, `request_id`, `image`. Backend chọn buổi học. |
| POST | `/api/v1/card-issues/{request_id}/reserve` | JSON chứa `card_uid`. Chỉ ghi thẻ sau khi reserve thành công. |
| POST | `/api/v1/card-issues/{request_id}/result` | JSON chứa `card_uid`, `readback`, `error`. |
| POST | `/api/v1/camera-tests/{test_id}/capture` | JPEG, `Content-Type: image/jpeg` và `X-Card-UID`. |

### 3.3. Bộ lọc local

- [x] Tạo [scripts/Caddyfile.reader](../scripts/Caddyfile.reader). Caddy chỉ lắng nghe trên loopback, mặc định trả 404, giới hạn toàn bộ multipart ở 1200 KB để chừa chỗ cho các trường và header. Tham khảo [bộ lọc yêu cầu](https://caddyserver.com/docs/caddyfile/matchers) và [request_body](https://caddyserver.com/docs/caddyfile/directives/request_body).

- [x] Caddy 2.11.9 đã xác nhận cấu hình hợp lệ và chạy thử với FastAPI. Khi khởi động lại, chỉ tiếp tục nếu lệnh validate thành công. Nếu PowerShell chưa nhận lệnh `caddy`, dùng `& "$env:USERPROFILE\Downloads\caddy_windows_amd64.exe"` thay cho `caddy` trong hai lệnh dưới đây nếu đã tải bản Windows vào Downloads.

```powershell
caddy validate --config .\scripts\Caddyfile.reader --adapter caddyfile
caddy run --config .\scripts\Caddyfile.reader --adapter caddyfile
```

- [x] Đã thử trên DB tạm. Cả 5 tuyến trả 403 với khóa sai. Khi khóa đúng, status và verify trả 200, mã cấp thẻ không tồn tại trả 404, phiên thử camera không tồn tại trả 409. Chưa kiểm thử phần cứng thật. Trước khi mở tunnel, chạy lại các lệnh sau từ cửa sổ khác và xác nhận lần lượt **403, 404, 404**. Không đưa khóa vào lịch sử lệnh.

```powershell
curl.exe -i http://127.0.0.1:8081/api/v1/attendance/esp32/status
curl.exe -i http://127.0.0.1:8081/docs
curl.exe -i http://127.0.0.1:8081/api/v1/students
```

**Điều kiện qua bước** — Kiểm tra đủ 5 tuyến, cả đúng và sai khóa. Các API đăng nhập, danh sách, ảnh, log, quản trị, `/openapi.json` và phương thức ngoài danh sách đều bị chặn. Không trỏ tunnel trực tiếp đến 8000 hoặc 5173.

## 4. Cấu hình Blynk

- [x] Tạo Template, Device và Web Dashboard với V0–V5. Điện thoại chỉ cần phát Wi-Fi 2,4 GHz.
- [x] Đã điền Auth Token của Device trong `include/secrets.h` và biên dịch firmware. Cần thử kết nối thật trên bo. Không đưa token vào Git hoặc chat.
- [ ] Mở **Devices → thiết bị vừa tạo** để xem dữ liệu thật sau khi nạp. Bật **Attendance Enable** nếu muốn cho phép quét khi đã có buổi học.

[Blynk MQTT](https://docs.blynk.io/en/blynk.cloud-mqtt-api/device-mqtt-api/datastreams) nhận diện Datastream bằng **tên**. Giữ nguyên chính tả và khoảng trắng trong cột đầu của bảng. Không gửi ảnh hay mã sinh viên qua MQTT.

| Tên Datastream | Pin | Kiểu và phạm vi | Widget | Nguồn và ý nghĩa |
|---|---|---|---|---|
| Attendance Enable | V0 | Integer 0–1 | Switch | Web Dashboard cho phép hoặc tạm dừng quét điểm danh. Mặc định 1 khi cài đặt lần đầu. |
| WiFi Signal | V1 | Integer -127–0 | Gauge | Bo gửi cường độ Wi-Fi, đơn vị dBm. |
| Backend Status | V2 | Integer 0–1 | LED | Bo nhận được status hợp lệ từ backend gần đây. Không đồng nghĩa với đang mở buổi học. |
| Attendance Success | V3 | Integer 0–2147483647 | Value | Số lần backend xác nhận điểm danh mới kể từ khi bo khởi động. |
| Attendance Failed | V4 | Integer 0–2147483647 | Value | Số lần backend từ chối, loại trừ quét trùng và lỗi mạng. |
| Device Status | V5 | String | Label | Trạng thái ngắn như `READY`, `NO_SESSION`, `PAUSED`, `API_DOWN`, `CHECK_RESULT`. |

- [x] Gửi một bản tin `batch_ds` cho V1–V5 khi trạng thái hoặc bộ đếm đổi, sau kết nối lại và định kỳ 5 phút. V3/V4 là bộ đếm từ lúc khởi động. Báo cáo chính thức lấy từ DB local.

**Quy tắc điều khiển** — V0 không mở hoặc đóng buổi học. Khi tắt, hoàn tất yêu cầu đang xử lý rồi chặn lượt điểm danh mới, vẫn cho phép lệnh cấp thẻ và thử camera của quản trị viên. Lưu trạng thái cuối vào NVS khi thay đổi. Mất Blynk thì giữ giá trị đã lưu. Khi kết nối lại, yêu cầu giá trị V0 qua `get/ds`. Nếu sau 3 giây chưa có phản hồi, bo dùng lại trạng thái đã lưu. Không dùng V0 làm cơ chế phân quyền.

## 5. Cập nhật firmware ESP32-S3

Thư mục thực thi là [IoT_Attendance_System](../hardware/esp32/IoT_Attendance_System/), môi trường PlatformIO `esp32-s3-n16r8`. Giữ `SYSTEM_RUN_MODE=0` cho vận hành.

| Tệp | Công việc |
|---|---|
| [include/config.h](../hardware/esp32/IoT_Attendance_System/include/config.h) | Tách SSID, mật khẩu hotspot và token ra `include/secrets.h` đã được Git bỏ qua. Tạo `secrets.example.h` với giá trị giả. Đặt `SERVER_BASE_URL` là HTTPS, không kèm `/api/v1` hoặc dấu gạch cuối. |
| [reader_key.py](../hardware/esp32/IoT_Attendance_System/reader_key.py) | Dùng cơ chế có sẵn. Khi build, script lấy `CARD_READER_KEY` từ môi trường hoặc `backend/.card-reader-key`. FastAPI phải dùng cùng khóa 64 ký tự hex và `CARD_READER_CODE` trùng `DEVICE_CODE`. Không mặc định rằng PlatformIO tự đọc `backend/.env`. |
| [platformio.ini](../hardware/esp32/IoT_Attendance_System/platformio.ini) | Dùng MQTT và HTTP client của ESP-IDF có sẵn trong Arduino ESP32. |
| [src/wifi_manager.cpp](../hardware/esp32/IoT_Attendance_System/src/wifi_manager.cpp) | Giữ một nơi quản lý Wi-Fi, kết nối lại có khoảng nghỉ, đồng bộ giờ qua NTP trước khi gọi TLS. Báo riêng lỗi Wi-Fi và lỗi đồng bộ giờ. |
| [src/api_manager.cpp](../hardware/esp32/IoT_Attendance_System/src/api_manager.cpp) | Đổi cả 5 yêu cầu sang TLS có xác minh CA và hostname. Sửa mặc định cổng 80 thành 443 cho HTTPS. Đã bổ sung hai header đầu đọc vào POST multipart. Giữ gửi ảnh theo từng phần từ PSRAM. |
| [src/blynk_manager.cpp](../hardware/esp32/IoT_Attendance_System/src/blynk_manager.cpp) | [Xác thực Blynk](https://docs.blynk.io/en/blynk.cloud-mqtt-api/device-mqtt-api/authentication) qua MQTT TLS cổng 8883, nhận lệnh từ `downlink/ds/Attendance Enable`. Tác vụ MQTT của ESP-IDF giữ kết nối riêng. |
| [src/main.cpp](../hardware/esp32/IoT_Attendance_System/src/main.cpp) | Kiểm tra V0 trước nhánh đọc thẻ điểm danh. Giữ thứ tự ưu tiên cấp thẻ, thử camera. Hiển thị tạm dừng trên TFT. Kiểm tra Blynk online qua Web Dashboard và API qua V2. |

- [ ] Trên đường gửi ảnh, đọc trọn phản hồi theo `Content-Length` hoặc chunked, có thời hạn chờ. Phân biệt JSON hợp lệ với trang lỗi HTML, 403, 413, 429, 5xx và timeout. Không tắt xác minh TLS, không tự chuyển về HTTP hoặc theo redirect tới host lạ.
- [ ] Khi POST mất phản hồi, hiển thị “Chưa rõ kết quả, kiểm tra dashboard”. Không tự động gửi lại ảnh. Không tăng V3/V4 cho đến khi có phản hồi nghiệp vụ rõ ràng. Dùng ID duy nhất cho từng lần quét, không chỉ dựa vào `millis()` sau reboot.
- [x] Xóa log Serial chứa MSSV, UID và toàn bộ phản hồi xác minh.
- [ ] Kiểm tra heap và PSRAM khi đồng thời giữ TLS Blynk, chụp JPEG và gửi HTTPS. Đảm bảo trả frame camera ở mọi nhánh lỗi.
- [ ] Nếu dùng Quick Tunnel, đặt hostname tạm sau bước 6 rồi mới build và nạp. Bản đầu cho phép nạp lại khi hostname đổi. Nâng cấp tùy chọn là nhập hostname qua USB Serial và lưu NVS, chỉ nhận hostname hợp lệ từ người vận hành.

## 6. Mở tunnel và nạp bo

Chỉ thực hiện khi bước 3 đã đạt. Chọn **một** trong hai cách.

### A. Quick Tunnel cho buổi thử

**Cách chạy trên Windows** — Lưu `secrets.h` rồi dừng các cửa sổ backend và Caddy cũ bằng Ctrl+C nếu đang chạy. Không cần cắm bo. Từ thư mục gốc dự án, chạy [script Quick Tunnel](../scripts/start-quick-tunnel.bat).

```powershell
.\scripts\start-quick-tunnel.bat
```

Script chạy FastAPI và Caddy trên loopback, kiểm tra quyền truy cập rồi tạo URL công khai tạm thời cho 5 tuyến của đầu đọc. Khi kiểm tra HTTPS trả đúng 403/404/404, script cập nhật `SERVER_BASE_URL` và `ALLOW_LAN_HTTP` trong `include/secrets.h`. Chờ `[READY]`, giữ terminal này mở rồi mới cắm bo và nạp firmware ở terminal khác. Dùng Ctrl+C để dừng. Lần sau nếu URL thay đổi, cần nạp lại. Muốn chỉ kiểm tra local rồi thoát, thêm `--check`. Dùng dữ liệu thử và không chia sẻ URL.

**Cách thủ công** — Nếu đã chạy FastAPI và Caddy riêng, có thể chỉ chạy cloudflared rồi tự sửa cấu hình.

```powershell
cloudflared tunnel --url http://127.0.0.1:8081
```

- [ ] Giữ cửa sổ đang chạy. Sao chép URL dạng `https://<tên-ngẫu-nhiên>.trycloudflare.com` vào `SERVER_BASE_URL` trong `include/secrets.h`, đặt `ALLOW_LAN_HTTP` bằng 0. Khi tunnel được tạo lại phải cập nhật URL mới.

### B. Hostname cố định cho những buổi sau

- [ ] Trong Cloudflare, tạo tunnel cho laptop, chọn Windows và làm theo lệnh cài connector ở dashboard. Giữ token connector trên laptop, không đưa vào Git, firmware hoặc Blynk.
- [ ] Thêm Published application cho hostname như `reader.example.com`, trỏ dịch vụ HTTP tới `127.0.0.1:8081`. Dùng `https://reader.example.com` trên ESP32. Thay tên ví dụ bằng tên miền thực. Kiểm tra hostname vẫn hoạt động sau khi khởi động lại laptop.

### Kiểm tra chung

- [ ] Lặp lại ba lệnh kiểm tra ở bước 3.3 với URL công khai, từ mạng khác. Không tiếp tục nếu có thể truy cập giao diện quản trị hoặc status trả thông tin khi thiếu khóa.
- [ ] Bật hotspot 2,4 GHz, đặt SSID và mật khẩu vào cấu hình riêng. Đóng Serial Monitor. Dùng [script nạp có sẵn](../scripts/upload-firmware.bat) để chọn cổng COM.

```powershell
.\scripts\upload-firmware.bat --list
.\scripts\upload-firmware.bat
```

- [ ] Rút USB laptop, cắm pin dự phòng. Giữ laptop trên mạng khác. Xác nhận Blynk online, V2 sáng, TFT hiển thị đúng trạng thái buổi học.

## 7. Kiểm thử và điều kiện nghiệm thu

- [x] Cập nhật [test_esp32_api.py](../backend/tests/test_esp32_api.py) và [test_dashboard.py](../backend/tests/test_dashboard.py) để các ca hợp lệ dùng header giả phù hợp với fixture. Sửa kỳ vọng status thiếu khóa thành 403. Thêm ca sai mã, sai khóa, mã form khác header, ảnh quá lớn và khóa sai không gọi AI. Cô lập DB, khóa và thư mục ảnh kiểm thử khỏi dữ liệu thật.
- [x] Đã chạy test backend với [cấu hình cô lập](../backend/tests/conftest.py) và build firmware. Chạy lại sau các thay đổi tiếp theo.

```powershell
Push-Location .\backend
try {
    .\venv\Scripts\python.exe -m pytest -q
} finally {
    Pop-Location
}
& "$env:USERPROFILE\.platformio\penv\Scripts\pio.exe" run --project-dir .\hardware\esp32\IoT_Attendance_System --environment esp32-s3-n16r8
```

| Thử nghiệm thực tế | Kết quả bắt buộc |
|---|---|
| Bo dùng pin và hotspot, laptop ở mạng khác | Không cần Serial Monitor. Nhận đúng lịch học. Ghi đúng một bản ghi khi thẻ và mặt hợp lệ. |
| Quét lại, sai mặt, chưa mở buổi | Quét trùng không tăng V3 hoặc tạo bản ghi mới. Sai mặt có phản hồi từ chối. Chưa mở buổi không ghi nhận. |
| Tắt V0 rồi khởi động lại bo | Không quét điểm danh cho đến khi bật lại. Lệnh cấp thẻ và thử camera từ React vẫn chạy. |
| Mất Blynk, tunnel vẫn hoạt động | Giữ trạng thái V0 cuối, không treo quét. Khi phục hồi, đồng bộ V0 và số đếm. |
| Dừng FastAPI hoặc tunnel, giữ hotspot | Blynk vẫn online nếu còn mạng. V2 tắt, V5 hiện API_DOWN, TFT báo lỗi. Không báo điểm danh thành công. |
| Ngắt mạng khi đang gửi ảnh | Không gửi lại tự động. Đối chiếu bản ghi trên React trước khi quét lại. |
| Mất Wi-Fi rồi bật lại | Bo tự kết nối, đồng bộ giờ, phục hồi API và Blynk, không cần reset thủ công. |
| Chạy 20 lượt và để yên 30 phút | Không reset, không treo, pin không tự ngắt. Ghi độ trễ từng lượt, số lỗi và bộ nhớ còn trống để so với mốc LAN. |
| Kiểm tra dữ liệu | Không có ảnh hoặc thông tin sinh viên trên Blynk. Không có khóa trong Git, log hoặc ảnh chụp màn hình demo. |

## 8. Quy trình cho mỗi buổi và cách quay lại LAN

1. Bật laptop, tạm ngăn máy ngủ. Chạy backend chỉ trên loopback, kiểm tra AI và DB, mở React bằng `scripts/start-frontend.bat`.
2. Chạy Caddy rồi kiểm tra tunnel. Nếu dùng Quick Tunnel, đối chiếu hostname với firmware. Kiểm tra lại đường dẫn bị chặn từ bên ngoài.
3. Bật hotspot, cấp nguồn bo, kiểm tra V0, V2 và TFT. Mở buổi trên React. Dùng hồ sơ thử trước khi bắt đầu.
4. Kết thúc buổi trên React, đối soát DB, tắt tunnel hoặc vô hiệu hóa route nếu không cần truy cập, rồi dừng Caddy và backend. Khôi phục chế độ ngủ ban đầu.
5. Nếu tunnel gặp sự cố, giữ nguyên DB. Đóng tunnel, cho bo và laptop vào cùng LAN tin cậy. Dùng bản firmware LAN đã bổ sung header xác thực, chạy [script LAN](../scripts/start-backend.bat) và giới hạn tường lửa cho mạng nội bộ. Dùng dữ liệu thử nếu kết nối LAN còn là HTTP. Không bỏ xác thực để chạy lại firmware cũ.

**Hoàn thành khi** mọi ca nghiệm thu đạt, có số liệu thử qua hai mạng và người vận hành có thể tự khởi động lại hệ thống theo quy trình trên. Không cần thuê VPS hay chuyển database ra khỏi laptop.
