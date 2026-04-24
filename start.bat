@echo off
chcp 65001 >nul
echo.
echo ════════════════════════════════════════════════════
echo    AI Video Generator — تشغيل آمن
echo ════════════════════════════════════════════════════

REM ── تفعيل البيئة ────────────────────────────────────
call .venv\Scripts\activate
set PYTHONPATH=%CD%
if errorlevel 1 (
    echo [ERROR] لم يُعثر على venv
    pause & exit /b 1
)

REM ── فحص GPU والحرارة قبل التشغيل ──────────────────
echo.
echo [1/3] فحص GPU ...
python gpu_check_logic.py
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
