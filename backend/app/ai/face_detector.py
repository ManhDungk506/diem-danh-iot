import os
import cv2
import numpy as np
from typing import Tuple, Optional, List
from app.core.config import settings
from app.utils.path_utils import get_safe_model_path

class FaceDetector:
    def __init__(self, model_path: Optional[str] = None):
        if model_path is None:
            model_path = os.path.join(os.path.dirname(__file__), "models", "face_detection_yunet_2023mar.onnx")
            
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Không tìm thấy mô hình YuNet tại đường dẫn: {model_path}")
            
        # Đảm bảo đường dẫn an toàn cho OpenCV C++ trên Windows
        self.model_path = get_safe_model_path(model_path)
        
        # Khởi tạo FaceDetectorYN từ OpenCV
        self.detector = cv2.FaceDetectorYN.create(
            model=self.model_path,
            config="",
            input_size=(320, 320),
            score_threshold=settings.FACE_DETECTION_CONFIDENCE,
            nms_threshold=0.3,
            top_k=5000
        )
        
    def detect_faces(self, image: np.ndarray) -> Tuple[str, Optional[np.ndarray], Optional[str]]:
        """
        Phát hiện khuôn mặt trong ảnh:
        Trả về: (status_code, face_array, error_message)
        - status_code: 'SUCCESS', 'NO_FACE', 'MULTIPLE_FACES', 'DETECTION_ERROR'
        """
        try:
            h, w = image.shape[:2]
            self.detector.setInputSize((w, h))
            
            # Inference YuNet
            _, faces = self.detector.detect(image)
            
            if faces is None or len(faces) == 0:
                return "NO_FACE", None, "Không phát hiện thấy khuôn mặt nào trong khung hình. Vui lòng nhìn thẳng vào camera."
                
            if len(faces) > 1:
                return "MULTIPLE_FACES", faces, f"Phát hiện {len(faces)} khuôn mặt trong khung hình. Chỉ cho phép 1 người điểm danh tại 1 thời điểm."
                
            # Duy nhất 1 khuôn mặt hợp lệ
            return "SUCCESS", faces[0], None
            
        except Exception as e:
            return "DETECTION_ERROR", None, f"Lỗi trong quá trình phát hiện khuôn mặt: {str(e)}"
