"""Keep test setup away from the laptop's attendance DB, reader key and photos."""
import os

import cv2
import numpy as np
import pytest


# The application opens its engine when test modules are imported.
os.environ["DATABASE_URL"] = "sqlite://"
os.environ["CARD_READER_KEY"] = "test-only"
os.environ["SECRET_KEY"] = "test-only-signing-key-never-used-for-production"


@pytest.fixture(autouse=True)
def local_test_storage(tmp_path, monkeypatch):
    from app.api.v1 import attendance
    from app.core.config import settings

    attendance._verify_times.clear()
    monkeypatch.setattr(settings, "UPLOAD_DIR", str(tmp_path / "faces"))


@pytest.fixture(scope="session")
def camera_jpeg():
    return cv2.imencode(".jpg", np.zeros((240, 320, 3), dtype=np.uint8))[1].tobytes()
