import os
import shutil
import tempfile
import logging

logger = logging.getLogger(__name__)

def get_safe_model_path(original_path: str) -> str:
    """
    OpenCV C++ ONNX parser trên Windows không hỗ trợ đường dẫn chứa ký tự Unicode
    (ví dụ: tiếng Việt có dấu trong tên thư mục như 'tài liệu', 'học tập').
    
    Hàm này kiểm tra:
    1. Nếu là đường dẫn tương đối và tồn tại -> sử dụng ngay.
    2. Nếu đường dẫn tuyệt đối chứa ký tự phi ASCII -> tự động sao chép sang thư mục
       %TEMP%/opencv_models/ để đảm bảo OpenCV đọc tệp 100% ổn định trên mọi máy Windows.
    """
    # 1. Thử đường dẫn tương đối
    try:
        rel_path = os.path.relpath(original_path, os.getcwd())
        if not rel_path.startswith("..") and os.path.exists(rel_path):
            # Kiểm tra xem chuỗi rel_path có toàn ký tự ASCII không
            if all(ord(c) < 128 for c in rel_path):
                return rel_path
    except Exception:
        pass
        
    abs_path = os.path.abspath(original_path)
    # Kiểm tra xem đường dẫn tuyệt đối có ký tự phi ASCII không
    is_pure_ascii = all(ord(c) < 128 for c in abs_path)
    if is_pure_ascii and os.path.exists(abs_path):
        return abs_path
        
    # 2. Tạo bản sao an toàn tại thư mục TEMP
    temp_dir = os.path.join(tempfile.gettempdir(), "opencv_attendance_models")
    os.makedirs(temp_dir, exist_ok=True)
    filename = os.path.basename(original_path)
    safe_target = os.path.join(temp_dir, filename)
    
    # Chỉ copy nếu file chưa có hoặc kích thước khác
    if not os.path.exists(safe_target) or os.path.getsize(safe_target) != os.path.getsize(abs_path):
        shutil.copyfile(abs_path, safe_target)
        logger.info(f"Copied model to ASCII-safe temp path: {safe_target}")
        
    return safe_target
