param(
    [Parameter(Mandatory = $true)][string]$Root,
    [Parameter(Mandatory = $true)][string]$PythonCommand
)

$ErrorActionPreference = "Stop"
$backendDir = Join-Path $Root "Chat Model"
$frontendDir = Join-Path $Root "V1.0\cad-assembly-viewer"
$processes = @()

function Stop-ProcessTree {
    param([int]$ProcessId)

    $children = Get-CimInstance Win32_Process -Filter "ParentProcessId = $ProcessId" -ErrorAction SilentlyContinue
    foreach ($child in $children) {
        Stop-ProcessTree -ProcessId $child.ProcessId
    }
    Stop-Process -Id $ProcessId -Force -ErrorAction SilentlyContinue
}

function Stop-SessionProcesses {
    foreach ($process in $processes) {
        if ($null -ne $process -and -not $process.HasExited) {
            Stop-ProcessTree -ProcessId $process.Id
        }
    }

    foreach ($port in @(8000, 3000, 8730)) {
        $connections = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
        foreach ($connection in $connections) {
            Stop-Process -Id $connection.OwningProcess -Force -ErrorAction SilentlyContinue
        }
    }
}

function Wait-Http {
    param([string]$Url, [int]$TimeoutSeconds)

    $deadline = (Get-Date).AddSeconds($TimeoutSeconds)
    while ((Get-Date) -lt $deadline) {
        try {
            $response = Invoke-WebRequest -Uri $Url -UseBasicParsing -TimeoutSec 2
            if ($response.StatusCode -eq 200) { return $true }
        } catch {
            Start-Sleep -Milliseconds 500
        }
    }
    return $false
}

Set-Location $frontendDir
if (-not (Test-Path "node_modules")) {
    Write-Host "[INFO] Installing frontend dependencies..." -ForegroundColor Yellow
    & pnpm install
    if ($LASTEXITCODE -ne 0) { throw "Frontend dependency installation failed." }
}

foreach ($port in @(8000, 3000, 8730)) {
    $connections = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
    foreach ($connection in $connections) {
        Stop-Process -Id $connection.OwningProcess -Force -ErrorAction SilentlyContinue
    }
}

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  GenCAD-AI Local Session" -ForegroundColor Cyan
Write-Host "============================================"

try {
    Write-Host "[1/3] Starting local CAD/LLM backend..."
    Set-Location $backendDir
    $pythonFile = if ($PythonCommand -eq "py") { "py.exe" } else { "python.exe" }
    $backend = Start-Process -FilePath $pythonFile -ArgumentList "-m uvicorn llm_server:app --host 127.0.0.1 --port 8000" -WorkingDirectory $backendDir -PassThru -NoNewWindow
    $processes += $backend

    if (-not (Wait-Http -Url "http://127.0.0.1:8000/health" -TimeoutSeconds 60)) {
        throw "Backend did not become ready on http://127.0.0.1:8000"
    }
    Write-Host "[OK] Backend is ready: http://127.0.0.1:8000" -ForegroundColor Green

    Write-Host "[2/3] Starting GenCAD frontend..."
    Set-Location $frontendDir
    $env:CAD_DATA_ROOT = Join-Path $frontendDir "data"
    $env:NEXT_PUBLIC_APP_URL = "http://localhost:3000"
    $env:GOOGLE_REDIRECT_URI = "http://localhost:3000/api/auth/google/callback"
    if (Test-Path "C:\FreeCAD\bin\freecadcmd.exe") {
        $env:FREECAD_CMD = "C:\FreeCAD\bin\freecadcmd.exe"
        $env:GENCAD_FREECAD_CMD = "C:\FreeCAD\bin\freecadcmd.exe"
    }
    $frontend = Start-Process -FilePath "pnpm.cmd" -ArgumentList "run dev --hostname 127.0.0.1 --port 3000" -WorkingDirectory $frontendDir -PassThru -NoNewWindow
    $processes += $frontend

    if (-not (Wait-Http -Url "http://127.0.0.1:3000" -TimeoutSeconds 60)) {
        throw "Frontend did not become ready on http://127.0.0.1:3000"
    }
    Write-Host "[OK] Frontend is ready: http://127.0.0.1:3000" -ForegroundColor Green

    Write-Host "[3/3] Opening GenCAD-AI in the default browser..."
    Start-Process "http://localhost:3000"

    Write-Host ""
    Write-Host "GenCAD-AI is running in this terminal session." -ForegroundColor Green
    Write-Host "Backend:  http://127.0.0.1:8000"
    Write-Host "Frontend: http://127.0.0.1:3000"
    Write-Host "Type EXIT and press Enter, or press Ctrl+C, to terminate the session."

    while ($true) {
        $command = Read-Host "GenCAD-AI"
        if ($command.Trim().ToUpperInvariant() -eq "EXIT") { break }
        if (-not [string]::IsNullOrWhiteSpace($command)) {
            Write-Host "Unknown command. Type EXIT to stop GenCAD-AI." -ForegroundColor Yellow
        }
    }
}
finally {
    Write-Host "" 
    Write-Host "Stopping GenCAD-AI processes..." -ForegroundColor Yellow
    Stop-SessionProcesses
    Write-Host "GenCAD-AI session closed." -ForegroundColor Green
}
