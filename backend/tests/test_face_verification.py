from unittest.mock import Mock, call

import pytest
import numpy as np
from app.ai.face_detector import FaceDetector
from app.ai.face_embedder import FaceEmbedder
from app.ai.face_verifier import FaceVerifier
from app.ai.image_quality import check_image_quality


@pytest.fixture
def yunet(monkeypatch):
    factory = Mock()
    monkeypatch.setattr("app.ai.face_detector.cv2.FaceDetectorYN", factory)
    return factory.create.return_value


def test_large_portrait_maps_box_and_landmarks_back_to_original(yunet):
    face = np.array([[100, 120, 240, 320, 160, 210, 280, 210, 220, 270, 180, 340, 260, 340, .93]],
                    dtype=np.float32)
    smaller = face.copy()
    smaller[:, :14] /= 2
    smaller[:, 14] = .85
    yunet.detect.side_effect = [(None, None), (None, face), (None, smaller)]
    status, result, error = FaceDetector().detect_faces(np.zeros((1280, 961, 3), dtype=np.uint8))
    assert status == "SUCCESS" and error is None
    assert yunet.setInputSize.call_args_list == [call((961, 1280)), call((480, 640)), call((240, 320))]
    np.testing.assert_allclose(result[:14:2], face[0, :14:2] * (961 / 480))
    np.testing.assert_allclose(result[1:14:2], face[0, 1:14:2] * 2)
    assert result[14] == pytest.approx(.93)


def test_different_faces_across_scales_are_rejected(yunet):
    left = np.array([[10, 100, 120, 150] + [0] * 10 + [.87]], dtype=np.float32)
    right = np.array([[320, 100, 200, 240] + [0] * 10 + [.94]], dtype=np.float32)
    yunet.detect.side_effect = [(None, left), (None, right), (None, None)]
    status, faces, _ = FaceDetector().detect_faces(np.zeros((960, 1280, 3), dtype=np.uint8))
    assert status == "MULTIPLE_FACES"
    assert len(faces) == 2


def test_image_quality_blur_and_size():
    # Ảnh quá nhỏ
    tiny_img = np.zeros((50, 50, 3), dtype=np.uint8)
    ok, err = check_image_quality(tiny_img)
    assert ok is False
    assert "quá nhỏ" in err

    # Ảnh hoàn toàn đen (quá tối)
    black_img = np.zeros((200, 200, 3), dtype=np.uint8)
    ok, err = check_image_quality(black_img)
    assert ok is False
    assert "quá tối" in err or "bị mờ" in err

@pytest.mark.parametrize("score, expected", [
    (0.42, "MATCH"), (0.41, "UNCERTAIN"), (0.37, "NO_MATCH"),
])
def test_card_match_threshold(score, expected):
    detector = Mock()
    detector.detect_faces.return_value = ("SUCCESS", None, None)
    verifier = FaceVerifier(detector, Mock())
    verifier.compute_similarity = Mock(return_value=score)
    frame = np.random.default_rng(0).integers(0, 255, (160, 160, 3), dtype=np.uint8)
    result = verifier.verify(frame, "[]", esp32_camera=True)
    assert result["result_code"] == expected
    assert result["is_match"] == (expected == "MATCH")
    assert not verifier.verify(frame, "[]")["is_match"]


def test_card_scan_rejects_severely_blurred_frame():
    detector = Mock()
    verifier = FaceVerifier(detector, Mock())
    frame = np.full((480, 640, 3), 128, dtype=np.uint8)
    assert verifier.verify(frame, "[]", esp32_camera=True)["result_code"] == "LOW_QUALITY"
    detector.detect_faces.assert_not_called()


def test_cosine_similarity_computation():
    verifier = FaceVerifier()
    
    # 2 vector giống hệt nhau
    v1 = np.random.randn(1, 128).astype(np.float32)
    sim_identical = verifier.compute_similarity(v1, v1)
    assert pytest.approx(sim_identical, 0.001) == 1.0
    
    # 2 vector vuông góc / trực giao
    v_ortho1 = np.array([[1.0, 0.0] + [0.0]*126], dtype=np.float32)
    v_ortho2 = np.array([[0.0, 1.0] + [0.0]*126], dtype=np.float32)
    sim_ortho = verifier.compute_similarity(v_ortho1, v_ortho2)
    assert pytest.approx(sim_ortho, 0.001) == 0.0

def test_embedding_serialization():
    vec = np.random.randn(1, 128).astype(np.float32)
    json_str = FaceEmbedder.embedding_to_json(vec)
    assert isinstance(json_str, str)
    
    recovered = FaceEmbedder.json_to_embedding(json_str)
    assert recovered.shape == (1, 128)
    assert np.allclose(vec, recovered, atol=1e-5)
