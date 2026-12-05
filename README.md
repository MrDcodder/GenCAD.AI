# GenCAD.AI

GenCAD.AI is a local-first, AI-assisted CAD workspace for generating, viewing, inspecting, and exporting small mechanical parts and assemblies.

The repository combines a Next.js web application, a local Python/LLM CAD backend, and a FreeCAD conversion service. It includes authentication, per-user data isolation, PostgreSQL/MinIO shared storage, assembly viewing, export tools, Docker Compose deployment, and automated validation.

## Features

- Prompt-based CAD generation through the local LLM/CAD backend
- Interactive 3D assembly viewer
- STEP, IGES, STL, OBJ, 3MF, and DXF export support
- Native CAD import and mesh conversion through FreeCAD
- Email/password authentication and Google OAuth
- Session revocation and role-based administration
- Per-user models, chat state, attachments, and voice notes
- PostgreSQL and MinIO shared storage deployment
- Windows Docker Desktop and multi-instance support
- Local backup, restore rehearsal, and storage-quota tools
- Unit, browser, responsive, and conversion-load validation

## Technology

| Area | Technology |
| --- | --- |
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| 3D viewer | Three.js |
| Authentication | Next.js route handlers, PostgreSQL/SQLite, Google OAuth |
| Shared backend | PostgreSQL and MinIO |
| CAD backend | Python, FastAPI, llama.cpp-compatible GGUF models |
| CAD kernel | FreeCAD/OpenCASCADE |
| Desktop | Electron shell |
| Containers | Docker Compose and Caddy |
| Testing | Node test runner and Playwright |
| Automation | PowerShell and Windows batch scripts |

## Repository structure

```text
GenCAD/
├── Chat Model/                 # Python LLM and CAD backend
├── V1.0/cad-assembly-viewer/   # Next.js application
├── V1.0/chat-page/             # Standalone chat prototype
├── GenCAD-AI.bat               # One-terminal local launcher
├── GenCAD-AI.ps1               # Launcher process manager
└── *.md                        # Architecture and progress documentation
```

The main application is in [`V1.0/cad-assembly-viewer`](V1.0/cad-assembly-viewer).

## Windows prerequisites

- Windows 10 or 11
- Node.js 22.13 or newer
- pnpm
- Python 3
- FreeCAD 26.3 or a compatible FreeCAD installation
- Docker Desktop with Linux containers for the shared PostgreSQL/MinIO deployment

## Quick start

Clone the repository and run the launcher from the repository root:

```powershell
pnpm install -g pnpm
.\GenCAD-AI.bat
```

The launcher:

1. Starts the Python backend on `http://127.0.0.1:8000`
2. Starts the Next.js frontend on `http://localhost:3000`
3. Starts the FreeCAD conversion service when available
4. Opens GenCAD in the default browser
5. Stops managed application processes when `EXIT` is entered or the terminal session ends

For direct frontend development:

```powershell
cd V1.0\cad-assembly-viewer
pnpm install
pnpm dev
```

For the Python backend:

```powershell
cd "Chat Model"
python -m uvicorn llm_server:app --host 127.0.0.1 --port 8000
```

## Google OAuth

Google sign-in is verified locally. Configure `.env.local`:

```text
GOOGLE_CLIENT_ID=<OAuth client ID>
GOOGLE_CLIENT_SECRET=<OAuth client secret>
GOOGLE_REDIRECT_URI=http://localhost:3000/api/auth/google/callback
NEXT_PUBLIC_APP_URL=http://localhost:3000
```

Register this authorized redirect URI in Google Cloud Console:

```text
http://localhost:3000/api/auth/google/callback
```

Rotate OAuth secrets if they have been exposed in source files or local configuration. Public deployment requires an HTTPS public domain, a public callback URI, hosted secret management, and external OAuth verification.

## Docker deployment

The shared-storage Compose stack runs PostgreSQL, MinIO, Next.js, and Caddy:

```powershell
cd V1.0\cad-assembly-viewer
cp .env.example .env
pnpm install
docker compose up -d --build --scale app=3
pnpm smoke:compose
```

Review `.env.example` and replace every placeholder secret before starting the stack. The deployment scripts are documented in [`docs/windows-multi-instance.md`](V1.0/cad-assembly-viewer/docs/windows-multi-instance.md).

Available Compose operations:

```powershell
pnpm backup:compose
pnpm smoke:compose
pnpm storage:audit
pnpm load:compose
pnpm migrate:postgres
```

## Validation

```powershell
cd V1.0\cad-assembly-viewer
pnpm test
pnpm exec tsc --noEmit
pnpm test:e2e
pnpm build
pnpm smoke:compose
```

Current validation includes authentication, role management, session handling, user isolation, CAD conversion, export geometry, service fallback, desktop/mobile browser profiles, 4x CPU throttling, storage quotas, backup/restore rehearsal, and three-replica Docker smoke testing.

## Current status

The project has completed local implementation and sign-off. Local Docker deployment is suitable for a controlled local or internal environment.

Public internet deployment is not currently approved until the public domain and HTTPS configuration, public OAuth callback, hosted secrets, signed-release verification, monitoring/rollback, and external staging sign-off are complete.

See [`V1.0/PROGRESS_REPORT.md`](V1.0/PROGRESS_REPORT.md) for detailed phase and release-gate status.

## Architecture

Additional project documentation:

- [`system_architecture.md`](system_architecture.md)
- [`backend_architecture.md`](backend_architecture.md)
- [`frontend_architecture.md`](frontend_architecture.md)
- [`database_architecture.md`](database_architecture.md)
- [`llm_architecture.md`](llm_architecture.md)

## License

See [`LICENSE`](LICENSE).
