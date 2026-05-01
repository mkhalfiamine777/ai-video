"""Integration tests for FastAPI routes using TestClient."""
import pytest
from unittest.mock import MagicMock, patch
from fastapi.testclient import TestClient

# ⚠️ نحتاج mock الـ generator قبل import التطبيق لمنع تحميل النموذج الثقيل
import sys
mock_gen_module = MagicMock()
mock_gen_module.VRAM_PROFILES = {
    "ultra_safe": {"num_inference_steps": 30, "fps": 8, "label": "Test"},
    "balanced": {"num_inference_steps": 30, "fps": 8, "label": "Test"},
}
mock_gen_module.DEFAULT_PROFILE = "ultra_safe"
sys.modules['engine.generator'] = mock_gen_module


@pytest.fixture
def client():
    # استيراد محلي لمنع حدوث مشاكل في الـ global state
    from main import app
    from api.routes import init_routes
    mock_gen = MagicMock()
    mock_gen.health.return_value = {
        "model_loaded": True,
        "ram_used_gb": 1.0,
        "vram_used_gb": 0.5,
        "profiles": {"ultra_safe": "Test", "balanced": "Test"},
    }
    init_routes(mock_gen, {}, None)
    return TestClient(app)


class TestGenerateEndpoint:
    def test_valid_request_returns_202(self, client):
        r = client.post("/generate", json={
            "prompt": "A beautiful cat playing piano",
            "profile": "ultra_safe",
        })
        assert r.status_code == 202
        body = r.json()
        assert "job_id" in body
        assert body["status"] == "queued"

    def test_short_prompt_returns_422(self, client):
        r = client.post("/generate", json={"prompt": "hi"})
        assert r.status_code == 422

    def test_invalid_profile_returns_422(self, client):
        r = client.post("/generate", json={
            "prompt": "test prompt long enough",
            "profile": "non_existent",
        })
        assert r.status_code == 422


class TestStatusEndpoint:
    def test_unknown_job_returns_404(self, client):
        r = client.get("/status/non-existent-uuid")
        assert r.status_code == 404

    def test_status_does_not_leak_video_b64(self, client):
        # إنشاء job وهمي
        r = client.post("/generate", json={"prompt": "test prompt long enough"})
        job_id = r.json()["job_id"]
        # فحص status
        r = client.get(f"/status/{job_id}")
        assert r.status_code == 200
        assert "video_b64" not in r.json()
        assert "video_available" in r.json()


class TestDownloadEndpoint:
    def test_unknown_job_returns_404(self, client):
        r = client.get("/download/non-existent-uuid")
        assert r.status_code == 404

    def test_pending_job_returns_409(self, client):
        r = client.post("/generate", json={"prompt": "test prompt long enough"})
        job_id = r.json()["job_id"]
        r = client.get(f"/download/{job_id}")
        assert r.status_code == 409


class TestHealthEndpoint:
    def test_returns_health_dict(self, client):
        r = client.get("/health")
        assert r.status_code == 200
        body = r.json()
        assert "model_loaded" in body
        assert "profiles" in body
