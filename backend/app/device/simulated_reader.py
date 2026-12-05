from typing import Optional
from app.device.base_reader import BaseCardReader

class SimulatedCardReader(BaseCardReader):
    """Đầu đọc mã thẻ / QR mô phỏng cho môi trường kiểm thử và API test."""
    def __init__(self, simulated_mssv: Optional[str] = None):
        self.simulated_mssv = simulated_mssv

    def set_card(self, mssv: str):
        self.simulated_mssv = mssv

    def read_code(self) -> Optional[str]:
        return self.simulated_mssv
