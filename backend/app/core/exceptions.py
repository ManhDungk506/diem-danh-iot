from fastapi import HTTPException, status
from typing import Optional, Any

class AttendanceException(HTTPException):
    def __init__(
        self,
        status_code: int = status.HTTP_400_BAD_REQUEST,
        error_code: str = "GENERIC_ERROR",
        message: str = "Đã xảy ra lỗi trong quá trình xử lý.",
        details: Optional[Any] = None
    ):
        super().__init__(
            status_code=status_code,
            detail={
                "error_code": error_code,
                "message": message,
                "details": details or {}
            }
        )

# Các ngoại lệ nghiệp vụ cụ thể
class StudentNotFoundException(AttendanceException):
    def __init__(self, mssv: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="STUDENT_NOT_FOUND",
            message=f"Không tìm thấy sinh viên có MSSV: {mssv} trong hệ thống.",
            details={"mssv": mssv}
        )

class StudentInactiveException(AttendanceException):
    def __init__(self, mssv: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="STUDENT_INACTIVE",
            message=f"Hồ sơ sinh viên {mssv} đang bị tạm khóa hoặc không hoạt động.",
            details={"mssv": mssv}
        )

class SessionNotActiveException(AttendanceException):
    def __init__(self, session_code: str, session_status: str):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code="SESSION_NOT_ACTIVE",
            message=f"Buổi điểm danh [{session_code}] hiện không mở (trạng thái: {session_status}).",
            details={"session_code": session_code, "status": session_status}
        )

class StudentNotInClassException(AttendanceException):
    def __init__(self, mssv: str, session_code: str):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            error_code="NOT_IN_CLASS",
            message=f"Sinh viên {mssv} không thuộc danh sách lớp/học phần của buổi học {session_code}.",
            details={"mssv": mssv, "session_code": session_code}
        )

class AlreadyAttendedException(AttendanceException):
    def __init__(self, mssv: str, attended_at: str):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            error_code="ALREADY_ATTENDED",
            message=f"Sinh viên {mssv} đã được điểm danh thành công vào lúc {attended_at}.",
            details={"mssv": mssv, "attended_at": attended_at}
        )

class FaceProfileNotFoundException(AttendanceException):
    def __init__(self, mssv: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code="FACE_PROFILE_NOT_FOUND",
            message=f"Sinh viên {mssv} chưa đăng ký ảnh khuôn mặt tham chiếu.",
            details={"mssv": mssv}
        )

class VerificationLockedOutException(AttendanceException):
    def __init__(self, seconds_remaining: int):
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            error_code="RATE_LIMITED",
            message=f"Vượt quá số lần xác minh cho phép. Hệ thống tạm khóa trong {seconds_remaining} giây.",
            details={"seconds_remaining": seconds_remaining}
        )
