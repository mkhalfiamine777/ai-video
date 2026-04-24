@echo off
chcp 65001 >nul
echo.
echo ════════════════════════════════════════════════════
echo    تحميل CogVideoX-2B بأمان (4.5 GB فقط)
echo ════════════════════════════════════════════════════
echo.
echo  تأكد قبل المتابعة:
echo    [1] إغلاق المتصفح والبرامج الثقيلة
echo    [2] عدم تشغيل uvicorn أو Python
echo    [3] توصيل كابل الشاحن
echo    [4] الجهاز على سطح صلب للتهوية
echo.
pause

REM ── تفعيل البيئة ────────────────────────────────────
call venv\Scripts\activate
if errorlevel 1 (
    echo [ERROR] لم يُعثر على venv — شغّل setup.bat أولاً
    pause & exit /b 1
)

REM ── حذف Cache LTX القديم لتوفير المساحة ────────────
echo.
echo [1] حذف Cache LTX-Video القديم ...
set LTX_CACHE=%USERPROFILE%\.cache\huggingface\hub\models--Lightricks*
if exist "%LTX_CACHE%" (
    rmdir /s /q "%LTX_CACHE%"
    echo     تم الحذف — تم توفير 15+ GB
) else (
    echo     لا يوجد Cache قديم — متابعة
)

REM ── تثبيت huggingface_hub إذا لزم ─────────────────
echo.
echo [2] التحقق من huggingface-cli ...
pip install "huggingface_hub[cli]" -q
echo     جاهز ✓

REM ── تحميل النموذج ───────────────────────────────────
echo.
echo [3] بدء التحميل — يمكن إغلاق الجهاز وإعادة فتح هذا الملف
echo     التحميل يكمل تلقائياً من حيث توقف
echo.

huggingface-cli download THUDM/CogVideoX-2b ^
    --local-dir backend\models\cogvideox-2b ^
    --local-dir-use-symlinks False ^
    --resume-download

if errorlevel 1 (
    echo.
    echo [ERROR] فشل التحميل — تحقق من الإنترنت وأعد تشغيل هذا الملف
    pause & exit /b 1
)

echo.
echo ════════════════════════════════════════════════════
echo    اكتمل التحميل بنجاح
echo    الخطوة التالية: شغّل start.bat
echo ════════════════════════════════════════════════════
pause
