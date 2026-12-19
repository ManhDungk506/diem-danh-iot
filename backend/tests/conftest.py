import pytest
from app.core.config import settings


@pytest.fixture(autouse=True)
def _isolate_storage_dirs(tmp_path):
    """Cô lập thư mục lưu ảnh debug và ảnh khuôn mặt trong lúc chạy pytest, tránh ghi đè dữ liệu thật."""
    orig_debug_dir = settings.DEBUG_CAPTURE_DIR
    orig_upload_dir = settings.UPLOAD_DIR
    settings.DEBUG_CAPTURE_DIR = str(tmp_path / "debug_esp32")
    settings.UPLOAD_DIR = str(tmp_path / "faces")
    try:
        yield
    finally:
        settings.DEBUG_CAPTURE_DIR = orig_debug_dir
        settings.UPLOAD_DIR = orig_upload_dir
