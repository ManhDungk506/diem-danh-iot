import pytest
import numpy as np
from app.ai.face_embedder import FaceEmbedder
from app.ai.face_verifier import FaceVerifier
from app.ai.image_quality import check_image_quality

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
