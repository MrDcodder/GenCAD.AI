# Phase 8: Backend provider integration

## Goal
Decouple GenCAD's auth and user data operations from the local store and support shared self-hosted services without requiring a third-party cloud account.

## Completed in this workspace
- Added a provider contract and local implementation in [cloud-backend.ts](../lib/auth/cloud-backend.ts).
- Added a PostgreSQL/MinIO provider with encrypted database payloads and object contents.
- Routed auth, session resolution, admin operations, and user data/file operations through `getAuthBackend()`.
- Kept the existing encrypted SQLite and local per-user file implementation as the default.
- Made `GENCAD_AUTH_BACKEND=postgres` an explicit mode; unknown values fail instead of silently falling back.
- Added an empty-target-only copy command for existing users and files. Live sessions are intentionally reset.
- Added a provider test for account creation, duplicate-email handling, credentials, and session operations.

## Current status
The PostgreSQL/MinIO adapter and Windows Docker Desktop stack are live. Docker Desktop 4.101.0 and Compose v5.8.1 are running PostgreSQL, MinIO, Caddy, and the app. Five local user records and five user-data rows are present in PostgreSQL, with no live sessions migrated as designed. The Compose backup, smoke, and isolated restore-rehearsal procedures pass. Public TLS deployment and long-term secret rotation procedures remain operational release gates.

## Target architecture
1. Use a provider interface for auth and user-data operations.
2. Authenticate through a managed identity provider or secure backend service.
3. Store user records and session metadata in a hosted database.
4. Move per-user documents, attachment files, and model metadata into object storage with per-user access control.
5. Keep the local provider for development and offline testing.

## Recommended migration steps
### 1. Introduce and wire the backend abstraction (complete)
The provider interface isolates app routes and session handling from the local store. The local adapter is active by default.

Planned operations:
- createUser
- getUserByEmail
- getUserById
- verifyCredentials
- createSession
- getUserBySessionToken
- revokeSession
- touchLogin
- getUserData / saveUserData
- listUsers
- listAdminUserRows / setUserRole
- saveUserFile / readUserFile
- addAttachment / addVoiceNote / addModel
- getProfilePicture

### 2. Select and implement the shared provider (implementation complete; runtime validation pending)
The app chooses a provider at runtime based on configuration:
- local: current encrypted SQLite and file-backed store
- postgres: self-hosted PostgreSQL + MinIO

This should be selected through environment-driven configuration, not hardcoded inside route handlers.

### 3. Move user data persistence to managed storage
All user-owned files should move off the local filesystem and into object storage with:
- per-user prefixes or keys
- signed URLs or server-side retrieval
- audit logging
- retention and cleanup policies

### 4. Strengthen RBAC and audit logging
- role enforcement lives in the backend provider, not just route UI logic
- admin actions should be logged with actor, timestamp, target, and result
- failed auth and permission actions should be tracked centrally

### 5. Update deployment configuration
- environment variables for cloud identity and storage endpoints
- health checks for cloud backend availability
- graceful fallback if cloud auth is unavailable

## Delivery order
1. Provider abstraction and local adapter wiring (complete)
2. PostgreSQL/MinIO adapter and Windows Compose setup (implemented)
3. Back up the local store and run the one-time migration (complete)
4. Validate access control, persistence, RBAC, and backup recovery (complete through an isolated restore rehearsal)
5. Run scaled-app smoke tests and deployment checks (local Compose complete; public TLS and scale checks remain release gates)

## Open risks
- local file-based user directories are still in use today
- session security must be audited before multi-user deployment
- existing file names and profile metadata may need migration logic
- cloud access rules must preserve the current per-user isolation guarantees

## Phase 8 exit criteria
Phase 8 cannot be marked fully complete until the target is deployed, existing data is migrated and verified, and backup/recovery/access-control checks pass. The implementation uses self-hosted services; no external cloud account is required.
