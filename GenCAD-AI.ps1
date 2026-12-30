param(
    [Parameter(Mandatory = $true)][string]$Root,
    [Parameter(Mandatory = $false)][string]$PythonCommand = "python"
)

$ErrorActionPreference = "Stop"
$frontendDir = Join-Path $Root "gencad.ai_UI"
$llamaDir = Join-Path $Root "llama-b13683-bin-win-cuda-12.4-x64"
$modelPath = Join-Path $Root "Chat Model\models\qwen2.5-coder-7b-instruct-q4_k_m.gguf"
$qwenServer = Join-Path $llamaDir "llama-server.exe"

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
    foreach ($port in @(8000, 8730)) {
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

trap {
    Stop-SessionProcesses
    break
}

Clear-Host
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  GenCAD-AI Local Session" -ForegroundColor Cyan
Write-Host "============================================"

# Check if frontend directory exists
if (-not (Test-Path -LiteralPath $frontendDir)) {
    Write-Host "[ERROR] Frontend directory not found at $frontendDir" -ForegroundColor Red
    Write-Host "Cannot start GenCAD.AI without the frontend." -ForegroundColor Red
    return
}

try {
    if (-not (Test-Path -LiteralPath $frontendDir)) { throw "Frontend directory not found: $frontendDir" }
    if (-not (Test-Path -LiteralPath $modelPath)) { throw "Qwen GGUF model not found: $modelPath" }
    if (-not (Test-Path -LiteralPath $qwenServer)) { throw "llama.cpp server not found: $qwenServer" }

    $qwenHealthy = Wait-Http -Url "http://127.0.0.1:8080/health" -TimeoutSeconds 2
    if ($qwenHealthy) {
        Write-Host "[1/3] Qwen 2.5 Coder already running on port 8080" -ForegroundColor Green
    } else {
        Write-Host "[1/3] Starting Qwen 2.5 Coder on CUDA..." -ForegroundColor Green
        $qwen = Start-Process -FilePath $qwenServer -ArgumentList @(
            "-m", "`"$modelPath`"",
            "--host", "127.0.0.1",
            "--port", "8080",
            "--ctx-size", "4096",
            "--n-gpu-layers", "999",
            "--threads", "6"
        ) -WorkingDirectory $llamaDir -PassThru -WindowStyle Hidden
        $processes += $qwen

        if (-not (Wait-Http -Url "http://127.0.0.1:8080/health" -TimeoutSeconds 90)) {
            throw "Qwen llama.cpp server did not become ready on port 8080."
        }
    }
    Write-Host "[OK] Qwen CUDA server ready on port 8080" -ForegroundColor Green

    $appHealthy = Wait-Http -Url "http://127.0.0.1:3000/api/health" -TimeoutSeconds 2
    if ($appHealthy) {
        Write-Host "[2/3] GenCAD.AI already running on port 3000" -ForegroundColor Green
    } else {
        Write-Host "[2/3] Starting GenCAD.AI web server..." -ForegroundColor Green
        $app = Start-Process -FilePath "pnpm.cmd" -ArgumentList "run dev" -WorkingDirectory $frontendDir -PassThru -NoNewWindow
        $processes += $app

        if (-not (Wait-Http -Url "http://127.0.0.1:3000/api/health" -TimeoutSeconds 60)) {
            throw "GenCAD.AI web server did not become ready on port 3000."
        }
    }
    Write-Host "[OK] GenCAD.AI ready on port 3000" -ForegroundColor Green

# Open the browser to the UI
Write-Host "[3/3] Opening GenCAD.AI in the default browser..." -ForegroundColor Green
Start-Process "http://127.0.0.1:3000"

Write-Host "" -ForegroundColor Cyan
Write-Host "=== GenCAD.AI Session Started ===" -ForegroundColor Green
Write-Host "Qwen: http://127.0.0.1:8080" -ForegroundColor Yellow
Write-Host "App:  http://127.0.0.1:3000" -ForegroundColor Yellow
Write-Host "Type EXIT to stop Qwen and the application server." -ForegroundColor Green
Write-Host "" -ForegroundColor Cyan

# Main session loop
while ($true) {
    $command = Read-Host "GenCAD-AI"
    if ($command.Trim().ToUpperInvariant() -eq "EXIT") { break }
    if (-not [string]::IsNullOrWhiteSpace($command)) {
        Write-Host "Unknown command. Type EXIT to stop GenCAD-AI." -ForegroundColor Yellow
    }
}

} finally {
    Write-Host "" -ForegroundColor Yellow
    Write-Host "Stopping GenCAD.AI session..." -ForegroundColor Yellow
    Stop-SessionProcesses
    Write-Host "GenCAD.AI, Qwen, and application processes stopped." -ForegroundColor Green
}