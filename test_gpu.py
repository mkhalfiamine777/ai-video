"""
test_gpu.py — فحص شامل قبل تشغيل المشروع
الاستخدام: python test_gpu.py
"""

import sys, subprocess

SEP = "═" * 52

print(f"\n{SEP}")
print("   فحص بيئة AI Video Generator")
print(f"{SEP}\n")

errors   = []
warnings = []


# ── 1. PyTorch + CUDA ─────────────────────────────────
print("[ 1 ] PyTorch + CUDA")
try:
    import torch
    print(f"      ✓ PyTorch {torch.__version__}")

    if torch.cuda.is_available():
        name  = torch.cuda.get_device_name(0)
        props = torch.cuda.get_device_properties(0)
        vram  = props.total_memory / 1e9
        print(f"      ✓ GPU  : {name}")
        print(f"      ✓ VRAM : {vram:.1f} GB")

        if vram < 3.5:
            warnings.append("VRAM أقل من 4GB — استخدم profile=ultra_safe دائماً")
        elif vram < 6:
            print("      ✓ موصى به: profile=safe أو ultra_safe")
        else:
            print("      ✓ يمكنك استخدام profile=balanced")
    else:
        warnings.append("CUDA غير متاح — سيعمل بـ CPU (بطيء جداً)")

except ImportError:
    errors.append("PyTorch غير مثبت — شغّل: pip install torch --index-url https://download.pytorch.org/whl/cu124")


# ── 2. Diffusers ──────────────────────────────────────
print("\n[ 2 ] Diffusers")
try:
    import diffusers
    print(f"      ✓ diffusers {diffusers.__version__}")
    # التحقق من CogVideoXPipeline
    from diffusers import CogVideoXPipeline
    print("      ✓ CogVideoXPipeline متاح")
except ImportError as e:
    errors.append(f"diffusers: {e}")


# ── 3. pynvml ─────────────────────────────────────────
print("\n[ 3 ] مراقبة GPU (pynvml)")
try:
    import pynvml
    pynvml.nvmlInit()
    h    = pynvml.nvmlDeviceGetHandleByIndex(0)
    temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
    info = pynvml.nvmlDeviceGetMemoryInfo(h)
    print(f"      ✓ حرارة : {temp}°C")
    print(f"      ✓ VRAM حرة : {info.free/1e9:.1f} GB من {info.total/1e9:.1f} GB")
    if temp > 80:
        warnings.append(f"حرارة GPU مرتفعة ({temp}°C) — انتظر قبل التشغيل")
    if info.free / 1e9 < 1.5:
        warnings.append("VRAM منخفضة جداً — أغلق البرامج الأخرى")
except Exception as e:
    warnings.append(f"pynvml: {e}")


# ── 4. FFmpeg + NVENC ─────────────────────────────────
print("\n[ 4 ] FFmpeg")
import shutil
ffmpeg_exe = shutil.which("ffmpeg")

if not ffmpeg_exe:
    try:
        import imageio_ffmpeg
        ffmpeg_exe = imageio_ffmpeg.get_ffmpeg_exe()
        print(f"      ✓ تم العثور عليه عبر imageio-ffmpeg")
    except ImportError:
        pass

if ffmpeg_exe:
    try:
        r = subprocess.run([ffmpeg_exe, "-version"], capture_output=True, text=True)
        if r.returncode == 0:
            ver = r.stdout.split("\n")[0]
            print(f"      ✓ {ver[:55]}")
            r2 = subprocess.run([ffmpeg_exe, "-encoders"], capture_output=True, text=True)
            if "hevc_nvenc" in r2.stdout:
                print("      ✓ NVENC H.265 متاح — ترميز سريع")
            else:
                warnings.append("NVENC غير متاح — سيُستخدم libx265 (أبطأ)")
        else:
            errors.append("FFmpeg موجود ولكن لا يستجيب")
    except Exception as e:
        errors.append(f"خطأ في تشغيل FFmpeg: {e}")
else:
    errors.append("FFmpeg غير مثبت — شغّل: pip install imageio[ffmpeg]")


# ── 5. Real-ESRGAN ────────────────────────────────────
print("\n[ 5 ] Real-ESRGAN (رفع 4K)")
try:
    from realesrgan import RealESRGANer
    print("      ✓ Real-ESRGAN متاح")
except ImportError:
    warnings.append("Real-ESRGAN غير مثبت — pip install real-esrgan basicsr")


# ── 6. النموذج على القرص ──────────────────────────────
print("\n[ 6 ] النموذج CogVideoX-2B")
import os
model_path = os.path.join("backend", "models", "cogvideox-2b")
if os.path.isdir(model_path) and len(os.listdir(model_path)) > 0:
    size = sum(
        os.path.getsize(os.path.join(r, f))
        for r, _, fs in os.walk(model_path)
        for f in fs
    ) / 1e9
    print(f"      ✓ موجود ({size:.1f} GB)")
else:
    errors.append("النموذج غير محمّل — شغّل download_model.bat أولاً")


# ── الملخص ────────────────────────────────────────────
print(f"\n{SEP}")

if errors:
    print("  ✗ أخطاء يجب إصلاحها:")
    for e in errors:
        print(f"    • {e}")

if warnings:
    print("  ⚠️  تحذيرات:")
    for w in warnings:
        print(f"    • {w}")

if not errors and not warnings:
    print("  ✓ كل شيء جاهز — يمكنك تشغيل start.bat")
elif not errors:
    print("  ✓ لا توجد أخطاء — يمكنك تشغيل start.bat مع الانتباه للتحذيرات")

print(f"\n  Profile الموصى به لجهازك:")
print(f"    vram_profile = 'safe'  (720×480 | 25 إطار | 8fps)")
print(f"{SEP}\n")

if errors:
    sys.exit(1)
