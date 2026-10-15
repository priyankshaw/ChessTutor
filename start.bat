@echo off
title ChessTutor - Grandmaster Game Review & Analysis
cd /d "%~dp0"

echo ========================================================
echo  ChessTutor - One-Click Launcher
echo ========================================================
echo.

:: Run launcher with automatic healthcheck & browser opener
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" run.py
) else (
    python run.py
)

if %ERRORLEVEL% neq 0 (
    echo.
    echo [ERROR] ChessTutor stopped unexpectedly or Python is not available.
    pause
)
