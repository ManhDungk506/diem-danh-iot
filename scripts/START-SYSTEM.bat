@echo off
setlocal
cd /d "%~dp0.." || exit /b 1
if not exist "backend\venv\Scripts\python.exe" (
    echo [ERROR] Missing backend\venv. See README.md.
    exit /b 1
)
"backend\venv\Scripts\python.exe" -u -X utf8 scripts\system_launcher.py %*
set "RESULT=%errorlevel%"
if not "%RESULT%"=="0" if "%~1"=="" pause
exit /b %RESULT%
