import pytest
from api.models import GenerateRequest, JobStatus

def test_generate_request_validation():
    # اختبار إنشاء طلب صحيح
    req = GenerateRequest(
        prompt="A beautiful sunset",
        negative_prompt="low quality",
        profile="balanced",
        fps=24
    )
    assert req.prompt == "A beautiful sunset"
    assert req.fps == 24

def test_job_status_enum():
    # التأكد من صحة حالات المهام
    assert JobStatus.queued == "queued"
    assert JobStatus.running == "running"
    assert JobStatus.done == "done"

def test_invalid_fps():
    # ملاحظة: التحقق الفعلي يتم عبر Pydantic/FastAPI
    # سنختبر هنا القيم الحدودية إذا أضفنا Field Validation لاحقاً
    pass
