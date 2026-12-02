@echo off
setlocal
cd /d "%~dp0"
title SRT Video Studio - Windows

where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.12 or newer was not found.
  echo Install Python from https://www.python.org/downloads/ and enable Add Python to PATH.
  pause
  exit /b 1
)

where ffmpeg >nul 2>nul
if errorlevel 1 (
  echo FFmpeg was not found in PATH.
  echo Install FFmpeg and add its bin folder to PATH, then reopen this launcher.
  pause
  exit /b 1
)

echo Installing or checking Python dependencies...
python -m pip install -r requirements.txt
if errorlevel 1 (
  echo Dependency installation failed.
  pause
  exit /b 1
)

echo.
echo Starting SRT Video Studio...
start "" http://127.0.0.1:8000
python -m uvicorn server:app --host 127.0.0.1 --port 8000
pause
