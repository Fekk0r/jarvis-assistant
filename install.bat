@echo off
setlocal enabledelayedexpansion

echo ============================================
echo   Jarvis Assistant - Installer
echo ============================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python was not found on PATH.
    echo Install Python 3.10 or newer from https://python.org and re-run this script.
    pause
    exit /b 1
)

echo [1/4] Creating virtual environment in .venv ...
python -m venv .venv
if errorlevel 1 (
    echo [ERROR] Failed to create the virtual environment.
    pause
    exit /b 1
)

call .venv\Scripts\activate.bat

echo [2/4] Upgrading pip ...
python -m pip install --upgrade pip

echo [3/4] Installing dependencies (this can take several minutes) ...
pip install -r requirements.txt
if errorlevel 1 (
    echo.
    echo [WARNING] Some packages failed to install. Scroll up to see which ones.
    echo Jarvis will still start with reduced functionality where a package is missing.
    echo.
)

echo [4/4] Setup
echo.
echo Next steps, run from this folder with .venv active:
echo   1. Enroll your face:        python scripts\enroll_face.py "Your Name"
echo   2. Set a fallback password: python scripts\set_lock_password.py
echo   3. Install Ollama for the local LLM: https://ollama.com/download
echo      then run:                ollama pull llama3.2
echo   4. Start Jarvis:            python main.py
echo.

set /p AUTOSTART="Add Jarvis to Windows startup so it launches automatically? (y/n): "
if /i "%AUTOSTART%"=="y" (
    python -c "from pathlib import Path; import sys; sys.path.insert(0, '.'); from core.startup_manager import enable; enable(Path('main.py').resolve(), python_exe=str(Path('.venv/Scripts/pythonw.exe').resolve()))"
    echo Added to startup.
)

echo.
echo Done. See README.md for the full walkthrough and troubleshooting.
pause
