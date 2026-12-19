# Hoàn thiện hệ thống điểm danh RFID và AI

## Thay đổi nghiệp vụ

- **Tài khoản và quyền.** Chỉ Admin và Giảng viên được đăng nhập. Admin quản lý tài khoản giảng viên, danh mục, sinh viên, RFID, thiết bị và AI. Giảng viên xem học phần, sinh viên, buổi học, báo cáo và ảnh xác minh thuộc phạm vi phụ trách. Quyền được kiểm tra ở Backend. Bản ghi tài khoản sinh viên cũ vẫn giữ trong SQLite để bảo toàn dữ liệu.
- **Đào tạo.** Lớp sinh hoạt, môn học và lớp học phần có giao diện riêng. Môn học có số tín chỉ và trạng thái. Học phần dùng danh sách đăng ký có sẵn, hỗ trợ một sinh viên theo nhiều nhóm hoặc học kỳ của cùng môn. Giảng viên tạo buổi mới từ học phần, hoặc sao chép lịch và cấu hình thiết bị qua chức năng Tạo buổi tiếp theo. Sao chép mặc định tăng một tuần và cho sửa ngày giờ trước khi lưu.
- **Phiên và điểm danh.** Buổi mới tạo ở trạng thái Chưa mở và có mã riêng do Backend cấp. Khi mở, hệ thống giữ danh sách sinh viên cho phiên. Thiết bị đã gán phiên đang mở không được gán chồng. Phiên quá giờ ngừng nhận điểm danh, sau khi đóng mới chốt vắng mặt. Trên trang Điểm danh theo buổi, giảng viên có thể điều chỉnh phiên đã đóng. Điều chỉnh yêu cầu lý do, lưu kết quả trước/sau, tài khoản và thời gian, đồng thời giữ log xác minh AI gốc.
- **Sinh viên và RFID.** Lưu JPEG đăng ký bằng API tệp hỗ trợ đường dẫn Unicode trên Windows, kiểm tra chất lượng và một khuôn mặt trước khi lưu. Thao tác ngừng hoạt động sinh viên giữ lịch sử. Admin cấp, khóa, mở khóa, thu hồi hoặc cấp lại thẻ và xem nhật ký. ESP32 kiểm tra đúng UID trước ghi, đọc lại Block 4, lưu báo cáo chưa xác nhận vào NVS và thử đồng bộ sau khi kết nối lại. Backend đối chiếu UID và chủ thẻ trước điểm danh.
- **Kết nối và kết quả.** Firmware mới giữ mã phiên từ precheck, dùng mã yêu cầu phân biệt các lần khởi động và đưa TFT sang trạng thái đang xác nhận khi phản hồi bị mất. Backend lưu kết quả thành công cùng bản ghi, tra theo thiết bị và mã yêu cầu. Firmware tra lại kết quả mà không phải lưu hoặc gửi lại JPEG sau reboot. Các giới hạn của đối soát vật lý được nêu bên dưới.
- **Thiết bị và AI.** Phân tích AI có các tab Lịch sử xác minh, Chi tiết phân tích và Cấu hình AI. Giữ nguyên 4 ảnh, 8 bước, các lần chụp và toàn bộ thông số thực tế đã có. Cấu hình độ nét, sáng, YuNet, SFace và số lần sai trước khóa tạm chỉ đổi khi Admin lưu, có audit log. Retry ảnh chất lượng tiếp tục dùng tối đa 3 lần. Debug có quyền truy cập, giới hạn thời gian/số lượt/tổng 128 MiB, xóa có quyền và tùy chọn bật/tắt lưu ảnh. Telemetry dùng heartbeat cho RSSI, RC522, OV3660, IP, firmware và FSM. TFT hiển thị Chưa xác minh nếu thiết bị chưa có tín hiệu kiểm tra màn hình độc lập.
- **Báo cáo.** Xuất CSV UTF-8 có phân quyền. Trang Báo cáo lọc theo môn, học phần, sinh viên, buổi và khoảng ngày. Xuất từ Điểm danh theo buổi có toàn bộ roster và trạng thái vắng. Báo cáo bản ghi có tối đa 500 dòng trên màn hình, CSV chứa tất cả kết quả khớp bộ lọc.

## Các phần đã gỡ khỏi luồng vận hành

- Đăng nhập sinh viên, trang Điểm danh của tôi, API `/attendance/my` và nội dung/tài khoản mẫu được điền sẵn trên màn hình đăng nhập.
- Các API điểm danh webcam/QR cũ và lớp đọc mô phỏng không còn được gọi. Gỡ `jsqr`. Webcam đăng ký ảnh và các bài test của bộ phân tích QR/LCD vẫn dùng được. Sketch cũ trong `hardware/esp32/firmware/` chỉ là tham chiếu ngoài project PlatformIO hiện hành.
- Mục Cấu hình hệ thống và AI độc lập. Cấu hình chuyển vào tab Phân tích AI. Trang Thiết bị tập trung vào trạng thái, cấu hình ESP32 và nhật ký phần cứng.
- Ghi thẻ qua Serial trong mode 0. Chẩn đoán và ghi thử trong mode 3 vẫn có. Cấp thẻ vận hành phải qua job trên Dashboard để đối chiếu database.
- Tự seed dữ liệu demo khi khởi động. Có thể seed chủ động trên môi trường thử bằng `python -m app.db.init_db --seed-demo`.

## Tệp thay đổi theo phân hệ

| Phân hệ | Tệp |
|---|---|
| Quyền, cấu hình, khởi động | `backend/app/api/deps.py`, `api/v1/auth.py`, `api/v1/administration.py`, `core/config.py`, `core/ai_runtime.py`, `main.py` |
| Đào tạo, phiên, điểm danh | `backend/app/api/v1/{classes,subjects,courses,sessions,students,attendance,reports}.py`, `services/{session_service,student_service,attendance_service}.py`, `schemas/{class_schema,attendance_session,attendance}.py` |
| Thiết bị, RFID và AI | `backend/app/api/v1/{devices,rfid}.py`, `services/{device_service,rfid_service,debug_capture_service}.py`, `schemas/device.py`, `device/device_protocol.py`, `ai/{face_detector,face_verifier}.py` |
| SQLite | `backend/app/db/{database,init_db}.py`, `models/{__init__,operations,enrollment,subject,attendance_session,device,idempotency_record}.py` |
| Frontend | `frontend/src/routes/AppRoutes.jsx`, `components/ProtectedRoute.jsx`, `components/layout/{Sidebar,Layout}.jsx`, `pages/{LoginPage,DashboardPage,ClassesPage,SessionsPage,SessionAttendancePage,AdministrationPage,StudentsPage,StudentDetailPage,DevicesPage,AiAnalysisPage,SettingsPage,AttendanceHistoryPage,ReportsPage}.jsx`, `services/{attendanceService,reportService,sessionService}.js`, `utils/aiInspectorData.js`, `package.json`, `package-lock.json` |
| Đã gỡ | `frontend/src/pages/MyAttendancePage.jsx`, `backend/app/device/{base_reader,camera_provider,simulated_reader}.py` |
| Firmware | `hardware/esp32/IoT_Attendance_System/include/{api_manager,rfid_manager}.h`, `src/{api_manager,main,rfid_manager}.cpp`. Chân GPIO, trình điều khiển TFT, cấu hình camera và ngưỡng AI ban đầu giữ nguyên |
| Kiểm thử và hướng dẫn | `backend/tests/{test_audit_suite,test_esp32_api,test_lecturer_workflow,test_rfid_and_system_complete}.py`, `README.md`, báo cáo này |

## SQLite và cách áp dụng

Sao lưu được tạo bằng API SQLite tại `backend/attendance.db.before_refactor_20261219_153612.bak`. `quick_check` trả `ok`. Bản sao chứa dữ liệu vận hành và được loại khỏi Git. Không dùng bản sao này làm dữ liệu demo hoặc gửi ra ngoài.

Migration thêm bảng `session_roster_members`, `system_audit_logs`, cột tín chỉ và trạng thái môn, cờ giữ danh sách phiên, dấu vân tay nội dung request và các cột telemetry. Thay ràng buộc đăng ký cũ bằng unique theo `student_id, course_id`, giữ ID và các giá trị cũ trong bảng. SQLite còn có unique index cho UID ở các job cấp thẻ đang xử lý. DB sai đường dẫn/quyền sẽ lỗi kết nối thay vì fallback sang DB khác.

Migration đã chạy lặp trên bản sao. Đối chiếu toàn bộ giá trị của 17 bảng ban đầu trước và sau migration, kết quả có 19 bảng, `quick_check=ok` và không có vi phạm khóa ngoại. DB vận hành chưa chạy migration trong lượt này. Khi triển khai, tạo bản sao mới nếu DB đã có thay đổi sau thời điểm sao lưu, dừng dịch vụ dùng SQLite rồi chạy `python -m app.db.init_db` từ `backend/`. Khởi động Backend cũng áp dụng migration nếu cần. Với cài đặt trống, chạy `python -m app.db.init_db --create-admin <tên-đăng-nhập>` và nhập mật khẩu qua prompt.

Các buổi cũ vẫn đọc từ cấu trúc và dữ liệu đăng ký trước đây. Snapshot chính xác được lưu từ lần mở buổi trên bản mới. Khi lần đầu điều chỉnh buổi cũ đã đóng, hệ thống lấy roster hiện có kèm sinh viên từng có bản ghi. Nếu danh sách trước đây đã thay đổi, cần đối soát với danh sách gốc của học kỳ.

## Hợp đồng API

| API | Thay đổi |
|---|---|
| `POST /auth/login`, `GET /auth/me` | Chấp nhận Admin và Giảng viên. Phiên đăng nhập sinh viên cũ bị từ chối |
| `GET/POST /administration/lecturers`, `PATCH /administration/lecturers/{id}`, `GET /administration/audit-logs` | Quản lý tài khoản giảng viên và đọc audit log, chỉ Admin |
| `/classes`, `/subjects`, `/courses`, `/students` | Phạm vi đọc theo vai trò; thêm `PUT /{id}` cho ba danh mục. Quản lý sinh viên, ảnh và đăng ký học phần dành cho Admin |
| `/sessions`, `/sessions/{id}/status`, `/sessions/{id}/roster` | Đọc và ghi theo học phần được phân công. Tạo phiên mới từ `course_id`, sinh mã khi bỏ trống; trạng thái `expired` được tính từ giờ kết thúc |
| `PATCH /sessions/{id}/roster/{student_id}` | Điều chỉnh phiên đã đóng, yêu cầu `status`, `reason` và lưu audit |
| `/attendance`, `/attendance/logs`, `/reports/…/export` | Giới hạn quyền và phạm vi. Có bộ lọc ngày/sinh viên, tải CSV mang thông tin xác thực |
| `/attendance/esp32/precheck`, `/attendance/esp32/verify`, `/attendance/esp32/verify-result/{request_id}` | UID bắt buộc; precheck trả `session_id`; verify nhận `session_id`; GET đối soát kết quả đã lưu cho chính thiết bị |
| `/devices`, `/devices/heartbeat`, `/devices/{code}/debug-captures/…`, `/reports/system-config` | Bổ sung telemetry; thiết bị phải đăng ký; cấu hình/xóa debug thuộc Admin; ảnh theo `session_id` của lần chụp |
| `/rfid/esp32/jobs/…` | Giữ trình tự `claim` → `check-card` → ghi/đọc lại → `report`; `check-card` giữ UID và `report` xác nhận đúng UID đó |
| `/attendance/my`, `/attendance/qr/validate`, `/attendance/verify`, `/data/faces/…` | Đã gỡ. Tham chiếu ảnh qua API có phân quyền |

## Kiểm chứng và điểm cần nghiệm thu

- **Backend 35/35 pass**, chạy với database và ảnh cô lập dưới đường dẫn Windows có dấu. Bộ test bao phủ quyền, RFID, kết quả trùng/replay, giữ danh sách phiên, thiết bị bận và điều chỉnh thủ công.
- Frontend build production và lint chạy được. Trong môi trường Windows này cần `npm run build -- --configLoader native`. Lint còn cảnh báo Hook và Vite cảnh báo kích thước bundle.
- **PlatformIO build thành công** với `esp32-s3-n16r8`, RAM 15,7% và Flash 16,7%. Máy nhận cổng COM8 với USB VID/PID `303A:1001`, nhưng lượt này chỉ liệt kê cổng. Chưa mở Serial, nạp firmware hoặc chạy kiểm thử vật lý. GPIO, sơ đồ dây và cấu hình camera giữ nguyên.
- Thiết bị chưa có thông tin xác thực vẫn tuân theo thiết lập tương thích `REQUIRE_DEVICE_AUTH` hiện tại. Luồng bật điều kiện bắt buộc khóa từng thiết bị cần bố trí cấp khóa và kiểm thử theo từng trạm. Bản firmware cũ còn gọi được precheck và verify qua cách resolve phiên tương thích. Tính năng pin phiên và tra cứu từ NVS cần bản firmware mới.
- Giới hạn phục hồi lúc cấp thẻ vẫn có một khoảng giữa thao tác ghi vật lý và khi lưu xác nhận hoàn tất vào NVS. Nếu mất nguồn đúng khoảng này, giữ thẻ tại trạm, đối chiếu UID và Block 4, rồi xử lý job dưới quyền Admin. Nếu hai diện thông tin từ lần ghi bị mâu thuẫn, cần kiểm tra nhật ký và thẻ thử trước khi cấp lại. Trạng thái TFT cần xác minh trực quan vì không có tín hiệu đọc lại từ màn hình hiện tại.

## Checklist trên mạch thật

1. Trên môi trường thử, mở phiên từ học phần có sinh viên và thẻ đã cấp. Kiểm tra TFT, camera, RC522, IP, RSSI, heartbeat và FSM trên Dashboard. So lại giới hạn độ nét, sáng và SFace với cấu hình đang vận hành.
2. Quét một thẻ hợp lệ đúng giờ, một thẻ đi muộn, một thẻ quét lại và nhiều người liên tiếp. So mã phiên, MSSV, trạng thái và tổng trên Dashboard/SQLite/TFT. Chú ý thời gian đọc kết quả và chờ rút thẻ.
3. Thử thẻ trắng, khóa, mất, UID không khớp, sinh viên ngoài lớp, chưa có khuôn mặt, ảnh mờ/tối, nhiều mặt, không có mặt và mặt không khớp. Các lượt thất bại không được tạo bản ghi thành công. Kiểm tra số lần chụp lại.
4. Trong lúc chụp, thử đóng phiên hoặc để hết giờ, rồi thử gán trạm cho buổi kế tiếp. Xác nhận giao dịch cũ không chạy sang buổi mới. Khi mất Wi-Fi hoặc timeout sau commit, so kết quả phục hồi theo mã yêu cầu.
5. Với thẻ thử, thực hiện cấp mới và cấp lại, thử UID trùng và đổi thẻ sau bước kiểm tra UID. Thử mất mạng/mất nguồn sau khi ghi đọc lại và trước/sau khi Backend nhận report. Kiểm tra job, UID, Block 4 và lịch sử trước khi cấp thêm thẻ.
6. Đóng phiên, xác nhận vắng mặt, điều chỉnh với lý do, kiểm tra audit và CSV. Đổi sang tài khoản giảng viên khác để kiểm tra quyền xem phiên, dữ liệu và ảnh. Kiểm tra 4 ảnh và các lần chụp trên Phân tích AI, kể cả khi ảnh cũ đã hết hạn.
