$ErrorActionPreference = "Stop"

$projectRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$envPath = Join-Path $projectRoot ".env"
if (Test-Path $envPath) {
  throw "A .env file already exists. It was not changed. Back it up and edit it manually if needed."
}

$random = [Security.Cryptography.RandomNumberGenerator]::Create()
function New-RandomBytes([int]$Length) {
  $bytes = New-Object byte[] $Length
  $random.GetBytes($bytes)
  return ,$bytes
}
function New-UrlSafeSecret([int]$Length = 32) {
  return [Convert]::ToBase64String((New-RandomBytes $Length)).TrimEnd("=").Replace("+", "-").Replace("/", "_")
}

$postgresPassword = New-UrlSafeSecret
$minioRootPassword = New-UrlSafeSecret
$minioSecretKey = New-UrlSafeSecret
$encryptionKey = [Convert]::ToBase64String((New-RandomBytes 32))
$lines = @(
  "GENCAD_AUTH_BACKEND=local",
  "APP_DOMAIN=localhost:80",
  "APP_BIND_ADDRESS=127.0.0.1",
  "APP_HTTP_PORT=3000",
  "APP_HTTPS_PORT=3443",
  "POSTGRES_DB=gencad",
  "POSTGRES_USER=gencad",
  "POSTGRES_PASSWORD=$postgresPassword",
  "POSTGRES_PORT=5432",
  "MINIO_ROOT_USER=gencad-root",
  "MINIO_ROOT_PASSWORD=$minioRootPassword",
  "MINIO_ACCESS_KEY=gencad-app",
  "MINIO_SECRET_KEY=$minioSecretKey",
  "MINIO_PORT=9000",
  "MINIO_CONSOLE_PORT=9001",
  "MINIO_BUCKET=gencad-user-files",
  "GENCAD_DATA_ENCRYPTION_KEY=$encryptionKey",
  "DATABASE_URL=postgresql://gencad:$postgresPassword@127.0.0.1:5432/gencad",
  "MINIO_ENDPOINT=127.0.0.1:9000",
  "NEXT_PUBLIC_CAD_SERVICE_URL=http://localhost:3000/cad",
  "NEXT_PUBLIC_APP_URL=http://localhost:3000"
)
[IO.File]::WriteAllLines($envPath, $lines, [Text.UTF8Encoding]::new($false))
$random.Dispose()
Write-Output "Created ignored .env with generated local secrets. Secrets were not printed."