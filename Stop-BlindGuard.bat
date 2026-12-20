@echo off
title BlindGuard - Stop Application
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop-blindguard.ps1"
echo.
pause
