import time
import cv2
import numpy as np
from typing import Dict, Any, Tuple, Optional
from app.core.config import settings
from app.core.ai_runtime import read_ai_parameters
from app.ai.image_quality import analyze_image_quality, check_image_quality, compute_face_roi_blur
from app.ai.face_detector import FaceDetector
from app.ai.face_embedder import FaceEmbedder

class FaceVerifier:
    def __init__(self, detector: Optional[FaceDetector] = None, embedder: Optional[FaceEmbedder] = None):
        self.detector = detector or FaceDetector()
        self.embedder = embedder or FaceEmbedder()
        self.parameters = read_ai_parameters()
        self.match_threshold = self.parameters["sface_threshold"]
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

    def _run_diagnostic_pass(
        self,
        query_image: np.ndarray,
        reference_embedding_json: str,
    ) -> Dict[str, Any]:
        """Chạy chẩn đoán YuNet + SFace trên ảnh không đạt chất lượng (KHÔNG dùng để chấm công)."""
        diag: Dict[str, Any] = {
            "ran": True,
            "num_faces": None,
            "det_confidence": None,
            "bbox": None,
            "landmarks": [],
            "face_blur_score": None,
            "cosine_score": None,
            "would_match_at_048": False,
            "diagnostic_result_code": None,
            "note": "Chế độ AI Diagnostic chỉ dùng để phân tích nguyên nhân, không ghi nhận điểm danh.",
            "timings_ms": {"detect_ms": None, "align_ms": None, "embed_ms": None, "match_ms": None},
            "_faces_raw": None,
            "_aligned_img": None,
        }
        try:
            t_d0 = time.perf_counter()
            det_status, face_info, _ = self.detector.detect_faces(query_image)
            diag["timings_ms"]["detect_ms"] = round((time.perf_counter() - t_d0) * 1000, 2)

            if det_status != "SUCCESS":
                diag["num_faces"] = len(face_info) if (det_status == "MULTIPLE_FACES" and face_info is not None) else 0
                diag["diagnostic_result_code"] = det_status
                if det_status == "MULTIPLE_FACES" and face_info is not None and len(face_info) > 0:
                    g0 = FaceDetector.parse_face_geometry(face_info[0])
                    diag["det_confidence"] = g0["det_confidence"]
                    diag["bbox"] = g0["bbox"]
                    diag["landmarks"] = g0["landmarks"]
                    diag["face_blur_score"] = compute_face_roi_blur(query_image, g0["bbox"])
                    diag["_faces_raw"] = face_info
                return diag

            geom = FaceDetector.parse_face_geometry(face_info)
            diag["num_faces"] = 1
            diag["det_confidence"] = geom["det_confidence"]
            diag["bbox"] = geom["bbox"]
            diag["landmarks"] = geom["landmarks"]
            diag["face_blur_score"] = compute_face_roi_blur(query_image, geom["bbox"])
            diag["_faces_raw"] = face_info

            try:
                diag["_aligned_img"] = self.embedder.align_and_crop(query_image, face_info)
            except Exception:
                diag["_aligned_img"] = None

            self.embedder.last_align_ms = None
            self.embedder.last_feature_ms = None
            t_e0 = time.perf_counter()
            q_emb = self.embedder.extract_embedding(query_image, face_info)
            r_emb = self.embedder.json_to_embedding(reference_embedding_json)
            e_ms = round((time.perf_counter() - t_e0) * 1000, 2)
            diag["timings_ms"]["align_ms"] = self.embedder.last_align_ms
            diag["timings_ms"]["embed_ms"] = (
                self.embedder.last_feature_ms if self.embedder.last_feature_ms is not None else e_ms
            )

            t_m0 = time.perf_counter()
            d_score = round(self.compute_similarity(q_emb, r_emb), 4)
            diag["timings_ms"]["match_ms"] = round((time.perf_counter() - t_m0) * 1000, 2)
            diag["cosine_score"] = d_score
            diag["would_match_at_048"] = d_score >= self.match_threshold
            if d_score >= self.match_threshold:
                diag["diagnostic_result_code"] = "MATCH"
            elif d_score >= self.uncertain_lower:
                diag["diagnostic_result_code"] = "UNCERTAIN"
            else:
                diag["diagnostic_result_code"] = "NO_MATCH"
        except Exception as exc:
            diag["diagnostic_result_code"] = "MODEL_ERROR"
            diag["note"] = f"Diagnostic gặp lỗi khi chạy mô hình: {exc}"
        return diag

    def verify(
        self,
        query_image: np.ndarray,
        reference_embedding_json: str,
        blur_threshold: float = 40.0,
        run_diagnostic_on_low_quality: bool = False,
    ) -> Dict[str, Any]:
        """
        Quy trình xác minh khuôn mặt từ ảnh webcam/ESP32 với vector tham chiếu:
        1. Kiểm tra chất lượng ảnh (độ nét, ánh sáng)
        2. Phát hiện khuôn mặt (YuNet)
        3. Căn chỉnh + Trích xuất đặc trưng (SFace)
        4. So sánh cosine similarity với vector tham chiếu
        5. Đánh giá ngưỡng: MATCH, UNCERTAIN, NO_MATCH
        """
        start_time = time.perf_counter()

        # 1. Kiểm tra chất lượng ảnh (40.0 cho webcam/đăng ký, ESP32_BLUR_THRESHOLD cho OV3660)
        t_q0 = time.perf_counter()
        quality = analyze_image_quality(query_image, blur_threshold=blur_threshold,
                                        min_brightness=self.parameters["min_brightness"],
                                        max_brightness=self.parameters["max_brightness"])
        quality_ms = round((time.perf_counter() - t_q0) * 1000, 2)
        if not quality["is_valid"]:
            diag_faces_raw = None
            diag_aligned = None
            diag_payload = None
            face_blur_score = None
            det_confidence = None
            bbox = None
            landmarks = []
            num_faces = 0

            if run_diagnostic_on_low_quality:
                diag_full = self._run_diagnostic_pass(query_image, reference_embedding_json)
                diag_faces_raw = diag_full.pop("_faces_raw", None)
                diag_aligned = diag_full.pop("_aligned_img", None)
                diag_payload = diag_full
                face_blur_score = diag_full.get("face_blur_score")
                det_confidence = diag_full.get("det_confidence")
                bbox = diag_full.get("bbox")
                landmarks = diag_full.get("landmarks") or []
                num_faces = diag_full.get("num_faces") if diag_full.get("num_faces") is not None else 0

            proc_time = (time.perf_counter() - start_time) * 1000
            return {
                "result_code": "LOW_QUALITY",
                "is_match": False,
                "score": None,
                "processing_time_ms": round(proc_time, 2),
                "failure_reason": quality["reason"],
                "quality_issue": quality["quality_issue"],
                "blur_score": quality["blur_score"],
                "face_blur_score": face_blur_score,
                "blur_threshold": blur_threshold,
                "brightness": quality["brightness"],
                "width": quality["width"],
                "height": quality["height"],
                "num_faces": num_faces,
                "det_confidence": det_confidence,
                "bbox": bbox,
                "landmarks": landmarks,
                "faces_raw": diag_faces_raw,
                "aligned_img": diag_aligned,
                "stopped_stage": "quality_check",
                "diagnostic": diag_payload,
                "step_timings_ms": {
                    "quality_ms": quality_ms,
                    "detect_ms": None,
                    "align_ms": None,
                    "embed_ms": None,
                    "match_ms": None,
                },
            }

        # 2. Phát hiện khuôn mặt
        t_d0 = time.perf_counter()
        det_status, face_info, det_err = self.detector.detect_faces(query_image)
        detect_ms = round((time.perf_counter() - t_d0) * 1000, 2)
        if det_status != "SUCCESS":
            proc_time = (time.perf_counter() - start_time) * 1000
            num_faces = len(face_info) if (det_status == "MULTIPLE_FACES" and face_info is not None) else 0
            first_geom = (
                FaceDetector.parse_face_geometry(face_info[0])
                if (det_status == "MULTIPLE_FACES" and face_info is not None and len(face_info) > 0)
                else {"bbox": None, "landmarks": [], "det_confidence": None}
            )
            face_blur = compute_face_roi_blur(query_image, first_geom["bbox"])
            return {
                "result_code": det_status,  # NO_FACE hoặc MULTIPLE_FACES
                "is_match": False,
                "score": None,
                "processing_time_ms": round(proc_time, 2),
                "failure_reason": det_err,
                "quality_issue": None,
                "blur_score": quality["blur_score"],
                "face_blur_score": face_blur,
                "blur_threshold": blur_threshold,
                "brightness": quality["brightness"],
                "width": quality["width"],
                "height": quality["height"],
                "num_faces": num_faces,
                "det_confidence": first_geom["det_confidence"],
                "bbox": first_geom["bbox"],
                "landmarks": first_geom["landmarks"],
                "faces_raw": face_info if det_status == "MULTIPLE_FACES" else None,
                "aligned_img": None,
                "stopped_stage": "face_detection",
                "diagnostic": None,
                "step_timings_ms": {
                    "quality_ms": quality_ms,
                    "detect_ms": detect_ms,
                    "align_ms": None,
                    "embed_ms": None,
                    "match_ms": None,
                },
            }

        geom = FaceDetector.parse_face_geometry(face_info)
        face_blur = compute_face_roi_blur(query_image, geom["bbox"])
        aligned_img = None
        try:
            aligned_img = self.embedder.align_and_crop(query_image, face_info)
        except Exception:
            aligned_img = None

        # 3. Trích xuất đặc trưng ảnh hiện tại (căn chỉnh 5 điểm mốc + SFace)
        self.embedder.last_align_ms = None
        self.embedder.last_feature_ms = None
        t_e0 = time.perf_counter()
        try:
            query_embedding = self.embedder.extract_embedding(query_image, face_info)
            ref_embedding = self.embedder.json_to_embedding(reference_embedding_json)
        except Exception as e:
            proc_time = (time.perf_counter() - start_time) * 1000
            return {
                "result_code": "MODEL_ERROR",
                "is_match": False,
                "score": None,
                "processing_time_ms": round(proc_time, 2),
                "failure_reason": f"Lỗi trích xuất vector đặc trưng: {str(e)}",
                "quality_issue": None,
                "blur_score": quality["blur_score"],
                "face_blur_score": face_blur,
                "blur_threshold": blur_threshold,
                "brightness": quality["brightness"],
                "width": quality["width"],
                "height": quality["height"],
                "num_faces": 1,
                "det_confidence": geom["det_confidence"],
                "bbox": geom["bbox"],
                "landmarks": geom["landmarks"],
                "faces_raw": face_info,
                "aligned_img": aligned_img,
                "stopped_stage": "embedding_extraction",
                "diagnostic": None,
                "step_timings_ms": {
                    "quality_ms": quality_ms,
                    "detect_ms": detect_ms,
                    "align_ms": self.embedder.last_align_ms,
                    "embed_ms": self.embedder.last_feature_ms,
                    "match_ms": None,
                },
            }
        total_extract_ms = round((time.perf_counter() - t_e0) * 1000, 2)
        align_ms = self.embedder.last_align_ms
        embed_ms = self.embedder.last_feature_ms if self.embedder.last_feature_ms is not None else total_extract_ms

        # 4. So sánh Cosine Similarity
        t_m0 = time.perf_counter()
        score = self.compute_similarity(query_embedding, ref_embedding)
        match_ms = round((time.perf_counter() - t_m0) * 1000, 2)
        proc_time = (time.perf_counter() - start_time) * 1000

        # 5. Phân loại theo ngưỡng đã hiệu chỉnh
        if score >= self.match_threshold:
            result_code = "MATCH"
            is_match = True
            reason = None
            stopped_stage = None
        elif score >= self.uncertain_lower:
            result_code = "UNCERTAIN"
            is_match = False
            reason = f"Độ tương đồng chưa chắc chắn ({score:.3f} nằm trong khoảng nghi vấn [{self.uncertain_lower:.2f} - {self.match_threshold:.2f}]). Vui lòng thử lại với góc nhìn thẳng hơn."
            stopped_stage = "face_matching"
        else:
            result_code = "NO_MATCH"
            is_match = False
            reason = f"Khuôn mặt không khớp với hồ sơ sinh viên (Điểm tương đồng: {score:.3f} < ngưỡng {self.match_threshold:.2f})."
            stopped_stage = "face_matching"

        return {
            "result_code": result_code,
            "is_match": is_match,
            "score": round(score, 4),
            "processing_time_ms": round(proc_time, 2),
            "failure_reason": reason,
            "quality_issue": None,
            "blur_score": quality["blur_score"],
            "face_blur_score": face_blur,
            "blur_threshold": blur_threshold,
            "brightness": quality["brightness"],
            "width": quality["width"],
            "height": quality["height"],
            "num_faces": 1,
            "det_confidence": geom["det_confidence"],
            "bbox": geom["bbox"],
            "landmarks": geom["landmarks"],
            "faces_raw": face_info,
            "aligned_img": aligned_img,
            "stopped_stage": stopped_stage,
            "diagnostic": None,
            "step_timings_ms": {
                "quality_ms": quality_ms,
                "detect_ms": detect_ms,
                "align_ms": align_ms,
                "embed_ms": embed_ms,
                "match_ms": match_ms,
            },
        }
