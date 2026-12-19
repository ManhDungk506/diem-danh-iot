from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    PROJECT_NAME: str = "Hệ thống Điểm danh Sinh viên IoT & AI"
    API_V1_STR: str = "/api/v1"
    
    # Database
    DATABASE_URL: str = f"sqlite:///{(BACKEND_DIR / 'attendance.db').as_posix()}"
    
    # JWT
    SECRET_KEY: str = "super-secret-jwt-key-for-attendance-iot-2026-replace-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480
    
    # AI Paths & Thresholds (Hiệu chuẩn theo mô hình SFace OpenCV Zoo)
    FACE_DETECTOR_MODEL: str = "app/ai/models/face_detection_yunet_2023mar.onnx"
    FACE_RECOGNIZER_MODEL: str = "app/ai/models/face_recognition_sface_2021dec.onnx"
    FACE_MATCH_THRESHOLD: float = 0.48  # Ngưỡng khớp chuẩn SFace (Chuẩn OpenCV Zoo là 0.363)
    FACE_UNCERTAIN_LOWER: float = 0.38  # Vùng nghi vấn
    FACE_DETECTION_CONFIDENCE: float = 0.75
    BLUR_THRESHOLD: float = 40.0        # Ngưỡng độ nét chuẩn cho webcam / ảnh đăng ký mẫu
    ESP32_BLUR_THRESHOLD: float = 10.0  # Ngưỡng độ nét hiệu chuẩn cho camera ESP32 OV3660
    AI_DIAGNOSTIC_MODE: bool = True     # Vẫn chạy chẩn đoán YuNet/SFace khi ảnh không đạt chất lượng (không chấm công)
    
    # Verification Limit
    MAX_VERIFICATION_ATTEMPTS: int = 3
    LOCKOUT_DURATION_SECONDS: int = 30

    # IoT Device & RFID Card Settings
    CARD_ISSUANCE_TTL_SECONDS: int = 90
    IDEMPOTENCY_TTL_HOURS: int = 24
    DEVICE_ONLINE_TIMEOUT_SECONDS: int = 60
    REQUIRE_DEVICE_AUTH: bool = False
    DEFAULT_ESP32_DEVICE_KEY: str = ""
    
    # File Storage & Debug (chỉ lưu duy nhất 1 ảnh tạm gần nhất của ESP32 khi debug)
    UPLOAD_DIR: str = "./data/faces"
    DEBUG_ESP32_CAPTURE: bool = True
    DEBUG_CAPTURE_DIR: str = "./data/debug_esp32"
    
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

settings = Settings()
