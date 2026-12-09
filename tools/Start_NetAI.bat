
@echo off
setlocal
title NetAI - Startup Manager
color 0B

set "XAMPP_DIR=D:\xamppp"
set "AI_DIR=D:\NetAI_AI"
set "PYTHON=%AI_DIR%\.venv_qlora\Scripts\python.exe"

echo ==========================================
echo          NETAI STARTUP MANAGER
echo ==========================================
echo.

if not exist "%XAMPP_DIR%\xampp-control.exe" (
    echo [ERROR] XAMPP not found.
    pause
    exit /b 1
)

if not exist "%PYTHON%" (
    echo [ERROR] Python environment not found.
    pause
    exit /b 1
)

if not exist "%AI_DIR%\rag_v4\api.py" (
    echo [ERROR] FastAPI source not found.
    pause
    exit /b 1
)

echo [1/4] Checking Apache...

tasklist /FI "IMAGENAME eq httpd.exe" | find /I "httpd.exe" >nul

if errorlevel 1 (
    start "NetAI Apache" /D "%XAMPP_DIR%" "%XAMPP_DIR%\apache_start.bat"
) else (
    echo Apache is already running.
)

echo [2/4] Checking MySQL...

tasklist /FI "IMAGENAME eq mysqld.exe" | find /I "mysqld.exe" >nul

if errorlevel 1 (
    start "NetAI MySQL" /D "%XAMPP_DIR%" "%XAMPP_DIR%\mysql_start.bat"
) else (
    echo MySQL is already running.
)

echo [3/4] Checking NetAI FastAPI...

powershell -NoProfile -Command "if (Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue) { exit 0 } else { exit 1 }"

if errorlevel 1 (
    start "NetAI FastAPI" /D "%AI_DIR%" "%PYTHON%" rag_v4\api.py
) else (
    echo Port 8000 is already in use.
    echo Checking the existing server.
)

echo [4/4] Checking AI readiness...
echo.

powershell -NoProfile -Command "$ready=$false; for($i=0;$i -lt 60;$i++){try{$r=Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 2 -ErrorAction Stop; if($r.status -eq 'ready' -and $r.model_loaded -eq $true -and $r.success -eq $true -and $r.model -eq 'NetAI-QLoRA-1.5B-v4'){$ready=$true;break}}catch{}; Start-Sleep -Seconds 2}; if($ready){exit 0}else{exit 1}"

if errorlevel 1 (
    echo.
    echo [ERROR] NetAI AI is not ready.
    echo Check the FastAPI window and port 8000.
    pause
    exit /b 1
)

powershell -NoProfile -Command "try { $r=Invoke-WebRequest -Uri 'http://localhost/NetAI/' -UseBasicParsing -TimeoutSec 5 -ErrorAction Stop; exit 0 } catch { exit 1 }"

if errorlevel 1 (
    echo [ERROR] NetAI website is not responding.
    echo Check Apache and XAMPP.
    pause
    exit /b 1
)

echo.
echo ==========================================
echo          NETAI AI IS READY
echo ==========================================
echo.
echo Website: http://localhost/NetAI/
echo API:     http://127.0.0.1:8000/
echo.

start "" "http://localhost/NetAI/"

echo Press any key to close Startup Manager.
pause >nul

endlocal
exit /b 0

