# GenCAD.AI Project Cleanup Log

- Cleanup date: 2026-12-30
- Cleanup scope: Generated build/cache artifacts and unused Firebase migration artifacts
- Preserved: Source code, Supabase configuration, credentials, GGUF models, session logs, CAD/generated model data, `node_modules`, project documentation, and the VS Code workspace configuration

## Removed Directories

| Path | Reason |
|---|---|
| `gencad.ai_UI/dist` | Vite production build output; reproducible with `pnpm run build` |
| `gencad.ai_UI/node_modules/.vite` | Vite dependency optimization cache |
| `.pytest_cache` | Python test cache |
| `Chat Model/.pytest_cache` | Python test cache |
| `Chat Model/__pycache__` | Python bytecode cache |
| `Chat Model/cad/controller/__pycache__` | Python bytecode cache |
| `Chat Model/cad/controller/tests/__pycache__` | Python bytecode cache |
| `Chat Model/cad_filter/__pycache__` | Python bytecode cache |
| `Chat Model/cad_filter/tests/__pycache__` | Python bytecode cache |
| `Chat Model/cad_operation_planning/__pycache__` | Python bytecode cache |
| `Chat Model/clarification/__pycache__` | Python bytecode cache |
| `Chat Model/datasets/__pycache__` | Python bytecode cache |
| `Chat Model/datasets/processed/__pycache__` | Python bytecode cache |
| `Chat Model/generated_models/__pycache__` | Python bytecode cache |
| `Chat Model/macro_execution/__pycache__` | Python bytecode cache |
| `Chat Model/macro_generation/__pycache__` | Python bytecode cache |
| `Chat Model/macro_validation/__pycache__` | Python bytecode cache |
| `Chat Model/macro_validation/schemas/__pycache__` | Python bytecode cache |
| `Chat Model/macro_validation/validators/__pycache__` | Python bytecode cache |
| `Chat Model/missing_parameter_detection/__pycache__` | Python bytecode cache |
| `Chat Model/missing_parameter_detection/tests/__pycache__` | Python bytecode cache |
| `Chat Model/parameter_extraction/__pycache__` | Python bytecode cache |
| `Chat Model/parameter_extraction/tests/__pycache__` | Python bytecode cache |
| `Chat Model/parameter_validation/__pycache__` | Python bytecode cache |
| `Chat Model/parameter_validation/tests/__pycache__` | Python bytecode cache |
| `Chat Model/structured_json/__pycache__` | Python bytecode cache |
| `Chat Model/structured_json/tests/__pycache__` | Python bytecode cache |
| `Chat Model/training/__pycache__` | Python bytecode cache |
| `Chat Model/vendor/sketch-to-cad/scripts/__pycache__` | Python bytecode cache |

## Removed Files

| Path | Reason |
|---|---|
| `gencad.ai_UI/firebase-applet-config.json` | Legacy Firebase configuration; project uses Supabase |
| `gencad.ai_UI/firebase-blueprint.json` | Legacy Firebase data blueprint; project uses Supabase |
| `gencad.ai_UI/firestore.rules` | Legacy Firestore security rules; project uses Supabase RLS |
| `gencad.ai_UI/src/firebase.ts` | Legacy Firebase client module; project uses `src/supabase.ts` |
| `gencad.ai_UI/security_spec.md` | Legacy Firestore security specification; project uses Supabase RLS and `supabase/schema.sql` |

## Preserved Files and Directories

- `gencad.ai_UI/.env.local` - local environment and Supabase client credentials
- `gencad.ai_UI/supabase/schema.sql` - Supabase table and RLS schema
- `gencad.ai_UI/node_modules/` - installed JavaScript dependencies
- `Chat Model/models/` - local model files
- `llama-b13683-bin-win-cuda-12.4-x64/` - llama.cpp/CUDA runtime
- `Chat Model/generated_models/` - generated CAD artifacts
- `session-7facfd00-abf3-4dfc-84fe-b3b854ed6a61.json` - debugging/session history
- `session-c0908694-508a-40b4-b356-c7c4f7c5e47a.json` - debugging/session history
- `PROJECT_REPORT.md` and architecture Markdown documents
- `GenCAD-AI.bat` and `GenCAD-AI.ps1` - application launchers

## Public-Domain Security Check

- `gencad.ai_UI/.env.local` contains the public Supabase URL and publishable/anon key. This file is ignored and must not be committed.
- No Supabase `service_role`, MinIO secret, database password, private key, Google Client Secret, or Google API private key was found in project source.
- Supabase publishable/anon keys are public browser identifiers, but their values should still be rotated if a repository was ever publicly exposed.
- Google OAuth credentials remain in Supabase dashboard configuration and must not be copied into source or browser environment variables.
- `.github/chat.json`, `session-*.json`, `.env*`, `*.gguf`, and `llama-b13683-bin-win-cuda-12.4-x64/` are now ignored.
- No Google/Firebase package directories remain in the pnpm dependency store.
- The project has no local Git metadata, so committed history cannot be audited from this workspace. Initialize Git and run a secret scanner before public publication.

## Rebuild and Recovery

- Rebuild the UI: `cd gencad.ai_UI && pnpm run build`
- Recreate Python caches by running Python test or module processes
- Recreate Vite cache by starting or building the UI
