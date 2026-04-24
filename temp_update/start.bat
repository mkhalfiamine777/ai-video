@echo off
chcp 65001 >nul
echo.
echo ════════════════════════════════════════════════════
echo    AI Video Generator — تشغيل آمن
echo ════════════════════════════════════════════════════

REM ── تفعيل البيئة ────────────────────────────────────
call venv\Scripts\activate
if errorlevel 1 (
    echo [ERROR] لم يُعثر على venv
    pause & exit /b 1
)

REM ── فحص GPU والحرارة قبل التشغيل ──────────────────
echo.
echo [1/3] فحص GPU ...
python -c "
import sys
try:
    import pynvml, torch
    if not torch.cuda.is_available():
        print('  لا يوجد GPU — سيعمل بـ CPU')
        sys.exit(0)
    pynvml.nvmlInit()
    h    = pynvml.nvmlDeviceGetHandleByIndex(0)
    info = pynvml.nvmlDeviceGetMemoryInfo(h)
    temp = pynvml.nvmlDeviceGetTemperature(h, pynvml.NVML_TEMPERATURE_GPU)
    free = info.free  / 1e9
    total= info.total / 1e9
    print(f'  GPU   : {torch.cuda.get_device_name(0)}')
    print(f'  VRAM  : {free:.1f}GB حرة من {total:.1f}GB')
    print(f'  حرارة : {temp}C')
    if temp > 80:
        print()
        print('  ⚠️  تحذير: الحرارة مرتفعة!')
        print('  انتظر 10 دقائق حتى تنخفض دون 75C')
        sys.exit(1)
    if free < 1.5:
        print()
        print('  ⚠️  تحذير: VRAM منخفضة جداً!')
        print('  أغلق البرامج الأخرى وأعد التشغيل')
        sys.exit(1)
    print('  الجهاز جاهز ✓')
except Exception as e:
    print(f'  تحذير: {e}')
"
if errorlevel 1 (
    echo.
    echo [STOP] أصلح المشكلة أعلاه قبل المتابعة
    pause & exit /b 1
)

REM ── مسح ذاكرة Python القديمة ─────────────────────
echo.
echo [2/3] تحضير الذاكرة ...
python -c "import gc; gc.collect(); print('  ذاكرة Python نظيفة ✓')"

REM ── تشغيل السيرفر ────────────────────────────────
echo.
echo [3/3] تشغيل السيرفر ...
echo.
echo  ┌─────────────────────────────────────────────┐
echo  │  انتظر حتى تظهر رسالة:                      │
echo  │  "Uvicorn running on http://127.0.0.1:8765" │
echo  │  ثم افتح المتصفح يدوياً                     │
echo  └─────────────────────────────────────────────┘
echo.

python backend\main.py
pause
