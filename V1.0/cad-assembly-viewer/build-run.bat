@echo off
setlocal

set "APP_DIR=%~dp0"
set "CHAT_MODEL_DIR=%APP_DIR%..\..\Chat Model"
cd /d "%APP_DIR%"

title CAD Assembly Workspace - Production

where pnpm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] pnpm was not found on your PATH.
    pause
    exit /b 1
)

where py >nul 2>&1
if errorlevel 1 (
    set "PYTHON_CMD=python"
) else (
    set "PYTHON_CMD=py"
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$tcp = Get-NetTCPConnection -LocalPort 8000 -ErrorAction SilentlyContinue; if ($tcp) { foreach ($c in $tcp) { try { Stop-Process -Id $c.OwningProcess -Force -ErrorAction Stop; Write-Host 'killed ' $c.OwningProcess } catch {} } }"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$tcp = Get-NetTCPConnection -LocalPort 3000 -ErrorAction SilentlyContinue; if ($tcp) { foreach ($c in $tcp) { try { Stop-Process -Id $c.OwningProcess -Force -ErrorAction Stop; Write-Host 'killed ' $c.OwningProcess } catch {} } }"

if not exist "node_modules" (
    echo [INFO] node_modules not found. Installing dependencies...
    call pnpm install
    if errorlevel 1 (
        echo [ERROR] Dependency installation failed.
        pause
        exit /b 1
    )
    echo.
)

echo Building for production...
echo.

call pnpm build
if errorlevel 1 (
    echo.
    echo [ERROR] Build failed. Server not started.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   Production server
echo   Backend: http://localhost:8000
echo   App:     http://localhost:3000
echo ============================================
echo Starting local LLM backend and production UI...
echo.

start "Local LLM API" cmd /c "cd /d "%CHAT_MODEL_DIR%" && %PYTHON_CMD% -m uvicorn llm_server:app --host 127.0.0.1 --port 8000"

powershell -NoProfile -ExecutionPolicy Bypass -Command "$deadline=(Get-Date).AddSeconds(60); while((Get-Date) -lt $deadline){ try { $r=Invoke-WebRequest -Uri 'http://127.0.0.1:8000/health' -UseBasicParsing -TimeoutSec 2; if ($r.StatusCode -eq 200) { break } } catch {} ; Start-Sleep -Milliseconds 500 }; if ((Get-Date) -ge $deadline) { Write-Error 'Local LLM backend did not become ready in time.'; exit 1 }"
if errorlevel 1 (
    echo [ERROR] Local LLM backend did not start successfully.
    pause
    exit /b 1
)

echo [OK] Local backend is ready.

start "" /b powershell -NoProfile -WindowStyle Hidden -Command "$deadline=(Get-Date).AddSeconds(120); while((Get-Date) -lt $deadline){ try{ $c=New-Object Net.Sockets.TcpClient('127.0.0.1',3000); $c.Close(); Start-Process 'http://localhost:3000'; exit 0 }catch{ Start-Sleep -Milliseconds 400 } }"

call pnpm start

echo.
pause
