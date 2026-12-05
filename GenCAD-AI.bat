@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "ROOT=%~dp0"
set "ROOT=%ROOT:~0,-1%"

title GenCAD-AI

where pnpm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] pnpm was not found on PATH.
    echo Install it with: npm install -g pnpm
    pause
    exit /b 1
)

where py >nul 2>&1
if not errorlevel 1 (
    set "PYTHON_CMD=py"
) else (
    where python >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python was not found on PATH.
        pause
        exit /b 1
    )
    set "PYTHON_CMD=python"
)

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0GenCAD-AI.ps1" -Root "%ROOT%" -PythonCommand "%PYTHON_CMD%"

if errorlevel 1 (
    echo.
    echo [ERROR] GenCAD-AI stopped because a service did not start successfully.
    pause
)

exit /b 0
