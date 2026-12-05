from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List

from app.db.database import get_db
from app.models.user import User
from app.schemas.device import DeviceCreate, DeviceAssignSessionRequest, DeviceResponse
from app.services.device_service import DeviceService
from app.device.device_protocol import DeviceHeartbeat
from app.api.deps import get_current_user

router = APIRouter(prefix="/devices", tags=["Devices"])


@router.get("", response_model=List[DeviceResponse])
def get_devices(db: Session = Depends(get_db)):
    """Danh sách các thiết bị IoT / trạm webcam đã đăng ký kèm buổi học đang gán."""
    service = DeviceService(db)
    return service.get_devices()


@router.post("", response_model=DeviceResponse)
def create_device(
    dev_in: DeviceCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Đăng ký mới một thiết bị IoT điểm danh."""
    service = DeviceService(db)
    return service.create_device(dev_in)


@router.patch("/{device_id}/session", response_model=DeviceResponse)
def assign_device_session(
    device_id: int,
    payload: DeviceAssignSessionRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Gắn cứng hoặc gỡ buổi học đang mở cho thiết bị IoT (ESP32-S3)."""
    service = DeviceService(db)
    return service.assign_session(device_id, payload.session_id)


@router.post("/heartbeat")
def device_heartbeat(hb: DeviceHeartbeat, db: Session = Depends(get_db)):
    """Nhận tín hiệu nhịp tim định kỳ từ ESP32 hoặc trạm máy tính."""
    service = DeviceService(db)
    dev = service.heartbeat(hb.device_code)
    return {"status": "ok", "device_code": dev.device_code, "server_time": dev.last_seen_at}
