import json
from pathlib import Path
from uuid import uuid4
from app.core.ai_runtime import read_ai_parameters
import os
import re
import time
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple
import cv2
import numpy as np

from app.core.config import settings

PIPELINE_STAGE_ORDER = [
    ("receive_jpeg", "Nhận JPEG"),
    ("decode_image", "Giải mã ảnh"),
    ("quality_check", "Kiểm tra chất lượng"),
    ("face_detection", "YuNet phát hiện khuôn mặt"),
    ("face_alignment", "Căn chỉnh khuôn mặt"),
    ("embedding_extraction", "SFace trích xuất embedding"),
    ("face_matching", "So khớp vector"),
    ("attendance_decision", "Kết quả điểm danh"),
]

DEFAULT_RETENTION_HOURS = 24
DEFAULT_MAX_CAPTURES = 30


def build_remediation_hint(result_code: Optional[str], quality_issue: Optional[str] = None) -> str:
    if result_code == "LOW_QUALITY":
        if quality_issue == "BLUR":
            return "Ảnh bị mờ hoặc rung nhòe: giữ cố định camera OV3660, đứng yên 1-2 giây khi đếm ngược và tránh rung tay."
        if quality_issue == "TOO_DARK":
            return "Ảnh quá tối: bật thêm đèn hoặc hướng khu vực điểm danh về phía có ánh sáng đều."
        if quality_issue == "TOO_BRIGHT":
            return "Ảnh bị chói/lóa sáng: tránh đèn chiếu thẳng vào mặt hoặc quay lưng lại cửa sổ nắng gắt."
        if quality_issue == "TOO_SMALL":
            return "Kích thước ảnh dưới 120x120: kiểm tra lại cấu hình khung hình VGA (640x480) trên OV3660."
        return "Kiểm tra ánh sáng và độ ổn định của camera OV3660."
    if result_code == "INVALID_IMAGE":
        return "Không giải mã được JPEG từ ESP32-S3: kiểm tra bộ nhớ PSRAM, chất lượng đường truyền Wi-Fi hoặc frame hỏng."
    if result_code == "NO_FACE":
        return "Không phát hiện khuôn mặt: đứng cách camera 30-55cm, nhìn thẳng vào ống kính, không đội mũ/che mặt."
    if result_code == "MULTIPLE_FACES":
        return "Có nhiều khuôn mặt trong khung hình: chỉ từng sinh viên đứng trước ống kính khi điểm danh."
    if result_code == "UNCERTAIN":
        return "Độ tương đồng ở vùng nghi vấn (0.38 - 0.48): nhìn thẳng, đủ sáng, hoặc bổ sung thêm góc chụp tham chiếu cho sinh viên."
    if result_code == "NO_MATCH":
        return "Khuôn mặt không khớp hồ sơ đã đăng ký: kiểm tra lại sinh viên có quẹt đúng thẻ của mình không, hoặc cập nhật ảnh tham chiếu rõ hơn."
    if result_code == "ALREADY_ATTENDED":
        return "Sinh viên đã điểm danh thành công trong buổi học này trước đó."
    if result_code == "SESSION_CLOSED":
        return "Buổi học đã đóng hoặc hết giờ. Giảng viên cần mở buổi điểm danh hợp lệ và gán đúng thiết bị ESP32."
    if result_code == "MATCH":
        return "Xác minh khuôn mặt thành công, bản ghi điểm danh đã được lưu an toàn."
    return "Kiểm tra nhật ký chi tiết và ảnh chụp để xác định nguyên nhân."


def build_pipeline_steps(
    *,
    jpeg_bytes: int,
    width: int,
    height: int,
    decode_ok: bool,
    blur_score: Optional[float],
    face_blur_score: Optional[float] = None,
    blur_threshold: float = 40.0,
    brightness: Optional[float],
    num_faces: Optional[int],
    det_confidence: Optional[float],
    score: Optional[float],
    result_code: str,
    quality_issue: Optional[str],
    stopped_stage: Optional[str],
    failure_reason: Optional[str],
    step_timings_ms: Optional[Dict[str, Optional[float]]],
    attendance_saved: bool = False,
    diagnostic: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Sinh danh sách 8 bước pipeline trực quan với trạng thái:
    - 'success': hoàn thành
    - 'failed': dừng/thất bại tại bước này
    - 'pending': 'Chưa thực hiện' (không gán giá trị giả)
    """
    timings = step_timings_ms or {}
    stage_idx = {key: idx for idx, (key, _) in enumerate(PIPELINE_STAGE_ORDER)}

    resolved_stop = stopped_stage
    if not resolved_stop:
        if not decode_ok or result_code == "INVALID_IMAGE":
            resolved_stop = "decode_image"
        elif result_code == "LOW_QUALITY":
            resolved_stop = "quality_check"
        elif result_code in ("NO_FACE", "MULTIPLE_FACES", "DETECTION_ERROR"):
            resolved_stop = "face_detection"
        elif result_code == "MODEL_ERROR":
            resolved_stop = "embedding_extraction"
        elif result_code in ("NO_MATCH", "UNCERTAIN"):
            resolved_stop = "face_matching"
        elif result_code in ("ALREADY_ATTENDED", "SESSION_CLOSED", "RATE_LIMITED", "NOT_IN_CLASS", "STUDENT_INACTIVE"):
            resolved_stop = "attendance_decision"

    stop_pos = stage_idx.get(resolved_stop, len(PIPELINE_STAGE_ORDER))

    def _status_for(pos: int, ok_override: Optional[bool] = None) -> str:
        if pos < stop_pos:
            return "success"
        if pos == stop_pos:
            if ok_override is True:
                return "success"
            return "failed"
        return "pending"

    steps: List[Dict[str, Any]] = []
    diag_ran = bool(diagnostic and diagnostic.get("ran"))
    diag_timings = (diagnostic or {}).get("timings_ms") or {}

    # 1. Nhận JPEG
    s1_ok = jpeg_bytes > 0
    steps.append({
        "key": "receive_jpeg",
        "label": "Nhận JPEG",
        "status": "success" if s1_ok else "failed",
        "duration_ms": timings.get("receive_ms"),
        "detail": f"{jpeg_bytes:,} bytes" if s1_ok else "Không nhận được dữ liệu JPEG",
    })

    # 2. Giải mã ảnh
    s2_status = "failed" if resolved_stop == "decode_image" else ("success" if decode_ok else "pending")
    steps.append({
        "key": "decode_image",
        "label": "Giải mã ảnh",
        "status": s2_status,
        "duration_ms": timings.get("decode_ms"),
        "detail": f"{width}x{height} px" if decode_ok else (failure_reason or "Lỗi giải mã JPEG"),
    })

    # 3. Kiểm tra chất lượng
    p3 = stage_idx["quality_check"]
    s3_status = _status_for(p3)
    face_blur_txt = f" | Mặt {face_blur_score:.1f}" if face_blur_score is not None else ""
    steps.append({
        "key": "quality_check",
        "label": "Kiểm tra chất lượng",
        "status": s3_status,
        "duration_ms": timings.get("quality_ms"),
        "detail": (
            f"Toàn ảnh {blur_score:.1f}{face_blur_txt} (>={blur_threshold:g}) | Sáng {brightness:.1f} (35-235)"
            if (s3_status != "pending" and blur_score is not None and brightness is not None)
            else ("Chưa thực hiện" if s3_status == "pending" else (failure_reason or "Ảnh chưa đạt chất lượng"))
        ),
    })

    # 4. YuNet phát hiện khuôn mặt
    p4 = stage_idx["face_detection"]
    s4_status = _status_for(p4)
    if s4_status == "pending" and diag_ran:
        d_faces = diagnostic.get("num_faces")
        d_conf = diagnostic.get("det_confidence")
        d4 = (
            f"[Diagnostic] {d_faces} mặt (conf {d_conf:.4f})"
            if (d_faces == 1 and d_conf is not None)
            else f"[Diagnostic] {d_faces or 0} khuôn mặt"
        )
        t4 = diag_timings.get("detect_ms")
    elif s4_status == "pending":
        d4 = "Chưa thực hiện"
        t4 = timings.get("detect_ms")
    elif num_faces == 1 and det_confidence is not None:
        d4 = f"1 khuôn mặt (conf {det_confidence:.4f})"
        t4 = timings.get("detect_ms")
    elif num_faces and num_faces > 1:
        d4 = f"Phát hiện {num_faces} khuôn mặt (chỉ cho phép 1)"
        t4 = timings.get("detect_ms")
    else:
        d4 = "0 khuôn mặt phát hiện"
        t4 = timings.get("detect_ms")
    steps.append({
        "key": "face_detection",
        "label": "YuNet phát hiện mặt",
        "status": s4_status,
        "duration_ms": t4,
        "detail": d4,
    })

    # 5. Căn chỉnh khuôn mặt
    p5 = stage_idx["face_alignment"]
    s5_status = _status_for(p5)
    if s5_status == "pending" and diag_ran and diagnostic.get("num_faces") == 1:
        d5 = "[Diagnostic] Đã căn chỉnh 112x112"
        t5 = diag_timings.get("align_ms")
    elif s5_status == "success":
        d5 = "5 điểm mốc chuẩn SFace 112x112"
        t5 = timings.get("align_ms")
    elif s5_status == "pending":
        d5 = "Chưa thực hiện"
        t5 = timings.get("align_ms")
    else:
        d5 = "Lỗi căn chỉnh"
        t5 = timings.get("align_ms")
    steps.append({
        "key": "face_alignment",
        "label": "Căn chỉnh khuôn mặt",
        "status": s5_status,
        "duration_ms": t5,
        "detail": d5,
    })

    # 6. SFace trích xuất embedding
    p6 = stage_idx["embedding_extraction"]
    s6_status = _status_for(p6)
    if s6_status == "pending" and diag_ran and diagnostic.get("cosine_score") is not None:
        d6 = "[Diagnostic] Vector 128 chiều L2"
        t6 = diag_timings.get("embed_ms")
    elif s6_status == "success":
        d6 = "Vector 128 chiều L2"
        t6 = timings.get("embed_ms")
    elif s6_status == "pending":
        d6 = "Chưa thực hiện"
        t6 = timings.get("embed_ms")
    else:
        d6 = failure_reason or "Lỗi mô hình SFace"
        t6 = timings.get("embed_ms")
    steps.append({
        "key": "embedding_extraction",
        "label": "SFace trích xuất vector",
        "status": s6_status,
        "duration_ms": t6,
        "detail": d6,
    })

    # 7. So khớp
    p7 = stage_idx["face_matching"]
    s7_status = _status_for(p7)
    if s7_status == "pending" and diag_ran and diagnostic.get("cosine_score") is not None:
        d7 = f"[Diagnostic] Cosine {diagnostic['cosine_score']:.4f} / {read_ai_parameters()['sface_threshold']:.2f} ({diagnostic.get('diagnostic_result_code')})"
        t7 = diag_timings.get("match_ms")
    elif s7_status == "pending":
        d7 = "Chưa thực hiện"
        t7 = timings.get("match_ms")
    elif score is not None:
        d7 = f"Cosine {score:.4f} / ngưỡng {read_ai_parameters()['sface_threshold']:.2f}"
        t7 = timings.get("match_ms")
    else:
        d7 = "Chưa thực hiện"
        t7 = timings.get("match_ms")
    steps.append({
        "key": "face_matching",
        "label": "So khớp vector",
        "status": s7_status,
        "duration_ms": t7,
        "detail": d7,
    })

    # 8. Kết quả điểm danh
    p8 = stage_idx["attendance_decision"]
    if resolved_stop is None and attendance_saved:
        s8_status = "success"
        d8 = f"Ghi nhận thành công ({result_code})"
    elif resolved_stop == "attendance_decision":
        s8_status = "failed"
        d8 = failure_reason or result_code
    elif stop_pos < p8:
        s8_status = "pending"
        d8 = "Không ghi nhận điểm danh (dừng ở bước kiểm tra)"
    else:
        s8_status = "success" if attendance_saved else "failed"
        d8 = failure_reason or result_code
    steps.append({
        "key": "attendance_decision",
        "label": "Kết quả điểm danh",
        "status": s8_status,
        "duration_ms": timings.get("decision_ms"),
        "detail": d8,
    })

    return steps


class DebugCaptureService:
    """Quản lý ảnh debug camera OV3660, bounding box YuNet, cấu hình bật/tắt và dọn rác tự động 24h."""

    def __init__(self, base_dir: Optional[str] = None):
        self.base_dir = base_dir or settings.DEBUG_CAPTURE_DIR

    def _safe_device(self, device_code: str) -> str:
        return re.sub(r"[^A-Za-z0-9_-]", "_", device_code or "DEV_ESP32_S3")

    def _config_path(self) -> str:
        return os.path.join(self.base_dir, "_debug_config.json")

    def get_config(self) -> Dict[str, Any]:
        cfg = {
            **read_ai_parameters(),
            "enabled": bool(settings.DEBUG_ESP32_CAPTURE),
            "retention_hours": DEFAULT_RETENTION_HOURS,
            "max_captures": DEFAULT_MAX_CAPTURES,
            "esp32_blur_threshold": float(settings.ESP32_BLUR_THRESHOLD),
            "ai_diagnostic_mode": bool(settings.AI_DIAGNOSTIC_MODE),
        }
        path = self._config_path()
        if os.path.isfile(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    loaded = json.load(f)
                if "enabled" in loaded:
                    cfg["enabled"] = bool(loaded["enabled"])
                if "retention_hours" in loaded:
                    cfg["retention_hours"] = max(1, min(72, int(loaded["retention_hours"])))
                if "max_captures" in loaded:
                    cfg["max_captures"] = max(3, min(100, int(loaded["max_captures"])))
                if "esp32_blur_threshold" in loaded:
                    cfg["esp32_blur_threshold"] = round(max(5.0, min(60.0, float(loaded["esp32_blur_threshold"]))), 1)
                if "ai_diagnostic_mode" in loaded:
                    cfg["ai_diagnostic_mode"] = bool(loaded["ai_diagnostic_mode"])
            except Exception:
                pass
        return cfg

    def update_config(
        self,
        enabled: Optional[bool] = None,
        retention_hours: Optional[int] = None,
        max_captures: Optional[int] = None,
        esp32_blur_threshold: Optional[float] = None,
        ai_diagnostic_mode: Optional[bool] = None,
        ai_parameters: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        cfg = self.get_config()
        if enabled is not None:
            cfg["enabled"] = bool(enabled)
        if retention_hours is not None:
            cfg["retention_hours"] = max(1, min(72, int(retention_hours)))
        if max_captures is not None:
            cfg["max_captures"] = max(3, min(100, int(max_captures)))
        if esp32_blur_threshold is not None:
            cfg["esp32_blur_threshold"] = round(max(5.0, min(60.0, float(esp32_blur_threshold))), 1)
        if ai_diagnostic_mode is not None:
            cfg["ai_diagnostic_mode"] = bool(ai_diagnostic_mode)

        if ai_parameters:
            cfg.update(ai_parameters)
        os.makedirs(self.base_dir, exist_ok=True)
        target = Path(self._config_path())
        staging = target.with_suffix(f".{uuid4().hex}.tmp")
        try:
            staging.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
            staging.replace(target)
        finally:
            staging.unlink(missing_ok=True)
        self.prune_expired_captures()
        return cfg

    @staticmethod
    def render_annotated_image(
        image: np.ndarray,
        faces_raw: Optional[np.ndarray],
        result_code: str,
    ) -> Optional[bytes]:
        if image is None or faces_raw is None:
            return None
        arr = np.asarray(faces_raw, dtype=float)
        if arr.ndim == 1:
            arr = arr.reshape(1, -1)
        if arr.shape[0] == 0 or arr.shape[1] < 15:
            return None

        canvas = image.copy()
        box_color = (34, 197, 94) if result_code == "MATCH" else ((245, 158, 11) if arr.shape[0] > 1 else (59, 130, 246))
        lm_colors = [
            (0, 255, 255),   # Mắt phải
            (0, 255, 255),   # Mắt trái
            (0, 165, 255),   # Mũi
            (255, 128, 255), # Miệng phải
            (255, 128, 255), # Miệng trái
        ]

        for row in arr:
            x, y, w, h = int(round(row[0])), int(round(row[1])), int(round(row[2])), int(round(row[3]))
            conf = float(row[14])
            cv2.rectangle(canvas, (x, y), (x + w, y + h), box_color, 2)
            label = f"YuNet {conf:.2f} ({w}x{h})"
            cv2.putText(
                canvas,
                label,
                (max(4, x), max(18, y - 6)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.5,
                box_color,
                2,
                cv2.LINE_AA,
            )
            for idx in range(5):
                lx = int(round(row[4 + idx * 2]))
                ly = int(round(row[5 + idx * 2]))
                cv2.circle(canvas, (lx, ly), 3, lm_colors[idx], -1)

        ok, enc = cv2.imencode(".jpg", canvas, [int(cv2.IMWRITE_JPEG_QUALITY), 90])
        return enc.tobytes() if ok else None

    def _capture_files(self, safe_dev: str, capture_id: str) -> Tuple[str, str, str, str]:
        return (
            os.path.join(self.base_dir, f"{safe_dev}__{capture_id}__orig.jpg"),
            os.path.join(self.base_dir, f"{safe_dev}__{capture_id}__ann.jpg"),
            os.path.join(self.base_dir, f"{safe_dev}__{capture_id}__meta.json"),
            os.path.join(self.base_dir, f"{safe_dev}__{capture_id}__aligned.jpg"),
        )

    def _remove_capture_files(self, paths: List[str]) -> None:
        for p in paths:
            try:
                if os.path.isfile(p):
                    os.remove(p)
            except Exception:
                pass

    def prune_expired_captures(self) -> None:
        if not os.path.isdir(self.base_dir):
            return
        cfg = self.get_config()
        cutoff_ts = time.time() - cfg["retention_hours"] * 3600

        items: List[Tuple[float, str, str, str, str]] = []
        for fn in os.listdir(self.base_dir):
            if not fn.endswith("__meta.json"):
                continue
            meta_path = os.path.join(self.base_dir, fn)
            prefix = fn[: -len("__meta.json")]
            orig_path = os.path.join(self.base_dir, f"{prefix}__orig.jpg")
            ann_path = os.path.join(self.base_dir, f"{prefix}__ann.jpg")
            aligned_path = os.path.join(self.base_dir, f"{prefix}__aligned.jpg")
            try:
                mtime = os.path.getmtime(meta_path)
            except OSError:
                continue
            if mtime < cutoff_ts:
                self._remove_capture_files([meta_path, orig_path, ann_path, aligned_path])
            else:
                items.append((mtime, meta_path, orig_path, ann_path, aligned_path))

        # Cũng dọn legacy _last.jpg/_last.json nếu quá 24h
        for fn in os.listdir(self.base_dir):
            if fn.endswith("_last.jpg") or fn.endswith("_last.json"):
                p = os.path.join(self.base_dir, fn)
                try:
                    if os.path.getmtime(p) < cutoff_ts:
                        os.remove(p)
                except Exception:
                    pass

        # Giới hạn số lượng tối đa theo cấu hình
        items.sort(key=lambda x: x[0], reverse=True)
        total_bytes = 0
        for index, (_, *paths) in enumerate(items):
            capture_bytes = 0
            for path in paths:
                try:
                    capture_bytes += os.path.getsize(path)
                except OSError:
                    continue
            if index >= cfg["max_captures"] or total_bytes + capture_bytes > 128 * 1024 * 1024:
                self._remove_capture_files(paths)
            else:
                total_bytes += capture_bytes

    def save_capture(
        self,
        device_code: str,
        raw_jpeg_bytes: Optional[bytes],
        meta: Dict[str, Any],
        query_img: Optional[np.ndarray] = None,
        faces_raw: Optional[np.ndarray] = None,
        aligned_img: Optional[np.ndarray] = None,
    ) -> Optional[str]:
        cfg = self.get_config()
        if not cfg["enabled"] or not raw_jpeg_bytes:
            return None

        os.makedirs(self.base_dir, exist_ok=True)
        safe_dev = self._safe_device(device_code)
        capture_id = meta.get("capture_id") or f"CAP_{uuid4().hex}"
        meta_to_save = dict(meta)
        meta_to_save["capture_id"] = capture_id
        meta_to_save["device_code"] = device_code

        orig_path, ann_path, meta_path, aligned_path = self._capture_files(safe_dev, capture_id)
        try:
            with open(orig_path, "wb") as f:
                f.write(raw_jpeg_bytes)

            ann_bytes = self.render_annotated_image(
                query_img, faces_raw, str(meta_to_save.get("result_code") or "")
            )
            has_ann = False
            if ann_bytes:
                with open(ann_path, "wb") as f:
                    f.write(ann_bytes)
                has_ann = True

            has_aligned = False
            if aligned_img is not None and getattr(aligned_img, "size", 0) > 0:
                ok_al, enc_al = cv2.imencode(".jpg", aligned_img, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
                if ok_al:
                    with open(aligned_path, "wb") as f:
                        f.write(enc_al.tobytes())
                    has_aligned = True

            meta_to_save["has_original_image"] = True
            meta_to_save["has_annotated_image"] = has_ann
            meta_to_save["has_aligned_image"] = has_aligned

            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta_to_save, f, ensure_ascii=False, indent=2)

            self.prune_expired_captures()
            return capture_id
        except Exception:
            self._remove_capture_files([orig_path, ann_path, meta_path, aligned_path])
            return None

    def _hydrate_urls(self, device_code: str, meta: Dict[str, Any]) -> Dict[str, Any]:
        cid = meta.get("capture_id")
        out = dict(meta)
        out["exists"] = True
        out["device_code"] = device_code
        if cid:
            out["original_image_url"] = f"/api/v1/devices/{device_code}/debug-captures/{cid}/image?kind=original"
            out["annotated_image_url"] = (
                f"/api/v1/devices/{device_code}/debug-captures/{cid}/image?kind=annotated"
                if out.get("has_annotated_image")
                else None
            )
            out["aligned_image_url"] = (
                f"/api/v1/devices/{device_code}/debug-captures/{cid}/image?kind=aligned"
                if out.get("has_aligned_image")
                else None
            )
        sid = out.get("student_id")
        out["reference_image_url"] = (
            f"/api/v1/students/{sid}/face-profile/image"
            if (sid and out.get("has_reference_image"))
            else None
        )
        return out

    def list_captures(
        self,
        device_code: str,
        transaction_id: Optional[str] = None,
        limit: int = 30,
    ) -> List[Dict[str, Any]]:
        self.prune_expired_captures()
        if not os.path.isdir(self.base_dir):
            return []
        safe_dev = self._safe_device(device_code)
        prefix = f"{safe_dev}__"
        records: List[Tuple[float, Dict[str, Any]]] = []
        for fn in os.listdir(self.base_dir):
            if not (fn.startswith(prefix) and fn.endswith("__meta.json")):
                continue
            meta_path = os.path.join(self.base_dir, fn)
            try:
                mtime = os.path.getmtime(meta_path)
                with open(meta_path, "r", encoding="utf-8") as f:
                    meta = json.load(f)
                if transaction_id and meta.get("transaction_id") != transaction_id:
                    continue
                records.append((mtime, self._hydrate_urls(device_code, meta)))
            except Exception:
                continue
        records.sort(key=lambda x: (x[0], str(x[1].get("capture_id", ""))), reverse=True)
        return [item for _, item in records[:limit]]

    def get_latest_summary(self, device_code: str) -> Dict[str, Any]:
        captures = self.list_captures(device_code, limit=30)
        cfg = self.get_config()
        if not captures:
            return {
                "exists": False,
                "device_code": device_code,
                "debug_config": cfg,
                "latest_transaction_captures": [],
                "recent_captures": [],
            }
        latest = dict(captures[0])
        tx_id = latest.get("transaction_id")
        if tx_id:
            tx_caps = [c for c in captures if c.get("transaction_id") == tx_id]
            tx_caps.sort(key=lambda x: (x.get("attempt") or 0, x.get("captured_at") or ""))
        else:
            tx_caps = [latest]

        latest["exists"] = True
        latest["debug_config"] = cfg
        latest["latest_transaction_captures"] = tx_caps
        latest["recent_captures"] = captures[:12]
        return latest

    def get_capture_meta(self, device_code: str, capture_id: str) -> Optional[Dict[str, Any]]:
        safe_dev = self._safe_device(device_code)
        safe_cid = re.sub(r"[^A-Za-z0-9_-]", "", capture_id or "")
        _, _, meta_path, _ = self._capture_files(safe_dev, safe_cid)
        if not os.path.isfile(meta_path):
            return None
        try:
            if os.path.getmtime(meta_path) < time.time() - self.get_config()["retention_hours"] * 3600:
                return None
            with open(meta_path, "r", encoding="utf-8") as f:
                meta = json.load(f)
            return self._hydrate_urls(device_code, meta)
        except Exception:
            return None

    def get_capture_image_path(self, device_code: str, capture_id: str, kind: str = "original") -> Optional[str]:
        safe_dev = self._safe_device(device_code)
        safe_cid = re.sub(r"[^A-Za-z0-9_-]", "", capture_id or "")
        orig_path, ann_path, meta_path, aligned_path = self._capture_files(safe_dev, safe_cid)
        try:
            if os.path.getmtime(meta_path) < time.time() - self.get_config()["retention_hours"] * 3600:
                return None
        except OSError:
            return None
        if kind == "annotated":
            target = ann_path
        elif kind == "aligned":
            target = aligned_path
        else:
            target = orig_path
        return target if os.path.isfile(target) else None

    def delete_captures(self, device_code: str, capture_id: Optional[str] = None) -> int:
        if not os.path.isdir(self.base_dir):
            return 0
        safe_dev = self._safe_device(device_code)
        prefix = f"{safe_dev}__"
        removed = 0
        if capture_id:
            safe_cid = re.sub(r"[^A-Za-z0-9_-]", "", capture_id)
            files = list(self._capture_files(safe_dev, safe_cid))
            for p in files:
                if os.path.isfile(p):
                    os.remove(p)
                    removed += 1
            return removed

        for fn in os.listdir(self.base_dir):
            if fn.startswith(prefix) or fn.startswith(f"{safe_dev}_last."):
                p = os.path.join(self.base_dir, fn)
                if os.path.isfile(p):
                    os.remove(p)
                    removed += 1
        return removed
