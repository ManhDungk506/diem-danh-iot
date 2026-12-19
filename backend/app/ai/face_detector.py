import os
import cv2
import numpy as np
from typing import Tuple, Optional, List
from app.core.ai_runtime import read_ai_parameters
from threading import Lock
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
        self._inference_lock = Lock()
        self.detector = cv2.FaceDetectorYN.create(
            model=self.model_path,
            config="",
            input_size=(320, 320),
            score_threshold=read_ai_parameters()["yunet_confidence"],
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
            with self._inference_lock:
                self.detector.setInputSize((w, h))
                self.detector.setScoreThreshold(read_ai_parameters()["yunet_confidence"])
                _, faces = self.detector.detect(image)
            
            if faces is None or len(faces) == 0:
                return "NO_FACE", None, "Không phát hiện thấy khuôn mặt nào trong khung hình. Vui lòng nhìn thẳng vào camera."
                
            if len(faces) > 1:
                return "MULTIPLE_FACES", faces, f"Phát hiện {len(faces)} khuôn mặt trong khung hình. Chỉ cho phép 1 người điểm danh tại 1 thời điểm."
                
            # Duy nhất 1 khuôn mặt hợp lệ
            return "SUCCESS", faces[0], None
            
        except Exception as e:
            return "DETECTION_ERROR", None, "Không thể chạy mô hình phát hiện khuôn mặt."

    @staticmethod
    def parse_face_geometry(face_row: Optional[np.ndarray]) -> dict:
        """Trích xuất bounding box và 5 facial landmarks từ vector 15 phần tử của YuNet."""
        if face_row is None:
            return {"bbox": None, "landmarks": [], "det_confidence": None}
        row = np.asarray(face_row, dtype=float).flatten()
        if row.size < 15:
            return {"bbox": None, "landmarks": [], "det_confidence": None}
        return {
            "bbox": {
                "x": round(float(row[0]), 1),
                "y": round(float(row[1]), 1),
                "width": round(float(row[2]), 1),
                "height": round(float(row[3]), 1),
            },
            "landmarks": [
                {"name": "Mắt phải", "x": round(float(row[4]), 1), "y": round(float(row[5]), 1)},
                {"name": "Mắt trái", "x": round(float(row[6]), 1), "y": round(float(row[7]), 1)},
                {"name": "Đầu mũi", "x": round(float(row[8]), 1), "y": round(float(row[9]), 1)},
                {"name": "Khóe miệng phải", "x": round(float(row[10]), 1), "y": round(float(row[11]), 1)},
                {"name": "Khóe miệng trái", "x": round(float(row[12]), 1), "y": round(float(row[13]), 1)},
            ],
            "det_confidence": round(float(row[14]), 4),
        }
