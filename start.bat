@echo off
title ChessTutor - Grandmaster Game Review & Analysis
cd /d "%~dp0"

echo ========================================================
echo  ChessTutor - One-Click Launcher
echo ========================================================
echo.

:: Clear any stale process locking port 8000
for /f "tokens=5" %%a in ('netstat -aon ^| findstr ":8000" ^| findstr "LISTENING"') do (
    if not "%%a"=="0" (
        echo Releasing port 8000 from lingering process PID %%a...
        taskkill /F /PID %%a >nul 2>&1
    )
)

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
