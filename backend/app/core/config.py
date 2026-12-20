from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import Optional

class Settings(BaseSettings):
    PROJECT_NAME: str = "Hệ thống Điểm danh Sinh viên IoT & AI"
    API_V1_STR: str = "/api/v1"
    
    # Database
    DATABASE_URL: str = "sqlite:///./attendance.db"
    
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
    ESP32_FACE_MATCH_THRESHOLD: float = 0.42
    ESP32_BLUR_THRESHOLD: float = 5.0
    
    # Verification Limit
    MAX_VERIFICATION_ATTEMPTS: int = 3
    LOCKOUT_DURATION_SECONDS: int = 30
    
    # File Storage
    UPLOAD_DIR: str = "./data/faces"
    CARD_READER_CODE: str = "DEV_ESP32_S3"
    CARD_READER_KEY: str = ""
    
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore"
    )

settings = Settings()
