import os
import cv2
import numpy as np
from typing import Tuple, Optional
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
        
    def _detect_at_size(self, image: np.ndarray, long_edge: int) -> Optional[np.ndarray]:
        h, w = image.shape[:2]
        scale = long_edge / max(h, w)
        size = (max(1, round(w * scale)), max(1, round(h * scale)))
        frame = image if size == (w, h) else cv2.resize(image, size, interpolation=cv2.INTER_AREA)
        self.detector.setInputSize(size)
        _, faces = self.detector.detect(frame)
        if faces is None or len(faces) == 0:
            return None

        # SFace căn chỉnh trên ảnh gốc. Quy đổi cả khung và 5 mốc, giữ nguyên điểm tin cậy.
        faces = faces.copy()
        faces[:, 0:14:2] *= w / size[0]
        faces[:, 1:14:2] *= h / size[1]
        return faces

    def detect_faces(self, image: np.ndarray) -> Tuple[str, Optional[np.ndarray], Optional[str]]:
        """
        Phát hiện khuôn mặt trong ảnh:
        Trả về: (status_code, face_array, error_message)
        - status_code: 'SUCCESS', 'NO_FACE', 'MULTIPLE_FACES', 'DETECTION_ERROR'
        """
        try:
            # YuNet có thể bỏ sót khuôn mặt chụp gần ở độ phân giải cao.
            edge = max(image.shape[:2])
            candidates = []
            sizes = [min(edge, 1280)] + [size for size in (640, 320) if size < edge]
            multiple_message = "Ảnh có nhiều khuôn mặt. Vui lòng chỉ để một người trong khung hình."
            for size in sizes:
                faces = self._detect_at_size(image, size)
                if faces is None:
                    continue
                if len(faces) > 1:
                    return "MULTIPLE_FACES", faces, multiple_message
                candidates.append(faces[0])
                if edge <= 640:
                    break

            if not candidates:
                return "NO_FACE", None, "Không tìm thấy khuôn mặt. Vui lòng dùng ảnh chụp thẳng, đủ sáng và thấy rõ toàn bộ khuôn mặt."
            if len(candidates) == 1:
                return "SUCCESS", candidates[0], None

            # Gộp các lần phát hiện cùng một người ở nhiều tỉ lệ.
            faces = np.stack(candidates)
            keep = cv2.dnn.NMSBoxes(faces[:, :4].tolist(), faces[:, 14].tolist(), 0.0, 0.3)
            if len(keep) > 1:
                return "MULTIPLE_FACES", faces[keep], multiple_message
            return "SUCCESS", faces[keep[0]], None
            
        except Exception as e:
            return "DETECTION_ERROR", None, f"Lỗi trong quá trình phát hiện khuôn mặt: {str(e)}"
