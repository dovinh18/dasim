@echo off
chcp 65001 >nul
setlocal EnableDelayedExpansion
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo [LOI] Khong tim thay Python trong PATH.
  pause
  exit /b 1
)

where npm >nul 2>nul
if errorlevel 1 (
  echo [LOI] Khong tim thay npm ^(Node.js^) trong PATH.
  pause
  exit /b 1
)

python -c "import uvicorn, fastapi" >nul 2>nul
if errorlevel 1 (
  echo [LOI] Python hien tai chua cai uvicorn/fastapi.
  echo Hay chay: pip install -r requirements.txt
  pause
  exit /b 1
)

if not exist "frontend\node_modules" (
  echo [DASIM] Dang cai dat thu vien frontend ^(lan dau^)...
  call npm --prefix frontend install || (
    echo [LOI] Cai dat frontend that bai.
    pause
    exit /b 1
  )
)

REM Tu dong chon cong trong cho API (uu tien 8765) va UI (uu tien 5173)
set "API_PORT="
for /l %%P in (8765,1,8800) do (
  python -c "import socket; s=socket.socket(); s.bind(('127.0.0.1', %%P)); s.close()" >nul 2>nul && (
    set "API_PORT=%%P"
    goto :got_api_port
  )
)
:got_api_port

set "UI_PORT="
for /l %%P in (5173,1,5200) do (
  python -c "import socket; s=socket.socket(); s.bind(('127.0.0.1', %%P)); s.close()" >nul 2>nul && (
    set "UI_PORT=%%P"
    goto :got_ui_port
  )
)
:got_ui_port

if not "%API_PORT%"=="8765" echo [DASIM] Cong 8765 dang ban, tu dong chuyen API sang cong %API_PORT%.
if not "%UI_PORT%"=="5173" echo [DASIM] Cong 5173 dang ban, tu dong chuyen UI sang cong %UI_PORT%.

echo [DASIM] Dang khoi chay API backend tren cong %API_PORT%...
start "DASIM API (:%API_PORT%)" /D "%~dp0" cmd /k python -X utf8 -m uvicorn server.app:app --host 127.0.0.1 --port %API_PORT%

echo [DASIM] Dang khoi chay giao dien web tren cong %UI_PORT%...
start "DASIM UI (:%UI_PORT%)" /D "%~dp0" cmd /k "set VITE_API_PORT=%API_PORT%&& npm --prefix frontend run dev -- --port %UI_PORT% --strictPort"

echo [DASIM] Dang cho API san sang...
for /l %%i in (1,1,20) do (
  python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:%API_PORT%/api/health', timeout=1)" >nul 2>nul && goto :api_ready
  timeout /t 1 /nobreak >nul
)
:api_ready
start "" "http://localhost:%UI_PORT%"

echo.
echo ============================================================
echo  DASIM da khoi chay!
echo   - Giao dien : http://localhost:%UI_PORT%
echo   - API       : http://127.0.0.1:%API_PORT%
echo  De tat: dong 2 cua so "DASIM API" va "DASIM UI".
echo ============================================================
timeout /t 3 /nobreak >nul
endlocal
