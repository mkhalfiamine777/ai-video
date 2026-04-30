import pytest
from engine.generator import VideoGenerator, VRAM_PROFILES

def test_generator_initialization():
    gen = VideoGenerator()
    assert gen.model_id == "THUDM/CogVideoX-2b"
    assert gen.pipe is None  # لم يتم التحميل بعد

def test_vram_profiles_logic():
    # التأكد من وجود البروفايلات الأساسية
    assert "4K_30fps" in VRAM_PROFILES
    assert "balanced" in VRAM_PROFILES
    
    # التأكد من صحة الإعدادات التقنية للبروفايل
    cfg = VRAM_PROFILES["4K_30fps"]
    assert cfg["num_inference_steps"] == 50
    assert cfg["guidance_scale"] == 6.0

def test_health_check_init():
    gen = VideoGenerator()
    health = gen.health()
    assert health["status"] == "initializing"
