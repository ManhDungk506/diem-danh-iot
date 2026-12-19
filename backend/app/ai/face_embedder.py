import os
import json
import time
import cv2
import numpy as np
from typing import Optional, List
from app.utils.path_utils import get_safe_model_path

class FaceEmbedder:
    def __init__(self, model_path: Optional[str] = None):
        if model_path is None:
            model_path = os.path.join(os.path.dirname(__file__), "models", "face_recognition_sface_2021dec.onnx")
            
        if not os.path.exists(model_path):
            raise FileNotFoundError(f"Không tìm thấy mô hình SFace tại đường dẫn: {model_path}")
            
        # Đảm bảo đường dẫn an toàn cho OpenCV C++ trên Windows
        self.model_path = get_safe_model_path(model_path)
        
        self.recognizer = cv2.FaceRecognizerSF.create(
            model=self.model_path,
            config=""
        )
        self.last_align_ms: Optional[float] = None
        self.last_feature_ms: Optional[float] = None
        
    def align_and_crop(self, image: np.ndarray, face_info: np.ndarray) -> np.ndarray:
        """Căn chỉnh (align) và cắt khuôn mặt chuẩn theo 5 điểm mốc (landmarks)."""
        aligned_face = self.recognizer.alignCrop(image, face_info)
        return aligned_face

    def extract_embedding(self, image: np.ndarray, face_info: np.ndarray) -> np.ndarray:
        """
        Trích xuất vector đặc trưng 128 chiều (feature embedding) từ khuôn mặt đã căn chỉnh.
        Trả về vector numpy float32 chuẩn hóa L2.
        """
        t0 = time.perf_counter()
        aligned_face = self.align_and_crop(image, face_info)
        t1 = time.perf_counter()
        embedding = self.recognizer.feature(aligned_face)
        t2 = time.perf_counter()
        self.last_align_ms = round((t1 - t0) * 1000, 2)
        self.last_feature_ms = round((t2 - t1) * 1000, 2)
        return embedding

    @staticmethod
    def embedding_to_json(embedding: np.ndarray) -> str:
        """Chuyển đổi vector đặc trưng thành chuỗi JSON để lưu database."""
        if isinstance(embedding, np.ndarray):
            emb_list = embedding.flatten().tolist()
        else:
            emb_list = list(embedding)
        return json.dumps(emb_list)

    @staticmethod
    def json_to_embedding(json_str: str) -> np.ndarray:
        """Chuyển đổi chuỗi JSON từ database thành vector numpy float32."""
        emb_list = json.loads(json_str)
        return np.array(emb_list, dtype=np.float32).reshape(1, -1)
