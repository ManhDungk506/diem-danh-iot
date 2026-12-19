from typing import Optional
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import (
    DeviceDisabledException,
    DeviceNotFoundException,
    DeviceUnauthorizedException,
)
from app.core.security import decode_access_token, verify_device_key
from app.db.database import get_db
from app.models.device import Device
from app.models.user import User

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/v1/auth/login", auto_error=False)


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "UNAUTHORIZED",
                "message": "Yêu cầu đăng nhập và truyền Access Token hợp lệ.",
                "details": {},
            },
        )

    payload = decode_access_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "INVALID_TOKEN",
                "message": "Token không hợp lệ hoặc đã hết hạn.",
                "details": {},
            },
        )

    username = payload.get("sub")
    user = db.query(User).filter(User.username == username).first()
    if not user or not user.is_active or user.role not in {"admin", "lecturer"}:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error_code": "ACCOUNT_INACTIVE",
                "message": "Tài khoản người dùng không tồn tại hoặc đã bị khóa.",
                "details": {},
            },
        )
    return user


def require_roles(*allowed_roles: str):
    def _dependency(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail={
                    "error_code": "FORBIDDEN",
                    "message": "Bạn không có quyền truy cập chức năng này.",
                    "details": {"required_roles": list(allowed_roles), "user_role": current_user.role},
                },
            )
        return current_user

    return _dependency


require_admin = require_roles("admin")
require_staff = require_roles("admin", "lecturer")


def verify_device_access(
    db: Session,
    device_code: Optional[str],
    x_device_key: Optional[str] = None,
    require_registered: Optional[bool] = None,
) -> Optional[Device]:
    """
    Xác thực thiết bị ESP32 / IoT:
    - Chặn thiết bị bị vô hiệu hóa (`disabled` -> 403).
    - Nếu thiết bị có `device_secret_hash` hoặc `REQUIRE_DEVICE_AUTH=True`, kiểm tra `X-Device-Key` (401).
    - Nếu `require_registered=True` và không tìm thấy `device_code`, trả 404.
    """
    enforce_registered = settings.REQUIRE_DEVICE_AUTH if require_registered is None else require_registered
    if not device_code:
        if enforce_registered:
            raise DeviceNotFoundException("")
        return None

    device = db.query(Device).filter(Device.device_code == device_code.strip()).first()
    if not device:
        if enforce_registered:
            raise DeviceNotFoundException(device_code)
        return None

    if device.status == "disabled":
        raise DeviceDisabledException(device.device_code)

    if device.device_secret_hash:
        if not verify_device_key(x_device_key or "", device.device_secret_hash):
            raise DeviceUnauthorizedException(device.device_code)
    elif settings.REQUIRE_DEVICE_AUTH:
        raise DeviceUnauthorizedException(device.device_code)

    return device


def assigned_courses(db, actor):
    from app.models.course import Course
    return db.query(Course.id).filter(Course.lecturer_id == actor.id)


def assigned_students(db, actor):
    from app.models.enrollment import Enrollment
    return db.query(Enrollment.student_id).filter(Enrollment.course_id.in_(assigned_courses(db, actor)))


def scoped_sessions(query, actor):
    from app.models.attendance_session import AttendanceSession
    from app.models.course import Course
    if actor.role == "admin":
        return query
    return query.filter(
        (AttendanceSession.course_id.in_(query.session.query(Course.id).filter(Course.lecturer_id == actor.id)))
        | ((AttendanceSession.course_id.is_(None)) & (AttendanceSession.lecturer_id == actor.id))
    )


def check_session_access(db, actor, session_id):
    from app.models.attendance_session import AttendanceSession
    if not scoped_sessions(db.query(AttendanceSession.id), actor).filter(AttendanceSession.id == session_id).first():
        raise HTTPException(404, detail="Không tìm thấy buổi học trong phạm vi được giao.")


def check_student_access(db, actor, student_id):
    from app.models.enrollment import Enrollment
    if actor.role == "lecturer" and not assigned_students(db, actor).filter(Enrollment.student_id == student_id).first():
        raise HTTPException(404, detail="Không tìm thấy sinh viên trong học phần được giao.")
