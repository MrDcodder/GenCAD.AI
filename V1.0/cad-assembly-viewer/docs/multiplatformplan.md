# GenCAD Multiplatform Plan

## Decision

As of 2026-11-16, continue development and release validation on Windows. Do not spend current implementation effort on Linux or macOS packaging. Preserve a clear path to add both later without promising dates or claiming support before platform-specific tests pass.

A browser client on Windows or macOS can use a reachable GenCAD web server regardless of the server OS. This is separate from running GenCAD as a native desktop application: native packaging and local services require platform support on that OS.

## Current Windows-Only Dependencies

- Local auth and storage encryption uses Windows DPAPI through `lib/auth/storage-crypto.ts`.
- Auth and user data use a local SQLite database and per-user filesystem directories. This is a single-machine store, not a shared multi-instance database.
- CAD autostart resolves `FreeCADCmd.exe` and currently assumes Windows installation paths.
- The desktop packaging workflow targets a Windows installer.

## Expansion Stages

### 1. Keep Windows stable

- Continue using the current Windows desktop and local-server workflow.
- Keep user data under `CAD_DATA_ROOT`; do not commit runtime databases, keys, or user files.
- Keep the CAD service loopback-bound by default. Only enable external binding with explicit allowed origins and network restrictions.
- Keep `GENCAD_AUTH_BACKEND=cloud` disabled until a real cloud adapter exists; do not silently route it to local storage.

### 2. Establish portability boundaries

Before adding another OS target:

- Define a storage-key provider interface instead of calling DPAPI directly from persistence code.
- Keep Windows DPAPI as the Windows implementation; add macOS Keychain and a Linux secret-store implementation for desktop use.
- For containers, use an explicitly configured secret/key-management mechanism. Do not depend on a developer login keychain or store plaintext secrets in the image.
- Separate platform-independent auth/data logic from filesystem paths, key storage, process launching, and service discovery.
- Make local SQLite explicitly single-instance. Use a server database and object storage before running multiple app instances; never share the current SQLite/WAL directory between replicas.

### 3. Add Linux server deployment

- Select and document a Linux distribution/runtime and supported deployment mode.
- Replace the local DPAPI dependency for server deployments with a managed secret or key provider.
- Add a hosted or self-managed database and object-storage adapter before enabling multiple replicas.
- Run the CAD service as a separately supervised service/container with its own health/readiness checks, upload limits, explicit CORS origins, and private network access.
- Use environment-driven service URLs; disable app-side CAD autostart when the service is external.
- Add Docker/Compose only after storage, secrets, CAD runtime, persistence, backups, and shutdown behavior are defined.

### 4. Add macOS desktop support

- Add a macOS key provider backed by Keychain and test fresh install, upgrade, key retrieval, and data migration.
- Resolve and launch the supported FreeCAD executable using macOS-specific paths or an explicit user configuration.
- Add Electron packaging for the supported architectures, code signing, notarization, permissions, and installer upgrade/uninstall tests.
- Verify local data directories, file permissions, app lifecycle, and CAD service startup/shutdown on macOS.

### 5. Add Linux desktop support

- Add a Linux secret-store integration with a clear fallback policy for headless environments.
- Define supported distributions and package formats; resolve FreeCAD through configuration or supported package paths.
- Add Electron Linux packaging, signing/repository decisions, desktop integration, permissions, and upgrade/uninstall tests.
- Verify app/service lifecycle and storage behavior in both graphical desktop and headless/server environments.

### 6. Migrate and release safely

- Version the storage format and provide an explicit, backed-up migration from the current Windows-encrypted store.
- Never copy DPAPI ciphertext to another OS and assume it can be decrypted there; DPAPI keys are bound to the Windows user/machine context.
- Test migration failure, backup restore, missing secrets, database outage, CAD-service outage, and per-user access isolation.
- Add CI jobs for Windows, macOS, and Linux only when the corresponding runners and dependencies can run the relevant checks.
- Mark a platform supported only after its install, auth/storage, CAD workflow, update, and recovery tests pass.

## Platform Support Gates

A new platform is ready for release only when all of the following are true:

- Auth and encrypted persistence work without platform-specific runtime exceptions.
- Existing user data has a documented and tested migration or restore path.
- The CAD backend is discoverable, health-checked, and shut down safely on that OS.
- Browser or desktop flows pass automated tests on the target OS.
- Install, upgrade, uninstall, permissions, secret handling, and recovery are documented and tested.
- Multi-instance deployments use a shared database/object store, not the local SQLite store.

## Current Next Step

Stay Windows-first. The selected Phase 10 path is Windows Docker Desktop running the web app, PostgreSQL, MinIO, and Caddy, with FreeCAD kept as a Windows-host service. Finish validation of this deployment before starting Linux server or Linux/macOS desktop packaging; those targets have different key management, CAD runtime, signing, and deployment requirements.
