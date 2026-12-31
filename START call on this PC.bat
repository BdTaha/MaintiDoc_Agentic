@echo off
title MaintiDoc
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start_all.ps1" -CallsOnly
echo.
pause
