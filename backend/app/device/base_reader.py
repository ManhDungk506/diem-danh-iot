from abc import ABC, abstractmethod
from typing import Optional, Any

class BaseCardReader(ABC):
    """Giao diện trừu tượng cho đầu đọc thẻ / QR."""
    
    @abstractmethod
    def read_code(self) -> Optional[str]:
        """Đọc chuỗi MSSV từ mã thẻ hoặc QR code."""
        pass

class BaseCameraProvider(ABC):
    """Giao diện trừu tượng cho nguồn cung cấp ảnh (Laptop Webcam / ESP32-CAM)."""
    
    @abstractmethod
    def capture_frame(self) -> Optional[Any]:
        """Chụp 1 khung hình từ camera."""
        pass

class BaseDeviceIndicator(ABC):
    """Giao diện trừu tượng điều khiển LCD, LED và Buzzer."""
    
    @abstractmethod
    def show_status(self, mssv: str, status: str, message: str, is_success: bool):
        """Hiển thị trạng thái lên LCD và phát tín hiệu LED / Buzzer."""
        pass
