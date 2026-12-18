@echo off
title BlindGuard Launcher
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-blindguard.ps1"
if errorlevel 1 (
    echo.
    echo BlindGuard failed to start. Review the error message above.
    pause
    exit /b 1
)
echo.
echo Leave BlindGuard running in the background. Run scripts\stop-blindguard.ps1 to stop.
pause
