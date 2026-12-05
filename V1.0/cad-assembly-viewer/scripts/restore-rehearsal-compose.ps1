param(
    [string]$BackupDir,
    [string]$ProjectName = "gencad-rehearse"
)

$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $projectRoot

if (-not (Test-Path ".env")) { throw "Missing .env." }

if ([string]::IsNullOrWhiteSpace($BackupDir)) {
    $latest = Get-ChildItem (Join-Path $projectRoot "backups") -Directory |
        Sort-Object Name -Descending |
        Select-Object -First 1
    if (-not $latest) { throw "No backup directories found." }
    $BackupDir = $latest.Name
}

$resolvedBackup = if ([IO.Path]::IsPathRooted($BackupDir)) { $BackupDir } else { Join-Path (Join-Path $projectRoot "backups") $BackupDir }
$resolvedBackup = Resolve-Path $resolvedBackup

foreach ($required in @("manifest.json", "postgres.dump", "minio")) {
    if (-not (Test-Path (Join-Path $resolvedBackup $required))) {
        throw "Backup contents are incomplete: missing $required"
    }
}

$envLines = Get-Content ".env"
$envValues = @{}
foreach ($line in $envLines) {
    if ($line -match '^([^#][^=]*)=(.*)$') {
        $envValues[$Matches[1].Trim()] = $Matches[2].Trim()
    }
}

foreach ($name in @("POSTGRES_DB", "POSTGRES_USER", "POSTGRES_PASSWORD", "MINIO_ROOT_USER", "MINIO_ROOT_PASSWORD", "MINIO_ACCESS_KEY", "MINIO_SECRET_KEY", "MINIO_BUCKET", "GENCAD_DATA_ENCRYPTION_KEY")) {
    if (-not $envValues.ContainsKey($name) -or [string]::IsNullOrWhiteSpace($envValues[$name])) {
        throw "Missing required .env value: $name"
    }
}

$rehearsalEnv = Join-Path ([IO.Path]::GetTempPath()) "$ProjectName.env"
$overrides = @{
    APP_DOMAIN = "localhost:80"
    APP_BIND_ADDRESS = "127.0.0.1"
    APP_HTTP_PORT = "3310"
    APP_HTTPS_PORT = "3444"
    POSTGRES_PORT = "5433"
    MINIO_PORT = "9002"
    MINIO_CONSOLE_PORT = "9003"
}

$keysSeen = @{}
$outputLines = foreach ($line in $envLines) {
    if ($line -match '^([^#][^=]*)=(.*)$') {
        $key = $Matches[1].Trim()
        if ($overrides.ContainsKey($key)) {
            $keysSeen[$key] = $true
            "$key=$($overrides[$key])"
        } else {
            $line
        }
    } elseif ($line.Trim()) {
        $line
    }
}
foreach ($key in $overrides.Keys) {
    if (-not $keysSeen.ContainsKey($key)) { $outputLines += "$key=$($overrides[$key])" }
}
[IO.File]::WriteAllLines($rehearsalEnv, $outputLines, [Text.UTF8Encoding]::new($false))

$compose = @("compose", "-p", $ProjectName, "--env-file", $rehearsalEnv)

Write-Output "Starting isolated restore rehearsal: $ProjectName"
& docker @compose up -d postgres minio minio-init
if ($LASTEXITCODE -ne 0) { throw "Could not start rehearsal dependencies." }

$deadline = (Get-Date).AddSeconds(60)
do {
    Start-Sleep -Milliseconds 500
    $postgresContainer = docker @compose ps -q postgres
    $pgReady = $false
    if ($postgresContainer) {
        $health = docker inspect $postgresContainer --format '{{.State.Health.Status}}'
        $pgReady = $health -eq "healthy"
    }
} while (-not $pgReady -and (Get-Date) -lt $deadline)
if (-not $pgReady) { throw "PostgreSQL rehearsal service did not become ready." }

$containerDumpPath = "/tmp/gencad-rehearsal.dump"
& docker @compose cp (Join-Path $resolvedBackup "postgres.dump") "postgres:$containerDumpPath"
if ($LASTEXITCODE -ne 0) { throw "Could not copy PostgreSQL dump into rehearsal." }
& docker @compose exec -T postgres pg_restore -U $envValues["POSTGRES_USER"] -d $envValues["POSTGRES_DB"] --clean --if-exists --no-owner --no-privileges $containerDumpPath
if ($LASTEXITCODE -ne 0) { throw "PostgreSQL restore rehearsal failed." }
& docker @compose exec -T postgres rm -f $containerDumpPath

$network = docker @compose ps -q minio
if (-not $network) { throw "Rehearsal MinIO container is not running." }
$networkName = docker inspect $network --format '{{range $k, $v := .NetworkSettings.Networks}}{{$k}}{{end}}'
$minioDir = Join-Path $resolvedBackup "minio"
$bucket = $envValues["MINIO_BUCKET"]
$shellCommand = "mc alias set local http://minio:9000 '$($envValues['MINIO_ROOT_USER'])' '$($envValues['MINIO_ROOT_PASSWORD'])' >/dev/null && mc mirror --overwrite --remove /backup local/$bucket"
docker run --rm --network $networkName -v "${minioDir}:/backup" cad-assembly-viewer-minio-init:latest /bin/sh -c $shellCommand
if ($LASTEXITCODE -ne 0) { throw "MinIO restore rehearsal failed." }

$auditArchive = Join-Path $resolvedBackup "audit.tar.gz"
if (Test-Path $auditArchive) {
    & docker @compose run --rm --no-deps -T --volume "${auditArchive}:/tmp/audit.tar.gz:ro" app sh -c 'mkdir -p /app/data && tar -C /app/data -xzf /tmp/audit.tar.gz'
    if ($LASTEXITCODE -ne 0) { throw "Audit restore rehearsal failed." }
}

& docker @compose up -d --build app proxy
if ($LASTEXITCODE -ne 0) { throw "Could not start rehearsal app and proxy." }

$deadline = (Get-Date).AddSeconds(90)
do {
    Start-Sleep -Milliseconds 500
    try {
        $ready = Invoke-RestMethod -Uri "http://127.0.0.1:3310/api/ready" -TimeoutSec 3
        $readyOk = $true
    } catch {
        $readyOk = $false
    }
} while (-not $readyOk -and (Get-Date) -lt $deadline)
if (-not $readyOk) { throw "Rehearsal app did not become ready." }

$userCount = & docker @compose exec -T postgres psql -U $envValues["POSTGRES_USER"] -d $envValues["POSTGRES_DB"] -tAc "select count(*) from gencad_users;"
$userCount = $userCount.Trim()

Write-Output "Restore rehearsal passed."
Write-Output "Project: $ProjectName"
Write-Output "App: http://127.0.0.1:3310"
Write-Output "PostgreSQL users restored: $userCount"
Write-Output "The rehearsal uses isolated volumes and does not modify the live stack."
