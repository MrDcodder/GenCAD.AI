@echo off
setlocal

set "ROOT=C:\Users\Gamer\Documents\project\GenCAD"
set "BACKEND_DIR=%ROOT%\Chat Model"
set "FRONTEND_DIR=%ROOT%\V1.0\cad-assembly-viewer"

where py >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py"
) else (
    set "PYTHON_CMD=python"
)

where pnpm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] pnpm not found. Install it with:
    echo   npm install -g pnpm
    pause
    exit /b 1
)

rem --- clean stale ports ---
powershell -NoProfile -ExecutionPolicy Bypass -Command "$conns = Get-NetTCPConnection -LocalPort 8000,3000 -ErrorAction SilentlyContinue; if ($conns) { $conns | ForEach-Object { try { Stop-Process -Id $_.OwningProcess -Force -ErrorAction Stop } catch {} } }"

echo [1/3] Starting backend from Chat Model...
start "Local CAD Backend" cmd /k "cd /d ""%BACKEND_DIR%"" && %PYTHON_CMD% -m uvicorn llm_server:app --host 127.0.0.1 --port 8000"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$deadline = (Get-Date).AddSeconds(45); while ((Get-Date) -lt $deadline) { try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:8000/health' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {} ; Start-Sleep -Milliseconds 500 } ; exit 1"
if errorlevel 1 (
    echo [ERROR] Backend did not become ready on http://127.0.0.1:8000
    pause
    exit /b 1
)

echo [OK] Backend is running.

echo [2/3] Starting frontend from cad-assembly-viewer...
start "CAD Frontend" cmd /k "cd /d ""%FRONTEND_DIR%"" && set "CAD_DATA_ROOT=%FRONTEND_DIR%\data" && pnpm install && pnpm run dev --hostname 127.0.0.1 --port 3000"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$deadline = (Get-Date).AddSeconds(45); while ((Get-Date) -lt $deadline) { try { $r = Invoke-WebRequest -Uri 'http://127.0.0.1:3000' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { exit 0 } } catch {} ; Start-Sleep -Milliseconds 500 } ; exit 1"
if errorlevel 1 (
    echo [ERROR] Frontend did not become ready on http://127.0.0.1:3000
    pause
    exit /b 1
)

echo [OK] Frontend is running.

echo [3/3] Opening the app in your default browser...
start "" http://127.0.0.1:3000

echo.
echo ============================================
echo Local CAD app is ready.
echo Backend:  http://127.0.0.1:8000
echo Frontend: http://127.0.0.1:3000
echo ============================================
echo.
echo Press any key to stop the app windows.
pause >nul

rem --- stop background processes on exit ---
powershell -NoProfile -ExecutionPolicy Bypass -Command "$conns = Get-NetTCPConnection -LocalPort 8000,3000 -ErrorAction SilentlyContinue; if ($conns) { $conns | ForEach-Object { try { Stop-Process -Id $_.OwningProcess -Force -ErrorAction Stop } catch {} } }"

exit /b 0
