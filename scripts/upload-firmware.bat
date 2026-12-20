@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "INTERACTIVE="
if "%~1"=="" set "INTERACTIVE=1"
set "RESULT=1"
set "PROJECT=%~dp0..\hardware\esp32\IoT_Attendance_System"
set "PIO=%USERPROFILE%\.platformio\penv\Scripts\pio.exe"
set "PLATFORMIO_SETTING_ENABLE_TELEMETRY=no"

if not exist "%PIO%" (
    where pio.exe >nul 2>&1 || (
        echo [ERROR] Khong tim thay PlatformIO. Hay cai PlatformIO IDE trong VS Code.
        goto finish
    )
    set "PIO=pio.exe"
)

if defined INTERACTIVE goto list
if /i "%~1"=="--list" goto list
set "UPLOAD_COM=%~1"
goto validate

:list
echo === DANH SACH CONG COM ===
"%PIO%" device list
if errorlevel 1 goto finish
if not defined INTERACTIVE exit /b 0
echo Chon cong USB cua ESP32-S3. Dong Serial Monitor truoc khi nap.
echo Nhan R de quet lai, hoac nhan Enter de thoat.

:prompt
set "UPLOAD_COM="
set /p "UPLOAD_COM=Nhap cong COM (vi du COM5): "
if not defined UPLOAD_COM exit /b 0
set UPLOAD_COM | findstr /i /x "UPLOAD_COM=R" >nul && goto list

:validate
set UPLOAD_COM | findstr /i /r /x "UPLOAD_COM=COM[0-9][0-9]*" >nul || goto usage

echo Dang bien dich va nap firmware ESP32-S3 qua %UPLOAD_COM%...
"%PIO%" run --project-dir "%PROJECT%" --environment esp32-s3-n16r8 --target upload --upload-port "%UPLOAD_COM%"
set "RESULT=%errorlevel%"
if "%RESULT%"=="0" (
    echo [OK] Nap firmware thanh cong.
) else (
    echo [ERROR] Nap firmware that bai. Xem chi tiet loi o tren.
)
goto finish

:usage
echo [ERROR] Cong khong hop le. Vi du: COM5
if defined INTERACTIVE goto prompt
exit /b 2

:finish
if defined INTERACTIVE pause
exit /b %RESULT%
