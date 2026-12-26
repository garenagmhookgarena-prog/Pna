@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ================================================================
echo   MaePla V3.3 Trading Cockpit - Install & Launch (1-Click)
echo ================================================================
echo [1/2] Installing Python dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies. Please ensure Python 3.10+ is installed.
    pause
    exit /b 1
)
echo [2/2] Launching MaePla V3.3 Trading Cockpit...
python -B run_cockpit.py
pause
