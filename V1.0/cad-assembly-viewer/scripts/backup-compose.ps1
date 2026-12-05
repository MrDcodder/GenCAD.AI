$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $projectRoot

if (-not (Test-Path ".env")) {
    throw "Missing .env. Run scripts/init-compose.ps1 first."
}

$envValues = @{}
foreach ($line in Get-Content ".env") {
    if ($line -match '^([^#][^=]*)=(.*)$') {
        $envValues[$Matches[1].Trim()] = $Matches[2].Trim()
    }
}

foreach ($name in @("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD", "MINIO_ROOT_USER", "MINIO_ROOT_PASSWORD", "MINIO_BUCKET", "GENCAD_DATA_ENCRYPTION_KEY")) {
    if (-not $envValues.ContainsKey($name) -or [string]::IsNullOrWhiteSpace($envValues[$name])) {
        throw "Missing required .env value: $name"
    }
}

$timestamp = Get-Date -Format "yyyyMMdd-HHmmss"
$backupRoot = Join-Path $projectRoot "backups"
$backupDir = Join-Path $backupRoot $timestamp
New-Item -ItemType Directory -Path $backupDir -Force | Out-Null

$dumpPath = Join-Path $backupDir "postgres.dump"
$containerDumpPath = "/tmp/gencad-backup-$timestamp.dump"
try {
    docker compose exec -T postgres pg_dump `
        -U $envValues["POSTGRES_USER"] `
        -d $envValues["POSTGRES_DB"] `
        -Fc `
        -f $containerDumpPath
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL dump failed." }
    docker compose cp "postgres:$containerDumpPath" $dumpPath
    if ($LASTEXITCODE -ne 0) { throw "Copying the PostgreSQL dump failed." }
} finally {
    docker compose exec -T postgres rm -f $containerDumpPath | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "Could not remove the temporary PostgreSQL dump." }
}

$auditArchive = Join-Path $backupDir "audit.tar.gz"
$appContainer = docker compose ps -q app | Select-Object -First 1
if (-not $appContainer) { throw "The app service is not running." }
docker exec $appContainer test -f /app/data/audit.jsonl
if ($LASTEXITCODE -eq 0) {
    $containerAuditPath = "/tmp/gencad-audit-$timestamp.tar.gz"
    try {
        docker exec $appContainer tar -C /app/data -czf $containerAuditPath audit.jsonl
        if ($LASTEXITCODE -ne 0) { throw "Audit log backup failed." }
        docker cp "${appContainer}:$containerAuditPath" $auditArchive
        if ($LASTEXITCODE -ne 0) { throw "Copying the audit log backup failed." }
    } finally {
        docker exec $appContainer rm -f $containerAuditPath | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Could not remove the temporary audit archive." }
    }
} elseif ($LASTEXITCODE -ne 1) {
    throw "Could not check for the persisted audit log."
}

$minioDir = Join-Path $backupDir "minio"
New-Item -ItemType Directory -Path $minioDir -Force | Out-Null
$bucket = $envValues["MINIO_BUCKET"]
$network = (docker compose ps -q minio)
if (-not $network) { throw "MinIO container is not running." }

docker run --rm `
    --network (docker inspect $network --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}}{{end}}') `
    -v "${minioDir}:/backup" `
    cad-assembly-viewer-minio-init:latest `
    /bin/sh -c "mc alias set local http://minio:9000 '$($envValues['MINIO_ROOT_USER'])' '$($envValues['MINIO_ROOT_PASSWORD'])' >/dev/null && mc mirror --overwrite local/$bucket /backup" |
    Out-Host
if ($LASTEXITCODE -ne 0) { throw "MinIO mirror failed." }

$dumpSize = (Get-Item $dumpPath).Length
$manifest = [ordered]@{
    createdAt = (Get-Date).ToUniversalTime().ToString("o")
    postgresDump = "postgres.dump"
    postgresDumpBytes = $dumpSize
    minioBucket = $bucket
    minioMirror = "minio"
    auditArchive = "audit.tar.gz"
    encryptionKeyBackupRequired = $true
}
$manifest | ConvertTo-Json -Depth 4 | Set-Content (Join-Path $backupDir "manifest.json") -Encoding UTF8

Write-Output "Backup created: $backupDir"
Write-Output "PostgreSQL dump: $dumpSize bytes"
Write-Output "Encryption key was not copied. Back it up separately and securely."
