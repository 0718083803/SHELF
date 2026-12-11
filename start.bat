@echo off
setlocal
cd /d "%~dp0"

if not exist "backend\.env" (
  echo [SHELF] Missing backend\.env
  echo Copy backend\.env.example to backend\.env and add your CAIMEX_API_KEY.
  pause
  exit /b 1
)

if not exist "frontend\dist\index.html" (
  echo [SHELF] Frontend build not found. Building now...
  pushd frontend
  call npm install
  call npm run build
  popd
  if not exist "frontend\dist\index.html" (
    echo [SHELF] Frontend build failed. Install Node.js 20+ and run this file again.
    pause
    exit /b 1
  )
)

echo [SHELF] Starting server at http://127.0.0.1:8000
start "SHELF server" /D "%~dp0backend" cmd /k py -m uvicorn app.main:app --host 127.0.0.1 --port 8000
timeout /t 3 /nobreak >nul
start "" http://127.0.0.1:8000
endlocal
