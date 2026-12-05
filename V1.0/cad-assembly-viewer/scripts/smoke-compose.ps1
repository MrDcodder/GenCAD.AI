$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $projectRoot

$requiredContainers = @("postgres", "minio", "app", "proxy")
foreach ($service in $requiredContainers) {
    $containerId = docker compose ps -q $service
    if (-not $containerId) { throw "Required service is not running: $service" }
}

$postgres = docker compose exec -T postgres pg_isready -U gencad -d gencad
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL smoke check failed." }

$minio = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 http://127.0.0.1:9000/minio/health/live
if ($minio.StatusCode -ne 200) { throw "MinIO smoke check failed." }

$health = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 http://localhost:3000/api/health
if ($health.StatusCode -ne 200) { throw "App health smoke check failed." }

$ready = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 http://localhost:3000/api/ready
if ($ready.StatusCode -ne 200) { throw "App readiness smoke check failed." }

$signin = Invoke-WebRequest -UseBasicParsing -TimeoutSec 10 http://localhost:3000/signin
if ($signin.StatusCode -ne 200) { throw "Sign-in route smoke check failed." }

$chatBody = '{"prompt":"Create a plate"}'
try {
    Invoke-WebRequest -UseBasicParsing -Method Post -TimeoutSec 10 `
        -Uri http://localhost:3000/api/chat `
        -ContentType 'application/json' `
        -Body $chatBody | Out-Null
    throw "Unauthenticated chat unexpectedly returned success."
} catch {
    $statusCode = $_.Exception.Response.StatusCode.value__
    if ($statusCode -ne 401) { throw "Chat authorization smoke check failed: HTTP $statusCode" }
}

Write-Output "Compose smoke checks passed."
