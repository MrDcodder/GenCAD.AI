@echo off
setlocal

set "APP_DIR=%~dp0"
cd /d "%APP_DIR%"

title CAD Assembly Workspace - Typecheck

where pnpm >nul 2>&1
if errorlevel 1 (
    echo [ERROR] pnpm was not found on your PATH.
    pause
    exit /b 1
)

echo Running TypeScript check...
echo.

call pnpm exec tsc --noEmit --pretty false

if errorlevel 1 (
    echo.
    echo [FAILED] Type errors found.
) else (
    echo.
    echo [OK] No type errors.
)

echo.
pause
