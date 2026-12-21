@echo off
setlocal
title Attendance System - Local API for reader tunnel
cd /d "%~dp0..\backend" || exit /b 1
if not exist "venv\Scripts\python.exe" (
    echo [ERROR] Missing backend virtual environment. See README.md.
    exit /b 1
)
echo [INFO] Starting local API only. The reader proxy and tunnel are separate.
"venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --no-proxy-headers
exit /b %errorlevel%
