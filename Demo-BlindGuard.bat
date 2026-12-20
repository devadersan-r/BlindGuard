@echo off
title BlindGuard - Simulation Demo Mode
cd /d "%~dp0"
echo Note: Launches BlindGuard directly into the Simulation Lab (/simulation).
echo No YOLO model weights, sample videos, or NVIDIA GPU are required to explore the simulation.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start-blindguard.ps1" -OpenPath "/simulation" -DemoMode %*
if errorlevel 1 (
    echo.
    echo BlindGuard demo launcher failed. Double-click Setup-BlindGuard.bat first if not yet installed.
    pause
    exit /b 1
)
echo.
echo Simulation Lab is open. Double-click Stop-BlindGuard.bat when finished.
pause
