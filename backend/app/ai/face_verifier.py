import time
import cv2
import numpy as np
from typing import Dict, Any, Tuple, Optional
from app.core.config import settings
from app.ai.image_quality import DEFAULT_BLUR_THRESHOLD, check_image_quality
from app.ai.face_detector import FaceDetector
from app.ai.face_embedder import FaceEmbedder

class FaceVerifier:
    def __init__(self, detector: Optional[FaceDetector] = None, embedder: Optional[FaceEmbedder] = None):
        self.detector = detector or FaceDetector()
        self.embedder = embedder or FaceEmbedder()
        self.match_threshold = settings.FACE_MATCH_THRESHOLD
        self.uncertain_lower = settings.FACE_UNCERTAIN_LOWER

    def compute_similarity(self, emb1: np.ndarray, emb2: np.ndarray) -> float:
        """
        Tính điểm tương đồng Cosine Similarity giữa 2 vector đặc trưng SFace:
        Cosine Similarity = (A . B) / (||A|| * ||B||)
        Vì SFace đã chuẩn hóa L2, điểm chính là tích vô hướng dot product.
        """
        e1 = emb1.flatten()
        e2 = emb2.flatten()
        norm1 = np.linalg.norm(e1)
        norm2 = np.linalg.norm(e2)
        if norm1 == 0 or norm2 == 0:
            return 0.0
        similarity = float(np.dot(e1, e2) / (norm1 * norm2))
        return similarity

    def verify(
        self,
        query_image: np.ndarray,
        reference_embedding_json: str,
        *,
        esp32_camera: bool = False,
    ) -> Dict[str, Any]:
        """
        Quy trình xác minh khuôn mặt từ ảnh webcam hoặc ESP32 với vector tham chiếu:
        1. Kiểm tra chất lượng ảnh (độ nét, ánh sáng)
        2. Phát hiện khuôn mặt (YuNet)
        3. Trích xuất đặc trưng (SFace)
        4. So sánh cosine similarity với vector tham chiếu
        5. Đánh giá ngưỡng: MATCH, UNCERTAIN, NO_MATCH
        """
        start_time = time.perf_counter()
        
        # 1. Kiểm tra chất lượng ảnh
        blur_threshold = settings.ESP32_BLUR_THRESHOLD if esp32_camera else DEFAULT_BLUR_THRESHOLD
        match_threshold = settings.ESP32_FACE_MATCH_THRESHOLD if esp32_camera else self.match_threshold
        is_quality_ok, quality_err = check_image_quality(query_image, blur_threshold=blur_threshold)
        if not is_quality_ok:
            proc_time = (time.perf_counter() - start_time) * 1000
            return {
                "result_code": "LOW_QUALITY",
                "is_match": False,
                "score": 0.0,
                "processing_time_ms": round(proc_time, 2),
                "failure_reason": quality_err
            }
            
        # 2. Phát hiện khuôn mặt
        det_status, face_info, det_err = self.detector.detect_faces(query_image)
        if det_status != "SUCCESS":
            proc_time = (time.perf_counter() - start_time) * 1000
            return {
                "result_code": det_status, # NO_FACE hoặc MULTIPLE_FACES
                "is_match": False,
                "score": 0.0,
                "processing_time_ms": round(proc_time, 2),
                "failure_reason": det_err
            }
            
        # 3. Trích xuất đặc trưng ảnh hiện tại
        try:
            query_embedding = self.embedder.extract_embedding(query_image, face_info)
            ref_embedding = self.embedder.json_to_embedding(reference_embedding_json)
        except Exception as e:
            proc_time = (time.perf_counter() - start_time) * 1000
            return {
                "result_code": "MODEL_ERROR",
                "is_match": False,
                "score": 0.0,
                "processing_time_ms": round(proc_time, 2),
                "failure_reason": f"Lỗi trích xuất vector đặc trưng: {str(e)}"
            }
            
        # 4. So sánh Cosine Similarity
        score = self.compute_similarity(query_embedding, ref_embedding)
        proc_time = (time.perf_counter() - start_time) * 1000
        
        # 5. Phân loại theo ngưỡng đã hiệu chỉnh
        if score >= match_threshold:
            result_code = "MATCH"
            is_match = True
            reason = None
        elif score >= self.uncertain_lower:
            result_code = "UNCERTAIN"
            is_match = False
            reason = f"Độ tương đồng chưa chắc chắn ({score:.3f} nằm trong khoảng nghi vấn [{self.uncertain_lower:.2f} - {match_threshold:.2f}]). Vui lòng thử lại với góc nhìn thẳng hơn."
        else:
            result_code = "NO_MATCH"
            is_match = False
            reason = f"Khuôn mặt không khớp với hồ sơ sinh viên (Điểm tương đồng: {score:.3f} < ngưỡng {match_threshold:.2f})."
            
        return {
            "result_code": result_code,
            "is_match": is_match,
            "score": round(score, 4),
            "processing_time_ms": round(proc_time, 2),
            "failure_reason": reason
        }
