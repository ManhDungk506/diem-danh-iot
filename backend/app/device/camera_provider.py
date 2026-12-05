import cv2
import numpy as np
from typing import Optional
from app.device.base_reader import BaseCameraProvider

class OpenCVWebcamProvider(BaseCameraProvider):
    """Bộ thu nhận frame ảnh từ webcam máy tính bằng OpenCV."""
    def __init__(self, camera_index: int = 0):
        self.camera_index = camera_index
        self.cap = None

    def capture_frame(self) -> Optional[np.ndarray]:
        if self.cap is None or not self.cap.isOpened():
            self.cap = cv2.VideoCapture(self.camera_index)
            
        ret, frame = self.cap.read()
        if not ret:
            return None
        return frame

    def release(self):
        if self.cap and self.cap.isOpened():
            self.cap.release()
