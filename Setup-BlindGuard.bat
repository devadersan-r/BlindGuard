@echo off
title BlindGuard - First-Time Setup
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\setup-blindguard.ps1" %*
if errorlevel 1 (
    echo.
    echo Setup encountered an error. Review the message above or see docs\TROUBLESHOOTING.md.
    pause
    exit /b 1
)
echo.
pause
