import json
import os
import re
from typing import List, Optional
from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.api.deps import check_session_access, require_admin, require_staff, scoped_sessions, verify_device_access
from app.api.v1.administration import audit
from app.models.attendance_session import AttendanceSession
from app.core.config import settings
from app.db.database import get_db
from app.device.device_protocol import DeviceHeartbeat
from app.models.user import User
from app.schemas.device import (
    DeviceActivityLogResponse,
    DeviceApiKeyResponse,
    DeviceAssignSessionRequest,
    DeviceCreate,
    DeviceEventCreate,
    DeviceResponse,
)
from app.services.debug_capture_service import DebugCaptureService
from app.services.device_service import DeviceService

router = APIRouter(prefix="/devices", tags=["Devices"])


def check_capture_access(db, user, meta):
    if user.role == "lecturer":
        if not meta or not meta.get("session_id"):
            raise HTTPException(404, detail="Không tìm thấy ảnh trong phạm vi được giao.")
        check_session_access(db, user, meta["session_id"])


class DeviceStatusUpdateRequest(BaseModel):
    status: str  # online, offline, disabled


@router.get("", response_model=List[DeviceResponse])
def get_devices(
    hardware_only: bool = Query(False, description="Chỉ lọc thiết bị phần cứng ESP32 thật"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Danh sách các thiết bị IoT đã đăng ký kèm buổi học đang gán."""
    devices = DeviceService(db).get_devices(hardware_only=hardware_only)
    if current_user.role == "admin":
        return devices
    sessions = scoped_sessions(db.query(AttendanceSession.id), current_user)
    ids = {session_id for session_id, in sessions}
    return [device for device in devices if device["current_session_id"] is None or device["current_session_id"] in ids]


@router.post("", response_model=DeviceResponse)
def create_device(
    dev_in: DeviceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Đăng ký mới một thiết bị IoT điểm danh (Admin)."""
    return DeviceService(db).create_device(dev_in)


@router.patch("/{device_id}/session", response_model=DeviceResponse)
def assign_device_session(
    device_id: int,
    payload: DeviceAssignSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Gắn cứng hoặc gỡ buổi học đang mở cho thiết bị IoT (ESP32-S3)."""
    return DeviceService(db).assign_session(device_id, payload.session_id, actor_user=current_user)


@router.patch("/{device_id}/status", response_model=DeviceResponse)
def update_device_status(
    device_id: int,
    payload: DeviceStatusUpdateRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Bật/tắt hoặc vô hiệu hóa thiết bị IoT (Admin)."""
    return DeviceService(db).set_device_status(device_id, payload.status)


@router.post("/{device_id}/api-key", response_model=DeviceApiKeyResponse)
def rotate_device_api_key(
    device_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Cấp hoặc đổi khóa xác thực X-Device-Key cho thiết bị ESP32 (Admin)."""
    return DeviceService(db).generate_api_key(device_id, performed_by=current_user)


@router.post("/heartbeat")
def device_heartbeat(
    hb: DeviceHeartbeat,
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """Nhận tín hiệu nhịp tim định kỳ từ ESP32 hoặc trạm máy tính."""
    dev = DeviceService(db).heartbeat(hb.device_code, hb=hb, x_device_key=x_device_key)
    return {"status": "ok", "device_code": dev.device_code, "server_time": dev.last_seen_at}


@router.post("/events")
def report_device_event(
    payload: DeviceEventCreate,
    x_device_key: Optional[str] = Header(None, alias="X-Device-Key"),
    db: Session = Depends(get_db),
):
    """Thiết bị ESP32 báo cáo sự kiện hoạt động hoặc lỗi phần cứng (RC522/OV3660/SPI/Wi-Fi)."""
    dev = verify_device_access(db, payload.device_code, x_device_key, require_registered=True)
    entry = DeviceService(db).log_activity(
        device_code=payload.device_code,
        event_type=payload.event_type,
        severity=payload.severity,
        message=payload.message,
        metadata=payload.metadata,
        device_id=dev.id if dev else None,
    )
    return {"status": "ok", "log_id": entry.id}


@router.get("/logs", response_model=List[DeviceActivityLogResponse])
def get_device_logs(
    device_code: Optional[str] = None,
    severity: Optional[str] = None,
    limit: int = Query(100, ge=1, le=500),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Tra cứu nhật ký hoạt động và lỗi thiết bị IoT."""
    return DeviceService(db).get_logs(device_code=device_code, severity=severity, limit=limit)


class DebugCaptureConfigUpdate(BaseModel):
    enabled: Optional[bool] = None
    retention_hours: Optional[int] = None
    max_captures: Optional[int] = None
    esp32_blur_threshold: Optional[float] = None
    ai_diagnostic_mode: Optional[bool] = None


@router.get("/debug-config")
def get_debug_capture_config(
    current_user: User = Depends(require_staff),
):
    """Lấy cấu hình bật/tắt, ngưỡng độ nét OV3660, chế độ AI Diagnostic và giới hạn lưu ảnh debug."""
    return DebugCaptureService().get_config()


@router.patch("/debug-config")
def update_debug_capture_config(
    payload: DebugCaptureConfigUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Cập nhật chế độ lưu ảnh debug, ngưỡng độ nét OV3660 và AI Diagnostic."""
    service = DebugCaptureService()
    before = service.get_config()
    after = service.update_config(
        enabled=payload.enabled,
        retention_hours=payload.retention_hours,
        max_captures=payload.max_captures,
        esp32_blur_threshold=payload.esp32_blur_threshold,
        ai_diagnostic_mode=payload.ai_diagnostic_mode,
    )
    audit(db, current_user, "debug_configuration_changed", None, {"before": before, "after": after})
    db.commit()
    return after


@router.get("/{device_code}/debug-captures")
def list_device_debug_captures(
    device_code: str,
    transaction_id: Optional[str] = None,
    limit: int = Query(30, ge=1, le=100),
    current_user: User = Depends(require_admin),
):
    """Danh sách các lần chụp debug gần đây (hỗ trợ xem đủ 1/3, 2/3, 3/3 theo transaction_id)."""
    svc = DebugCaptureService()
    return {
        "device_code": device_code,
        "debug_config": svc.get_config(),
        "captures": svc.list_captures(device_code, transaction_id=transaction_id, limit=limit),
    }


@router.get("/{device_code}/debug-captures/{capture_id}")
def get_device_debug_capture_detail(
    device_code: str,
    capture_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Chi tiết thông số AI và trạng thái pipeline 8 bước của một lần chụp."""
    meta = DebugCaptureService().get_capture_meta(device_code, capture_id)
    if not meta:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh chụp debug này (hoặc đã quá hạn lưu).")
    check_capture_access(db, current_user, meta)
    return meta


@router.get("/{device_code}/debug-captures/{capture_id}/image")
def get_device_debug_capture_image(
    device_code: str,
    capture_id: str,
    kind: str = Query("original", pattern="^(original|annotated|aligned)$"),
    db: Session = Depends(get_db),
    current_user: User = Depends(require_staff),
):
    """Tải ảnh JPEG gốc OV3660, ảnh Bounding Box YuNet hoặc ảnh khuôn mặt đã căn chỉnh."""
    svc = DebugCaptureService()
    check_capture_access(db, current_user, svc.get_capture_meta(device_code, capture_id))
    img_path = svc.get_capture_image_path(device_code, capture_id, kind=kind)
    if not img_path:
        raise HTTPException(status_code=404, detail="Không tìm thấy ảnh phân tích tương ứng.")
    return FileResponse(img_path, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@router.get("/{device_code}/debug-image/meta")
def get_debug_image_meta(
    device_code: str,
    current_user: User = Depends(require_admin),
):
    """Xem thông số ảnh JPEG gần nhất và các lần chụp 1/3..3/3 trong giao dịch mới nhất từ ESP32-S3."""
    return DebugCaptureService().get_latest_summary(device_code)


@router.get("/{device_code}/debug-image")
def get_debug_image(
    device_code: str,
    kind: str = Query("original", pattern="^(original|annotated|aligned)$"),
    current_user: User = Depends(require_admin),
):
    """Tải ảnh JPEG thực tế gần nhất do ESP32-S3 gửi lên để kiểm tra độ nét/hướng ảnh (Admin/Giảng viên)."""
    svc = DebugCaptureService()
    captures = svc.list_captures(device_code, limit=1)
    if not captures:
        raise HTTPException(status_code=404, detail="Chưa có ảnh camera tạm nào từ thiết bị này.")
    img_path = svc.get_capture_image_path(device_code, captures[0]["capture_id"], kind=kind)
    if not img_path:
        raise HTTPException(status_code=404, detail="Chưa có ảnh camera tạm nào từ thiết bị này.")
    return FileResponse(
        img_path,
        media_type="image/jpeg",
        headers={"Cache-Control": "no-store"},
    )


@router.delete("/{device_code}/debug-image")
def delete_debug_image(
    device_code: str,
    capture_id: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    """Xóa ảnh camera debug tạm của thiết bị (toàn bộ hoặc theo capture_id)."""
    removed = DebugCaptureService().delete_captures(device_code, capture_id=capture_id)
    audit(db, current_user, "debug_images_deleted", None, {"device_code": device_code, "capture_id": capture_id, "removed": removed})
    db.commit()
    return {"status": "deleted", "device_code": device_code, "removed_files": removed}
