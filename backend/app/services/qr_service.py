import re
import cv2
import numpy as np
from typing import Tuple, Optional

class QRService:
    def __init__(self):
        self.detector = cv2.QRCodeDetector()

    @staticmethod
    def clean_and_validate_mssv(raw_mssv: str) -> Tuple[bool, str, Optional[str]]:
        """
        Chuẩn hóa chuỗi QR đọc được:
        1. Loại bỏ khoảng trắng thừa đầu cuối
        2. Kiểm tra định dạng (chuỗi chữ/số, không chứa URL, độ dài hợp lệ từ 4 đến 20 ký tự)
        Trả về: (is_valid, cleaned_mssv, error_message)
        """
        if not raw_mssv:
            return False, "", "Mã QR rỗng hoặc không đọc được dữ liệu."
            
        cleaned = raw_mssv.strip()
        
        # Kiểm tra nếu QR chứa URL (ngăn mở link hoặc sai định dạng thẻ sinh viên)
        if cleaned.lower().startswith("http://") or cleaned.lower().startswith("https://"):
            return False, cleaned, "Mã QR chứa đường dẫn URL web, không phải mã sinh viên hợp lệ."
            
        # Kiểm tra độ dài và ký tự
        if len(cleaned) < 4 or len(cleaned) > 20:
            return False, cleaned, f"Độ dài MSSV ({len(cleaned)}) không nằm trong khoảng hợp lệ [4 - 20]."
            
        # MSSV thông thường là các chữ số hoặc chữ số kèm tiền tố khoa/ngành
        if not re.match(r'^[A-Za-z0-9_-]+$', cleaned):
            return False, cleaned, "Mã QR chứa ký tự đặc biệt không hợp lệ cho MSSV."
            
        return True, cleaned, None

    def decode_qr_from_frame(self, image: np.ndarray) -> Tuple[bool, Optional[str], Optional[np.ndarray]]:
        """
        Đọc nội dung QR từ frame ảnh bằng OpenCV QRCodeDetector.
        Trả về: (found, decoded_text, bbox)
        """
        if image is None:
            return False, None, None
            
        decoded_info, points, _ = self.detector.detectAndDecode(image)
        if decoded_info:
            return True, decoded_info, points
        return False, None, None
