@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
if not exist "backend\venv\Scripts\python.exe" (
    echo [ERROR] Missing backend virtual environment. See README.md.
    exit /b 1
)
"backend\venv\Scripts\python.exe" -u -X utf8 scripts\quick_tunnel.py %*
exit /b %errorlevel%
