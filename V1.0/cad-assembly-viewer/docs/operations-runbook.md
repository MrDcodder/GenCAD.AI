# Operations Runbook

This runbook covers the Windows Docker Compose deployment. It does not replace
the release gate in `../../PROGRESS_REPORT.md`; production promotion remains blocked
until staging, recovery, TLS, load, and prompt-to-CAD acceptance checks pass.

## Initial triage

1. Check container state with `docker compose ps`.
2. Check the application candidate status at `GET /api/health`.
3. Check PostgreSQL with `docker compose exec -T postgres pg_isready -U <user> -d <database>`.
4. Check MinIO with `GET http://127.0.0.1:9000/minio/health/live`.
5. Review only the affected service logs with `docker compose logs --tail 200 <service>`.

`/api/health` reports LLM and CAD candidates. `/api/ready` performs a deep auth-store and user-data check for the selected backend. In PostgreSQL mode this verifies PostgreSQL/MinIO initialization and user-list access; in local mode it verifies the local store. A 503 readiness response means the app should be removed from load balancing.

## Authentication or user-data failures

- Check PostgreSQL readiness and the app logs first.
- Confirm `GENCAD_AUTH_BACKEND=postgres`, `DATABASE_URL`, and MinIO connection
  settings are present in the deployment environment without printing secrets.
- Check the configured audit log path (defaults to `/app/data/audit.jsonl` in
  Compose) for relevant events.
- Do not delete database rows, volumes, or user files as a troubleshooting step.
- If data integrity is uncertain, stop writes and preserve the current volumes
  before attempting recovery.

## CAD service or export failures

- Check `GET /health` at the configured CAD service URL. Confirm the target
  format is listed as supported.
- For the Windows-host service, verify FreeCAD is installed and the service
  process is running. The app container does not start FreeCAD.
- Confirm `NEXT_PUBLIC_CAD_SERVICE_URL` is reachable from each browser client,
  and that the CAD service allows the app's origin. A container-only hostname
  is not reachable by a user's browser.
- Treat HTTP 4xx responses as request, source, size, or capability errors;
  inspect their JSON `error` field. HTTP 5xx and connection errors require
  service-log review.
- Preserve the original CAD source when diagnosing quality differences:
  conversion from a display mesh is faceted by design.
- DWG and Parasolid X_T are unsupported. Do not rename another format to make
  an export appear successful.

## Degraded LLM or fallback mode

- Inspect the `llm` and `cad` candidate states from `/api/health`.
- Confirm the configured primary and fallback URLs are ordered intentionally
  and that each service's `/health` endpoint is reachable from the app.
- Do not retry a generation job manually until its previous result is known;
  generation requests do not currently have an idempotency key.
- If all generation backends are unavailable, report the service as degraded.
  Do not represent a health check as successful model generation.

## Backup and restore

- Before maintenance, run `pnpm backup:compose` and securely preserve the
  encryption key separately from the backup.
- A restore overwrites live state. Stop writes, verify the backup manifest and
  required files, replace the example folder name with the chosen backup under
  `backups`, then run this from the app directory:

  ```powershell
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File scripts/restore-compose.ps1 -BackupDir "backup-folder-name" -ConfirmRestore
  ```
- After restore, check PostgreSQL, MinIO, app health, sign-in, and user-owned
  files before resuming writes. Keep the pre-restore volumes until this check
  succeeds.

## Release escalation

Do not promote a release if signed tag builds, staged restore rehearsal, public
TLS, realistic scale testing, or prompt-to-CAD end-to-end acceptance is missing.
Capture timestamps, service names, HTTP status, and sanitized logs for an
incident; never attach `.env`, encryption keys, passwords, session cookies, or
user files to a report.
