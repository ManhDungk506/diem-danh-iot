# Chạy ESP32-S3 bằng pin với Blynk V6 và Quick Tunnel

Laptop chạy FastAPI, hai model AI, Caddy, Quick Tunnel và giao diện quản lý. Mạch nhận URL qua Blynk và gửi ảnh qua HTTPS đến backend. Laptop và mạch có thể dùng hai mạng khác nhau. Laptop phải bật, có Internet và không ngủ trong buổi điểm danh.

## Chuyển từ bản dùng URL cố định

**Chưa cần cắm mạch khi thực hiện bước 1 và 2.** Giữ nguyên `secrets.h` hiện có trên máy này. Không chia sẻ AuthToken, khóa đầu đọc, khóa ký hoặc file firmware.

1. Trong Blynk Console, mở template **IoT Attendance System** → **Datastreams** → **New Datastream** → **Virtual Pin**. Đặt tên chính xác `Server Config`, pin `V6`, kiểu `String`. Lưu và áp dụng cho thiết bị hiện tại. Giữ nguyên V0–V5. Không cần widget V6 hay ứng dụng điện thoại.
2. Tại thư mục gốc, chạy `.\scripts\START-SYSTEM.bat --check`. Lệnh dùng cổng, database, thư mục ảnh và khóa đầu đọc tạm. Nó khởi động dịch vụ local, thử cả yêu cầu hợp lệ và yêu cầu bị chặn rồi tự dừng. Lệnh không kiểm tra tài khoản Blynk hay tạo tunnel.
3. Khi sẵn sàng chuyển sang **phase 5**, dùng Ctrl+C trong các cửa sổ chạy bản cũ. Chạy `.\scripts\START-SYSTEM.bat`. Chờ `[READY] HTTPS + Blynk V6 verified`. Dòng này xác nhận laptop đã ghi và đọc lại V6, chưa xác nhận mạch nhận cấu hình.
4. **Đến đây mới cắm mạch bằng cáp USB dữ liệu.** Đóng Serial Monitor, chạy `.\scripts\upload-firmware.bat` và chọn đúng cổng COM của ESP32-S3. Chỉ cần nạp một lần cho bản nâng cấp này. Firmware cũ chưa đọc được V6.
5. Kiểm tra trên trang **Device** của Blynk. Khi chưa có buổi học, trạng thái mong đợi là Online, V2 bằng 1 và V5 là `NO_SESSION` nếu V0 đang bật. Nếu V0 tắt, V5 có thể là `PAUSED`.
6. Rút cáp USB và chuyển sang pin dự phòng. Chờ mạch kết nối lại, mở một buổi thử và đối chiếu kết quả quét với dashboard local.

## Mỗi lần sử dụng

Nhấp đúp `scripts\START-SYSTEM.bat` và giữ cửa sổ mở. Dashboard ở `http://127.0.0.1:5173`. Có thể dùng `--no-browser`. Dùng Ctrl+C để dừng các tiến trình do launcher khởi chạy. Nếu báo cổng bận, kiểm tra các cửa sổ cũ đang dùng 8000, 8081, 2019 hoặc 5173. Không chạy song song `start-quick-tunnel.bat` vì script cũ sửa `secrets.h`.

**Dùng máy mới** cần Python trong `backend\venv` với `backend/requirements.txt`, các model của dự án, Node.js với `npm ci` trong `frontend`, Caddy và cloudflared. Sao lưu riêng tư `backend/.reader-signing/`, `backend/.card-reader-key` và `hardware/esp32/IoT_Attendance_System/include/secrets.h`. Nếu dùng biến môi trường cho khóa đầu đọc, đảm bảo backend và lúc build dùng cùng khóa. Mất cặp khóa ký gốc sẽ cần ghép lại bằng cách nạp firmware có khóa công khai mới.

## Đổi Wi-Fi bằng trình duyệt điện thoại

- Khi chưa kết nối Wi-Fi sau khoảng 20 giây, mạch mở mạng `Attendance-Setup`. Muốn đổi ngay khi đang online, giữ BOOT khoảng 5 giây **sau khi mạch đã khởi động** rồi thả khi màn hình đổi. Không giữ BOOT lúc cấp nguồn hoặc reset.
- Trên điện thoại, chọn `Attendance-Setup`, nhập mật khẩu ngẫu nhiên trên TFT, chấp nhận giữ kết nối không có Internet, rồi mở `http://192.168.4.1` nếu trang chưa tự hiện.
- Chọn mạng 2,4 GHz hoặc nhập tên thủ công. Nếu dùng chính điện thoại đó để phát Wi-Fi, nhập thông tin hotspot, nhấn **Kết nối và lưu** rồi bật hotspot trong vòng 60 giây. Khi dùng hai thiết bị, có thể để hotspot bật sẵn.
- Mạch chỉ lưu mạng sau khi nhận được kết nối Wi-Fi. Bước này chưa xác nhận Internet. Mạch lưu tối đa 5 mạng trong NVS, ưu tiên mạng đã lưu có tín hiệu mạnh và luân phiên thử mạng khác nếu lỗi. Sai mật khẩu sẽ giữ danh sách cũ. Sau 60 giây thử mạng mới và 10 giây chờ, mạch thử lại mạng đã lưu.
- Mạng cài đặt tắt khi kết nối thành công hoặc hết phiên 5 phút. Nếu vẫn mất Wi-Fi, mạch có thể mở phiên mới với mật khẩu mới. Có thể cần kết nối lại mạng cài đặt nếu điện thoại tự chuyển sang dữ liệu di động.

## Cơ chế phục hồi và xác thực

- Launcher kiểm tra FastAPI, DB, model AI và Caddy. Đường dẫn trạng thái thiếu khóa phải trả 403. `/docs` và `/api/v1/students` qua Caddy phải trả 404. Launcher chạy cloudflared với HTTP/2 và chỉ công bố URL khi các kiểm tra HTTPS qua tunnel thành công.
- Laptop ký chuỗi `v1|mã_thiết_bị|UTC_mili_giây|URL` bằng ECDSA P-256/SHA-256, nối chữ ký DER mã hóa Base64 rồi [ghi V6 qua HTTPS](https://docs.blynk.io/en/blynk.cloud/device-https-api/update-datastream-value) và [đọc lại](https://docs.blynk.io/en/blynk.cloud/device-https-api/get-datastream-value). Khóa riêng ở laptop. Firmware dùng khóa công khai và [MQTT của Blynk](https://docs.blynk.io/en/blynk.cloud-mqtt-api/device-mqtt-api/datastreams) để nhận `Server Config` khi kết nối, khi có cập nhật hoặc khi đồng bộ định kỳ.
- Sau khi đồng bộ giờ, mạch kiểm tra chữ ký, mã thiết bị, phiên bản tăng dần, hạn 24 giờ và sai lệch tương lai tối đa 5 phút. Chỉ nhận `https://<một-nhãn>.trycloudflare.com`. Mạch thử API trạng thái bằng khóa đầu đọc qua TLS trước khi thay bản ghi NVS. Nếu thất bại, địa chỉ cũ còn hạn vẫn được dùng. Laptop gia hạn V6 sau 6 giờ. Khi có token, firmware bỏ qua URL Quick Tunnel cũ trong `secrets.h`.
- Mất Wi-Fi hoặc API khiến mạch thử lại sau 2, 5, 10, 20 rồi tối đa 30 giây giữa các lần thử, ngoài thời gian quét mạng và chờ phản hồi. MQTT có chu kỳ kết nối lại riêng. Launcher thử phục hồi tunnel khi tiến trình thoát hoặc 3 lần kiểm tra liên tiếp thất bại. Nếu Blynk lỗi, launcher giữ tunnel đang chạy và thử lại V6.
- Khi V5 là `SYNCING_SERVER`, kiểm tra giờ mạng, tên V6 và dòng `[READY]`. Khi `API_DOWN`, xem log backend và tunnel. Khi `CHECK_RESULT`, kiểm tra lịch sử trước khi quét lại. Firmware không tự gửi lại ảnh khi chưa biết kết quả. Không có hàng đợi điểm danh ngoại tuyến.
- Khi mất Wi-Fi hoặc mất nguồn, mạch không gửi được trạng thái mới lên Blynk. V0 là lựa chọn cho phép quét. Công tắc còn sáng không xác nhận thiết bị có điện. Xem thêm Online/Offline và V2 khi mạch đã kết nối.

## Kiểm thử nghiệm thu phase 5

| Thao tác | Kết quả mong đợi |
| --- | --- |
| Dừng launcher rồi bật lại khi mạch dùng pin | Mạch nhận URL mới và V2 về 1, không nạp lại firmware |
| Tắt hotspot rồi bật lại | Mạch tự kết nối và lấy lại trạng thái phiên học |
| Nhập sai mật khẩu mạng mới | Mạng cũ vẫn dùng được, không lưu mật khẩu sai |
| Đổi sang hotspot khác và khởi động lại mạch | Mạch nhớ mạng mới |
| Tắt rồi bật V0, thử quét một thẻ hợp lệ | Mạch tạm dừng rồi hoạt động lại, dashboard ghi đúng một lượt |
| Tắt nguồn khi đang dùng pin | Đợi Blynk phát hiện Offline, không dựa vào màu V0 |
