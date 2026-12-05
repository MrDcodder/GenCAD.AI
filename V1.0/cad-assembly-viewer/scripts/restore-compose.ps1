param(
    [Parameter(Mandatory = $true)][string]$BackupDir,
    [switch]$ConfirmRestore
)

$ErrorActionPreference = "Stop"

if (-not $ConfirmRestore) {
    throw "Restore is destructive. Re-run with -ConfirmRestore after stopping writes and verifying the backup."
}

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $projectRoot

if (-not (Test-Path ".env")) { throw "Missing .env." }

$envValues = @{}
foreach ($line in Get-Content ".env") {
    if ($line -match '^([^#][^=]*)=(.*)$') {
        $envValues[$Matches[1].Trim()] = $Matches[2].Trim()
    }
}

foreach ($name in @("POSTGRES_DB", "POSTGRES_USER", "MINIO_ROOT_USER", "MINIO_ROOT_PASSWORD", "MINIO_BUCKET", "GENCAD_DATA_ENCRYPTION_KEY")) {
    if (-not $envValues.ContainsKey($name) -or [string]::IsNullOrWhiteSpace($envValues[$name])) {
        throw "Missing required .env value: $name"
    }
}

$resolvedBackup = if ([IO.Path]::IsPathRooted($BackupDir)) { $BackupDir } else { Join-Path (Join-Path $projectRoot "backups") $BackupDir }
$resolvedBackup = Resolve-Path $resolvedBackup
if (-not (Test-Path (Join-Path $resolvedBackup "manifest.json"))) { throw "Backup manifest is missing." }

$dumpPath = Join-Path $resolvedBackup "postgres.dump"
$minioDir = Join-Path $resolvedBackup "minio"
$auditArchive = Join-Path $resolvedBackup "audit.tar.gz"
if (-not (Test-Path $dumpPath) -or -not (Test-Path $minioDir)) { throw "Backup contents are incomplete." }

$manifest = Get-Content (Join-Path $resolvedBackup "manifest.json") -Raw | ConvertFrom-Json
if ($manifest.encryptionKeyBackupRequired -ne $true) { throw "Backup manifest is invalid." }

Write-Output "Stopping app and proxy before restore..."
docker compose stop app proxy | Out-Host

Write-Output "Restoring PostgreSQL..."
docker compose exec -T postgres psql -U $envValues["POSTGRES_USER"] -d postgres -c "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname = '$($envValues['POSTGRES_DB'])' AND pid <> pg_backend_pid();" | Out-Host
if ($LASTEXITCODE -ne 0) { throw "Could not terminate PostgreSQL connections to the restore target." }
$containerDumpPath = "/tmp/gencad-restore.dump"
docker compose cp $dumpPath "postgres:$containerDumpPath"
if ($LASTEXITCODE -ne 0) { throw "Copying the PostgreSQL backup into the container failed." }
try {
    docker compose exec -T postgres pg_restore `
        -U $envValues["POSTGRES_USER"] `
        -d $envValues["POSTGRES_DB"] `
        --clean --if-exists --no-owner --no-privileges `
        $containerDumpPath
    if ($LASTEXITCODE -ne 0) { throw "PostgreSQL restore failed." }
} finally {
    docker compose exec -T postgres rm -f $containerDumpPath | Out-Null
}

if (Test-Path $auditArchive) {
    Write-Output "Restoring audit log..."
    docker compose run --rm --no-deps -T `
        --volume "${auditArchive}:/tmp/audit.tar.gz:ro" `
        app sh -c 'mkdir -p /app/data && tar -C /app/data -xzf /tmp/audit.tar.gz'
    if ($LASTEXITCODE -ne 0) { throw "Audit log restore failed." }
}

Write-Output "Restoring MinIO bucket..."
$network = docker compose ps -q minio
if (-not $network) { throw "MinIO container is not running." }
$networkName = docker inspect $network --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}}{{end}}'
$bucket = $envValues["MINIO_BUCKET"]
$shellCommand = "mc alias set local http://minio:9000 '$($envValues['MINIO_ROOT_USER'])' '$($envValues['MINIO_ROOT_PASSWORD'])' >/dev/null && mc mirror --overwrite --remove /backup local/$bucket"
docker run --rm --network $networkName -v "${minioDir}:/backup" cad-assembly-viewer-minio-init:latest /bin/sh -c $shellCommand | Out-Host
if ($LASTEXITCODE -ne 0) { throw "MinIO restore failed." }

Write-Output "Restarting app and proxy..."
docker compose up -d app proxy | Out-Host
Write-Output "Restore completed from: $resolvedBackup"
