"""
Module Kiểm tra Tính sống (Liveness Detection)
Theo Mục VII.5 của Đặc tả dự án:
- So sánh ảnh khuôn mặt tĩnh (Face Verification) KHÔNG đồng nghĩa với Phát hiện Người thật (Liveness Detection).
- Giai đoạn 1 hiện tại chỉ thực hiện so khớp sinh trắc học trực tiếp từ frame camera laptop.
- Chưa kích hoạt mô hình chống giả mạo sâu (Anti-spoofing). Hệ thống KHÔNG tuyên bố 'đã xác minh người thật'
  mà chỉ ghi nhận 'khớp khuôn mặt với hồ sơ tham chiếu'.
"""

import numpy as np
from typing import Tuple

class LivenessChecker:
    def __init__(self):
        self.is_active = False # Giai đoạn 1: Đánh dấu rõ ràng chưa triển khai active liveness

    def check_liveness(self, image: np.ndarray) -> Tuple[bool, str]:
        """
        Kiểm tra tính sống của khuôn mặt.
        Hiện tại trả về thông tin trung thực về trạng thái tính năng.
        """
        if not self.is_active:
            return True, "Liveness check disabled in simulation stage (Face verification only)."
        return True, "Passed"
