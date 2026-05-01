import pytest
from pydantic import ValidationError
from api.models import GenerateRequest, JobStatus, JobResponse


def test_generate_request_minimal():
    """طلب صحيح بأقل المعطيات."""
    req = GenerateRequest(prompt="A beautiful sunset")
    assert req.prompt == "A beautiful sunset"
    assert req.profile == "ultra_safe"  # الافتراضي
    assert req.fps == 8
    assert req.seed == 42


def test_generate_request_full():
    """طلب كامل بكل المعطيات."""
    req = GenerateRequest(
        prompt="A cat surfing",
        negative_prompt="blurry",
        profile="balanced",
        seed=123,
        fps=12,
    )
    assert req.profile == "balanced"
    assert req.fps == 12
    assert req.seed == 123


def test_generate_request_short_prompt_rejected():
    """prompt أقل من 3 محارف مرفوض."""
    with pytest.raises(ValidationError):
        GenerateRequest(prompt="hi")


def test_generate_request_long_prompt_rejected():
    """prompt أكثر من 500 محرف مرفوض."""
    with pytest.raises(ValidationError):
        GenerateRequest(prompt="x" * 501)


def test_generate_request_fps_bounds():
    """fps خارج المجال [4, 24] مرفوض."""
    with pytest.raises(ValidationError):
        GenerateRequest(prompt="test", fps=3)
    with pytest.raises(ValidationError):
        GenerateRequest(prompt="test", fps=25)


def test_job_status_enum_values():
    """التأكد من قيم JobStatus."""
    assert JobStatus.queued.value == "queued"
    assert JobStatus.running.value == "running"
    assert JobStatus.done.value == "done"
    assert JobStatus.failed.value == "failed"


def test_job_response_no_video_b64():
    """JobResponse لا يحوي video_b64 (تم حذفه في مهمة 1.1)."""
    fields = JobResponse.model_fields.keys()
    assert "video_b64" not in fields
    assert "video_available" in fields
