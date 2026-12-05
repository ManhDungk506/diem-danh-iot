@echo off
title Attendance System - Backend Server (FastAPI)
echo ===================================================
echo KHOI DONG BACKEND SERVER FASTAPI & AI VISION
echo ===================================================

cd /d "%~dp0\..\backend"

if not exist "venv\Scripts\activate.bat" (
    echo [ERROR] Khong tim thay moi truong venv. Vui long chay: python -m venv venv
    pause
    exit /b
)

call venv\Scripts\activate.bat

echo Dang kiem tra va khoi tao co so du lieu...
python -m app.db.init_db

echo Dang khoi dong Uvicorn Server tai http://localhost:8000 ...
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload

pause
