# Windows Multi-Instance Deployment

## Scope

This is the Windows-first deployment path approved for Phase 10. Docker Desktop runs the Linux containers for the web app, PostgreSQL, MinIO, and Caddy. FreeCAD remains a Windows-host service and is not included in the container image. The app keeps the existing local SQLite provider for native Windows development; the Compose app uses PostgreSQL and MinIO.

## Requirements

- Windows 11 or Windows Server with Docker Desktop / Docker Engine using Linux containers.
- Node.js 22.13+ and pnpm for the one-time Windows data migration.
- FreeCAD installed on the Windows host if STEP/IGES conversion is required.
- A DNS name and inbound ports 80/443 when hosting beyond the local machine. Use Caddy automatic HTTPS for that domain.

## Configure secrets

From `V1.0/cad-assembly-viewer`, copy `.env.example` to `.env`. Replace all sample passwords and secrets. Generate the 32-byte application data key with:

```powershell
node -e "console.log(require('node:crypto').randomBytes(32).toString('base64'))"
```

Store the generated value as `GENCAD_DATA_ENCRYPTION_KEY`. Back it up separately from the database and MinIO volumes. Losing it makes encrypted database payloads and object contents unrecoverable.

For local Windows access, keep `APP_BIND_ADDRESS=127.0.0.1`, `APP_DOMAIN=localhost:80`, `APP_HTTP_PORT=3000`, and `APP_HTTPS_PORT=3443`. For a real domain, set `APP_DOMAIN` to the hostname, bind the proxy as needed, and set its HTTP/HTTPS ports to 80/443. Configure `NEXT_PUBLIC_APP_URL` and Google OAuth redirect values to use the public HTTPS origin.

## Start storage and migrate

1. Stop the running GenCAD app so local data does not change during migration.
2. Back up the entire current `data/` directory. Do not remove or overwrite it during this procedure.
3. Start only the database and object store:

```powershell
docker compose up -d postgres minio minio-init
```

4. Confirm PostgreSQL is healthy and `minio-init` completed:

```powershell
docker compose ps
```

5. Run the one-time copy from the Windows host:

```powershell
pnpm migrate:postgres
```

The target database must be empty. User IDs, password hashes, profile metadata, chat/user state, models, attachments, voice notes, and profile pictures are copied. Existing sessions are intentionally not copied; all users must sign in again. The local `data/` directory is not deleted.

6. Start the app and proxy:

```powershell
docker compose up -d --build
```

Open `http://localhost:3000` for the local configuration. For a public hostname with Caddy-managed HTTPS, use the configured hostname and ports 80/443.

## Scale the app

The app instances are stateless with respect to auth/user data when `GENCAD_AUTH_BACKEND=postgres`; PostgreSQL and MinIO use persistent named volumes. Three app replicas have been verified live behind Caddy: all replicas returned HTTP 200, repeated proxy requests passed, and shared PostgreSQL state remained consistent. Scale only the app service behind the proxy:

```powershell
docker compose up -d --scale app=3
```

Do not mount the current SQLite `data/` directory into multiple app instances. Do not expose PostgreSQL or MinIO directly to the network. Their published host ports bind to loopback for local migration/admin access only.

## CAD conversion service

The container disables CAD autostart. Run the existing FreeCAD service on the Windows host or a separately managed Windows service. Set `NEXT_PUBLIC_CAD_SERVICE_URL` to an address reachable by every browser client; set `CAD_SERVICE_BIND_HOST` and `CAD_SERVICE_ALLOWED_ORIGINS` deliberately. The browser calls the CAD endpoint directly, so a localhost URL only works for browsers on the same host. For remote users, put the CAD service behind a trusted TLS reverse proxy and allow only the app's origin.

## Operations and recovery

- Preserve the Postgres and MinIO named volumes and back them up together with the encryption key.
- Back up before schema, image, or key changes. Keep the local Windows data backup until migrated users have verified their accounts and files.
- The migration command refuses a non-empty database. If it is interrupted, do not reset storage blindly; inspect the target and restore from backup or remove only the incomplete deployment data after confirming it contains no needed records.
- Restore tests, monitoring, rotation, and retention policies are still required before production. This Compose file is a self-hosted deployment baseline, not a substitute for an operations/security review.
