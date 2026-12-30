#requires -Version 5.1
param(
    [Parameter(Mandatory = $false)]
    [string]$OutputDir = "./models",

    [Parameter(Mandatory = $false)]
    [string]$ModelUrl = "https://huggingface.co/bartowski/Qwen2.5-Coder-7B-Instruct-GGUF/resolve/main/Qwen2.5-Coder-7B-Instruct-Q4_K_M.gguf",

    [Parameter(Mandatory = $false)]
    [string]$OutputFile = "Qwen2.5-Coder-7B-Instruct-Q4_K_M.gguf"
)

$ErrorActionPreference = "Stop"

$script:outputDir = Resolve-Path $OutputDir -ErrorAction SilentlyContinue
if (-not $script:outputDir) {
    $script:outputDir = Join-Path (Get-Location) $OutputDir
    New-Item -ItemType Directory -Path $script:outputDir -Force | Out-Null
}

$outputPath = Join-Path $script:outputDir $OutputFile

if (Test-Path $outputPath) {
    $sizeMB = [math]::Round((Get-Item $outputPath).Length / 1MB, 2)
    Write-Host "[OK] Qwen model already exists: $outputPath ($sizeMB MB)" -ForegroundColor Green
    exit 0
}

Write-Host "============================================" -ForegroundColor Cyan
Write-Host "  Downloading Qwen 2.5 Coder 7B (Q4_K_M GGUF)" -ForegroundColor Cyan
Write-Host "============================================" -ForegroundColor Cyan
Write-Host "Output: $outputPath"
Write-Host "URL:    $ModelUrl"
Write-Host ""

# Check available disk space (need ~5 GB free)
$drive = Get-PSDrive -Name (Get-Location).Drive.Name -ErrorAction SilentlyContinue
if ($drive) {
    $freeGB = [math]::Round($drive.Free / 1GB, 2)
    Write-Host "Free disk space: $freeGB GB"
    if ($freeGB -lt 6) {
        Write-Host "[WARNING] Less than 6 GB free. Download may fail." -ForegroundColor Yellow
    }
}

# Try using curl if available, otherwise use .NET WebClient
$curlPath = Get-Command curl -ErrorAction SilentlyContinue
if ($curlPath) {
    Write-Host "Using curl for download..." -ForegroundColor Cyan
    & curl -L -o "$outputPath" -C - "$ModelUrl"
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] curl download failed with exit code $LASTEXITCODE" -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "Using .NET WebClient for download..." -ForegroundColor Cyan
    $client = New-Object System.Net.WebClient
    try {
        # Add resume support by checking existing partial file
        $existingSize = 0
        if (Test-Path "$outputPath.part") {
            $existingSize = (Get-Item "$outputPath.part").Length
        }
        $client.DownloadFile($ModelUrl, "$outputPath.part")
    } finally {
        $client.Dispose()
    }
    Move-Item -Path "$outputPath.part" -Destination $outputPath -Force
}

# Verify
if (-not (Test-Path $outputPath)) {
    Write-Host "[ERROR] Download failed - file not found: $outputPath" -ForegroundColor Red
    exit 1
}

$sizeMB = [math]::Round((Get-Item $outputPath).Length / 1MB, 2)
Write-Host ""
Write-Host "============================================" -ForegroundColor Green
Write-Host "  Download Complete!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green
Write-Host "File:    $outputPath"
Write-Host "Size:    $sizeMB MB"
Write-Host ""
Write-Host "Next steps:" -ForegroundColor Cyan
Write-Host "  1. Install dependencies: pip install -r requirements-desktop.txt"
Write-Host "  2. Start backend: python -m uvicorn llm_server:app --host 127.0.0.1 --port 8000"
Write-Host "  3. Qwen will auto-load on startup (check /health endpoint)"