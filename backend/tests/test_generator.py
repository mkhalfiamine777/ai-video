import pytest
from engine.generator import VideoGenerator, VRAM_PROFILES, DEFAULT_PROFILE


def test_generator_initialization():
    """المولد يبدأ بدون تحميل النموذج."""
    gen = VideoGenerator()
    assert gen.model_id == "THUDM/CogVideoX-2b"
    assert gen.pipe is None  # لم يُحمَّل بعد


def test_vram_profiles_structure():
    """التأكد من وجود البروفايلات المدعومة وصحة بنيتها."""
    expected_profiles = {"ultra_safe", "balanced"}
    assert set(VRAM_PROFILES.keys()) == expected_profiles

    for name, cfg in VRAM_PROFILES.items():
        assert "width" in cfg
        assert "height" in cfg
        assert "num_frames" in cfg
        assert "num_inference_steps" in cfg
        assert "guidance_scale" in cfg
        assert "fps" in cfg
        assert cfg["num_inference_steps"] > 0
        assert cfg["fps"] in range(4, 25)


def test_default_profile_is_valid():
    """البروفايل الافتراضي يجب أن يكون موجوداً."""
    assert DEFAULT_PROFILE in VRAM_PROFILES


def test_health_check_unloaded():
    """فحص الصحة قبل تحميل النموذج يرجع mocked_loaded=False."""
    gen = VideoGenerator()
    health = gen.health()
    assert health["model_loaded"] is False
    assert "ram_used_gb" in health
    assert "vram_used_gb" in health
    assert "profiles" in health
    # كل profile موجود في الـ health response
    assert set(health["profiles"].keys()) == set(VRAM_PROFILES.keys())
