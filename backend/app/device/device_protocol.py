from pydantic import BaseModel
from typing import Optional, Dict, Any

class DeviceHeartbeat(BaseModel):
    device_code: str
    ip_address: Optional[str] = None
    firmware_version: Optional[str] = "1.0.0"
    status: str = "online"

class DeviceCommand(BaseModel):
    command: str # 'DISPLAY_TEXT', 'BEEP', 'SET_LED', 'RESET'
    parameters: Dict[str, Any]
