import cv2
import numpy as np
from typing import Tuple, Optional

DEFAULT_BLUR_THRESHOLD = 40.0

def check_image_quality(
    image: np.ndarray,
    min_width: int = 120,
    min_height: int = 120,
    blur_threshold: float = DEFAULT_BLUR_THRESHOLD,
    min_brightness: float = 35.0,
    max_brightness: float = 235.0
) -> Tuple[bool, Optional[str]]:
    """
    Kiểm tra chất lượng ảnh đầu vào:
    1. Kích thước tối thiểu
    2. Độ mờ nét (Laplacian variance)
    3. Độ sáng trung bình (tránh quá tối hoặc quá chói)
    
    Trả về: (is_valid, reason)
    """
    if image is None or image.size == 0:
        return False, "Dữ liệu ảnh rỗng hoặc không giải mã được."
        
    h, w = image.shape[:2]
    if w < min_width or h < min_height:
        return False, f"Độ phân giải ảnh quá nhỏ ({w}x{h}), yêu cầu tối thiểu {min_width}x{min_height}."
        
    # Chuyển ảnh xám để phân tích
    if len(image.shape) == 3:
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    else:
        gray = image
        
    # 1. Kiểm tra độ nét bằng phương sai toán tử Laplace
    laplacian_var = cv2.Laplacian(gray, cv2.CV_64F).var()
    if laplacian_var < blur_threshold:
        return False, f"Ảnh bị mờ hoặc rung nhòe (độ nét {laplacian_var:.1f} < ngưỡng {blur_threshold}). Vui lòng giữ chắc camera."
        
    # 2. Kiểm tra độ sáng
    mean_brightness = np.mean(gray)
    if mean_brightness < min_brightness:
        return False, f"Ảnh quá tối (độ sáng {mean_brightness:.1f} < {min_brightness}). Vui lòng tăng ánh sáng môi trường."
    if mean_brightness > max_brightness:
        return False, f"Ảnh bị lóa sáng (độ sáng {mean_brightness:.1f} > {max_brightness}). Vui lòng tránh nguồn sáng chiếu thẳng vào camera."
        
    return True, None
