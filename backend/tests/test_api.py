import pytest
from api.models import GenerateRequest, JobStatus

def test_generate_request_validation():
    # Test valid request
    req = GenerateRequest(prompt="A beautiful sunset", profile="ultra_safe")
    assert req.prompt == "A beautiful sunset"
    assert req.profile == "ultra_safe"

    # Test invalid short prompt (min_length=3)
    with pytest.raises(ValueError):
        GenerateRequest(prompt="hi", profile="ultra_safe")

def test_job_status_enum():
    assert JobStatus.queued == "queued"
    assert JobStatus.failed == "failed"
