import cv2
import numpy as np
from typing import Any, Dict, Tuple, Optional


def analyze_image_quality(
    image: np.ndarray,
    min_width: int = 120,
    min_height: int = 120,
    blur_threshold: float = 40.0,
    min_brightness: float = 35.0,
    max_brightness: float = 235.0,
) -> Dict[str, Any]:
    """
    Phân tích chi tiết chất lượng ảnh đầu vào (không resize trước khi đo Laplacian):
    Trả về dict gồm width, height, blur_score, brightness, is_valid, quality_issue, reason.
    """
    if image is None or image.size == 0:
        return {
            "is_valid": False,
            "width": 0,
            "height": 0,
            "blur_score": 0.0,
            "brightness": 0.0,
            "quality_issue": "EMPTY",
            "reason": "Dữ liệu ảnh rỗng hoặc không giải mã được.",
        }

    h, w = image.shape[:2]
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image

    laplacian_var = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    mean_brightness = float(np.mean(gray))

    if w < min_width or h < min_height:
        return {
            "is_valid": False,
            "width": int(w),
            "height": int(h),
            "blur_score": round(laplacian_var, 2),
            "brightness": round(mean_brightness, 2),
            "quality_issue": "TOO_SMALL",
            "reason": f"Độ phân giải ảnh quá nhỏ ({w}x{h}), yêu cầu tối thiểu {min_width}x{min_height}.",
        }

    if laplacian_var < blur_threshold:
        return {
            "is_valid": False,
            "width": int(w),
            "height": int(h),
            "blur_score": round(laplacian_var, 2),
            "brightness": round(mean_brightness, 2),
            "quality_issue": "BLUR",
            "reason": f"Ảnh bị mờ hoặc rung nhòe (độ nét {laplacian_var:.1f} < ngưỡng {blur_threshold}). Vui lòng giữ yên khuôn mặt.",
        }

    if mean_brightness < min_brightness:
        return {
            "is_valid": False,
            "width": int(w),
            "height": int(h),
            "blur_score": round(laplacian_var, 2),
            "brightness": round(mean_brightness, 2),
            "quality_issue": "TOO_DARK",
            "reason": f"Ảnh quá tối (độ sáng {mean_brightness:.1f} < {min_brightness}). Vui lòng tăng ánh sáng môi trường.",
        }

    if mean_brightness > max_brightness:
        return {
            "is_valid": False,
            "width": int(w),
            "height": int(h),
            "blur_score": round(laplacian_var, 2),
            "brightness": round(mean_brightness, 2),
            "quality_issue": "TOO_BRIGHT",
            "reason": f"Ảnh bị lóa sáng (độ sáng {mean_brightness:.1f} > {max_brightness}). Vui lòng tránh đèn chiếu thẳng.",
        }

    return {
        "is_valid": True,
        "width": int(w),
        "height": int(h),
        "blur_score": round(laplacian_var, 2),
        "brightness": round(mean_brightness, 2),
        "quality_issue": None,
        "reason": None,
    }


def compute_face_roi_blur(image: np.ndarray, bbox: Optional[Dict[str, Any]]) -> Optional[float]:
    """Đo độ nét Laplacian riêng bên trong vùng bounding box khuôn mặt do YuNet phát hiện."""
    if image is None or image.size == 0 or not bbox:
        return None
    h, w = image.shape[:2]
    try:
        x = max(0, int(round(float(bbox.get("x", 0)))))
        y = max(0, int(round(float(bbox.get("y", 0)))))
        bw = int(round(float(bbox.get("width", 0))))
        bh = int(round(float(bbox.get("height", 0))))
    except Exception:
        return None
    if bw <= 4 or bh <= 4:
        return None
    x2 = min(w, x + bw)
    y2 = min(h, y + bh)
    if x2 <= x or y2 <= y:
        return None
    roi = image[y:y2, x:x2]
    if roi.size == 0:
        return None
    gray = cv2.cvtColor(roi, cv2.COLOR_BGR2GRAY) if len(roi.shape) == 3 else roi
    return round(float(cv2.Laplacian(gray, cv2.CV_64F).var()), 2)


def evaluate_blur_thresholds(blur_full: Optional[float], blur_face: Optional[float] = None) -> Dict[str, Any]:
    """Đánh giá thực tế ảnh có qua ngưỡng 8, 10, 15, 20, 40 hay không."""
    thresholds = [8, 10, 15, 20, 40]
    return {
        str(t): {
            "full_pass": (blur_full >= t) if blur_full is not None else None,
            "face_pass": (blur_face >= t) if blur_face is not None else None,
        }
        for t in thresholds
    }


def check_image_quality(
    image: np.ndarray,
    min_width: int = 120,
    min_height: int = 120,
    blur_threshold: float = 40.0,
    min_brightness: float = 35.0,
    max_brightness: float = 235.0,
) -> Tuple[bool, Optional[str]]:
    """
    Kiểm tra chất lượng ảnh đầu vào (tương thích ngược):
    Trả về: (is_valid, reason)
    """
    info = analyze_image_quality(
        image,
        min_width=min_width,
        min_height=min_height,
        blur_threshold=blur_threshold,
        min_brightness=min_brightness,
        max_brightness=max_brightness,
    )
    return bool(info["is_valid"]), info["reason"]
