const ERROR_CODE_MESSAGES = {
  UNAUTHORIZED: 'Phiên đăng nhập đã hết hạn hoặc không hợp lệ. Vui lòng đăng nhập lại.',
  INVALID_TOKEN: 'Token đăng nhập không hợp lệ hoặc đã hết hạn.',
  ACCOUNT_INACTIVE: 'Tài khoản người dùng không tồn tại hoặc đã bị khóa.',
  FORBIDDEN: 'Bạn không có quyền truy cập chức năng này.',
  AUTH_UNAUTHORIZED: 'Phiên đăng nhập đã hết hạn hoặc không hợp lệ. Vui lòng đăng nhập lại.',
  AUTH_INVALID_CREDENTIALS: 'Tên đăng nhập hoặc mật khẩu không chính xác.',
  FORBIDDEN_ACTION: 'Bạn không có quyền thực hiện thao tác này.',
  VALIDATION_ERROR: 'Dữ liệu nhập không hợp lệ. Vui lòng kiểm tra lại.',
  DATABASE_CONFLICT: 'Dữ liệu bị xung đột hoặc đã tồn tại trong hệ thống.',
  DATABASE_ERROR: 'Lỗi cơ sở dữ liệu khi xử lý yêu cầu.',
  INTERNAL_SERVER_ERROR: 'Lỗi hệ thống nội bộ. Vui lòng thử lại sau.',

  STUDENT_NOT_FOUND: 'Không tìm thấy sinh viên trong hệ thống.',
  STUDENT_INACTIVE: 'Tài khoản/hồ sơ sinh viên đang bị khóa.',
  NOT_ENROLLED: 'Sinh viên không thuộc lớp học phần của buổi điểm danh này.',

  SESSION_NOT_FOUND: 'Không tìm thấy buổi điểm danh.',
  NO_ACTIVE_SESSION: 'Hiện chưa có buổi điểm danh nào đang mở.',
  MULTIPLE_ACTIVE_SESSIONS: 'Có nhiều buổi điểm danh đang mở cùng lúc. Vui lòng gán thiết bị vào đúng 1 buổi.',
  SESSION_CLOSED: 'Buổi điểm danh đã kết thúc hoặc đã đóng.',

  FACE_NOT_REGISTERED: 'Sinh viên chưa đăng ký dữ liệu khuôn mặt tham chiếu.',
  FACE_NOT_FOUND: 'Không phát hiện được khuôn mặt trong ảnh.',
  MULTIPLE_FACES: 'Phát hiện nhiều hơn một khuôn mặt. Vui lòng chỉ đứng một người trước camera.',
  LOW_QUALITY_IMAGE: 'Ảnh khuôn mặt bị mờ, quá tối hoặc quá chói.',
  NO_MATCH: 'Khuôn mặt không khớp với hồ sơ sinh viên.',
  UNCERTAIN: 'Độ tin cậy nhận diện chưa đạt ngưỡng. Vui lòng thử lại.',
  AI_ERROR: 'Mô-đun AI xử lý gặp lỗi. Vui lòng thử lại.',

  ALREADY_ATTENDED: 'Sinh viên đã điểm danh trong buổi học này.',
  RATE_LIMITED: 'Bạn đã thử sai quá nhiều lần. Vui lòng đợi trước khi thử lại.',

  DEVICE_NOT_FOUND: 'Không tìm thấy thiết bị IoT.',
  DEVICE_DISABLED: 'Thiết bị IoT đang bị vô hiệu hóa.',
  DEVICE_UNAUTHORIZED: 'Thiết bị chưa được xác thực hoặc API Key không hợp lệ.',
  DEVICE_OFFLINE: 'Thiết bị ESP32 đang ngoại tuyến. Vui lòng kiểm tra nguồn và kết nối Wi-Fi.',

  CARD_NOT_REGISTERED: 'Thẻ RFID chưa được cấp hoặc chưa liên kết với sinh viên.',
  CARD_LOCKED: 'Thẻ RFID này đang bị khóa.',
  CARD_REVOKED: 'Thẻ RFID này đã bị thu hồi hoặc báo mất.',
  CARD_UID_MISMATCH: 'UID thẻ không khớp với thẻ đang hoạt động của sinh viên.',
  CARD_ALREADY_ACTIVE: 'Sinh viên đã có thẻ RFID đang hoạt động. Hãy chọn "Cấp lại thẻ" hoặc thu hồi thẻ cũ.',
  STUDENT_ALREADY_HAS_ACTIVE_CARD: 'Sinh viên đã có thẻ RFID đang hoạt động. Hãy chọn "Cấp lại thẻ" nếu mất hoặc hỏng thẻ.',
  CARD_BELONGS_TO_OTHER: 'Thẻ trắng này đã thuộc về sinh viên khác. Không cho phép ghi đè.',
  CARD_OWNED_BY_OTHER_STUDENT: 'Thẻ RFID này đang thuộc về sinh viên khác. Không cho phép ghi đè.',
  ISSUANCE_JOB_CONFLICT: 'Thiết bị đang xử lý một yêu cầu cấp thẻ khác. Vui lòng đợi hoặc hủy lệnh cũ.',
  ISSUANCE_IN_PROGRESS: 'Thiết bị đang xử lý một yêu cầu cấp thẻ khác. Vui lòng đợi hoặc hủy lệnh cũ.',
  INVALID_DEVICE_TYPE: 'Chỉ thiết bị ESP32 phần cứng (esp32_hardware) mới hỗ trợ ghi thẻ RFID.',
  ISSUANCE_JOB_NOT_FOUND: 'Không tìm thấy yêu cầu cấp thẻ RFID.',
  ISSUANCE_JOB_EXPIRED: 'Yêu cầu cấp thẻ đã hết thời gian chờ.',
};

export function extractErrorMessage(err, fallback = 'Đã xảy ra lỗi không xác định.') {
  if (!err) return fallback;

  if (err.code === 'ECONNABORTED' || err.message?.toLowerCase().includes('timeout')) {
    return 'Hết thời gian kết nối tới máy chủ Backend. Vui lòng kiểm tra lại mạng hoặc server.';
  }
  if (!err.response) {
    return 'Không thể kết nối tới máy chủ Backend. Hãy kiểm tra dịch vụ FastAPI đã chạy chưa.';
  }

  const { status, data } = err.response;
  const detail = data?.detail;

  if (detail && typeof detail === 'object' && !Array.isArray(detail)) {
    const code = detail.error_code;
    if (code && ERROR_CODE_MESSAGES[code]) {
      return detail.message || ERROR_CODE_MESSAGES[code];
    }
    if (detail.message) return detail.message;
  }

  if (Array.isArray(detail) && detail.length > 0) {
    const first = detail[0];
    const loc = Array.isArray(first.loc) ? first.loc.slice(1).join('.') : '';
    return loc ? `Trường "${loc}": ${first.msg}` : first.msg || ERROR_CODE_MESSAGES.VALIDATION_ERROR;
  }

  if (typeof detail === 'string' && detail.trim()) {
    return ERROR_CODE_MESSAGES[detail] || detail;
  }

  if (data?.error_code && ERROR_CODE_MESSAGES[data.error_code]) {
    return data.message || ERROR_CODE_MESSAGES[data.error_code];
  }
  if (data?.message) return data.message;

  if (status === 401) return ERROR_CODE_MESSAGES.AUTH_UNAUTHORIZED;
  if (status === 403) return ERROR_CODE_MESSAGES.FORBIDDEN_ACTION;
  if (status === 404) return 'Không tìm thấy tài nguyên được yêu cầu.';
  if (status === 409) return ERROR_CODE_MESSAGES.DATABASE_CONFLICT;
  if (status === 422) return ERROR_CODE_MESSAGES.VALIDATION_ERROR;
  if (status >= 500) return ERROR_CODE_MESSAGES.INTERNAL_SERVER_ERROR;

  return fallback;
}

export function mapResultCodeMessage(resultCode, fallback = '') {
  return ERROR_CODE_MESSAGES[resultCode] || fallback || resultCode || '';
}
