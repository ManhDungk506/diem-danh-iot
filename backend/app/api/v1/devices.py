from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from typing import List

from app.db.database import get_db
from app.models.device import Device
from app.schemas.device import DeviceCreate, DeviceResponse
from app.services.device_service import DeviceService
from app.device.device_protocol import DeviceHeartbeat

router = APIRouter(prefix="/devices", tags=["Devices"])

@router.get("", response_model=List[DeviceResponse])
def get_devices(db: Session = Depends(get_db)):
    """Danh sách các thiết bị IoT / trạm webcam đã đăng ký."""
    service = DeviceService(db)
    return service.get_devices()

@router.post("", response_model=DeviceResponse)
def create_device(dev_in: DeviceCreate, db: Session = Depends(get_db)):
    """Đăng ký mới một thiết bị IoT điểm danh."""
    service = DeviceService(db)
    return service.create_device(dev_in)

@router.post("/heartbeat")
def device_heartbeat(hb: DeviceHeartbeat, db: Session = Depends(get_db)):
    """Nhận tín hiệu nhịp tim (heartbeat) định kỳ từ ESP32 hoặc trạm máy tính."""
    service = DeviceService(db)
    dev = service.heartbeat(hb.device_code)
    return {"status": "ok", "device_code": dev.device_code, "server_time": dev.last_seen_at}
