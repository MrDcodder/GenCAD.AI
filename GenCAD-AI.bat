@echo off
setlocal EnableExtensions
cd /d "%~dp0"

set "ROOT=%~dp0"
set "ROOT=%ROOT:~0,-1%"

title GenCAD-AI

:: ============================================================================
:: Environment configuration
:: ============================================================================

:: Directory containing the local Qwen GGUF model file
if not defined GENCAD_MODEL_DIR (
    set "GENCAD_MODEL_DIR=%ROOT%\Chat Model\models"
)

:: Path to FreeCADCmd.exe
if not defined GENCAD_FREECAD_CMD (
    set "GENCAD_FREECAD_CMD=C:\FreeCAD\bin\FreeCADCmd.exe"
)

:: FreeCAD Python module path
if not defined FREECAD_BIN (
    set "FREECAD_BIN=C:\FreeCAD\bin"
)

:: Output directory for generated CAD models
if not defined GENCAD_OUTPUT_DIR (
    set "GENCAD_OUTPUT_DIR=%ROOT%\Chat Model\generated_models"
)

echo [INFO] GENCAD_MODEL_DIR=%GENCAD_MODEL_DIR%
echo [INFO] GENCAD_FREECAD_CMD=%GENCAD_FREECAD_CMD%
echo [INFO] GENCAD_OUTPUT_DIR=%GENCAD_OUTPUT_DIR%

:: Verify Qwen model exists
if not exist "%GENCAD_MODEL_DIR%\*.gguf" (
    echo [WARNING] No GGUF model found in %GENCAD_MODEL_DIR%
    echo         Qwen model will not be available until a .gguf file is placed there.
)

:: Verify Python is available
where py >nul 2>&1
if errorlevel 1 (
    where python >nul 2>&1
    if errorlevel 1 (
        echo [ERROR] Python was not found on PATH.
        pause
        exit /b 1
    )
    set "PYTHON_CMD=python"
) else (
    set "PYTHON_CMD=py"
)

:: Verify pnpm is available
where pnpm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] pnpm was not found on PATH.
    echo Install it with: npm install -g pnpm
    pause
    exit /b 1
)

echo.
echo [1/2] Starting managed CUDA Qwen + GenCAD session...

where pwsh.exe >nul 2>&1
if errorlevel 1 (
    set "POWERSHELL=powershell.exe"
) else (
    set "POWERSHELL=pwsh.exe"
)

"%POWERSHELL%" -NoProfile -ExecutionPolicy Bypass -File "%~dp0GenCAD-AI.ps1" -Root "%ROOT%" -PythonCommand "%PYTHON_CMD%"

exit /b %errorlevel%