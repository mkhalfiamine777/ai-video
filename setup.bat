@echo off
echo ========================================================
echo     AI Video Generator - Environment Setup (Windows)
echo ========================================================

:: التحقق من وجود بايثون
python --version >nul 2>&1
IF %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python is not installed or not in PATH!
    pause
    exit /b
)

echo [1] Creating virtual environment (venv)...
python -m venv venv

echo [2] Activating virtual environment...
call venv\Scripts\activate.bat

echo [3] Installing required packages (this may take a while)...
pip install --upgrade pip
pip install -r backend\requirements.txt

echo ========================================================
echo Setup Complete! 
echo To start the engine later, run: .\venv\Scripts\activate
echo ========================================================
pause
