import json
from pathlib import Path

from app.core.config import settings


def read_ai_parameters():
    defaults = {
        "registration_blur_threshold": settings.BLUR_THRESHOLD,
        "min_brightness": 35.0,
        "max_brightness": 235.0,
        "yunet_confidence": settings.FACE_DETECTION_CONFIDENCE,
        "sface_threshold": settings.FACE_MATCH_THRESHOLD,
        "max_verification_attempts": settings.MAX_VERIFICATION_ATTEMPTS,
    }
    try:
        overrides = json.loads((Path(settings.DEBUG_CAPTURE_DIR) / "_debug_config.json").read_text(encoding="utf-8"))
        return {key: overrides.get(key, value) for key, value in defaults.items()}
    except (OSError, ValueError, AttributeError):
        return defaults
