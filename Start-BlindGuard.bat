@echo off
title BlindGuard Launcher
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-blindguard.ps1" %*
if errorlevel 1 (
    echo.
    echo BlindGuard failed to start. Review the error above or see docs\TROUBLESHOOTING.md.
    pause
    exit /b 1
)
echo.
echo BlindGuard is running in the background. Double-click Stop-BlindGuard.bat to stop it.
pause
