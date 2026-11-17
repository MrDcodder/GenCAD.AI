# GenCAD Backend Architecture

## 1. Purpose and Scope

This document describes the backend currently present in the workspace: Next.js API routes and persistence adapters, the local FastAPI inference service, the FreeCAD conversion service, and the points where these services are connected. It explains the main methods and algorithms step by step.

The code currently contains more than one CAD-generation path. This document distinguishes the path called by the web application's `/api/chat` route from the separate LangGraph agent module; they are not currently the same request pipeline.

Primary implementation references:

- [Next.js API routes](./V1.0/cad-assembly-viewer/app/api)
- [Auth and persistence adapters](./V1.0/cad-assembly-viewer/lib/auth)
- [CAD conversion client](./V1.0/cad-assembly-viewer/lib/cad-service.ts)
- [CAD service autostart](./V1.0/cad-assembly-viewer/lib/server/cad-service-autostart.ts)
- [FreeCAD conversion server](./V1.0/cad-assembly-viewer/tools/cad-service/server.py)
- [Local LLM API](<./Chat Model/llm_server.py>)
- [CAD task backend](<./Chat Model/cad_backend_agent.py>)
- [LangGraph CAD agent](<./Chat Model/cad_agent.py>)

## 2. Backend Service Map

| Service | Runtime | Responsibility |
|---|---|---|
| Next.js server | Node.js | UI server, API routes, authentication/session checks, storage-provider selection, and service coordination |
| Local auth/data provider | Node.js, SQLite, file system | Default single-machine auth and user-data persistence |
| PostgreSQL/MinIO provider | Node.js, PostgreSQL, MinIO | Optional self-hosted shared persistence for multi-instance deployment |
| Local inference API | Python, FastAPI | Model management, text/structured generation endpoints, and `/cad/task` |
| CAD task executor | Python agent launching FreeCADCmd | Converts a prompt to one of several scripted primitive models and exports STL |
| CAD conversion service | FreeCAD Python runtime, stdlib HTTP server, OpenCASCADE | Imports and converts B-rep, mesh, and DXF geometry |
| LangGraph agent module | Python, LangGraph | Separate multi-step requirements, planning, validation, repair, and export workflow |

The Next.js server owns browser-facing APIs. The inference and CAD services are separate local processes; the web application communicates with them over HTTP.

## 3. Browser-Facing API Inventory

| Endpoint | Method | Purpose and main controls |
|---|---|---|
| `/api/auth/signup` | POST | Validates registration fields and profile image, creates the user, starts a session |
| `/api/auth/signin` | POST | Verifies credentials, creates a session, and sets the session cookie |
| `/api/auth/logout` | POST | Revokes the presented session and clears the cookie |
| `/api/auth/me` | GET | Returns the public user for the current session |
| `/api/auth/google/start` | GET | Creates OAuth state and redirects to Google |
| `/api/auth/google/callback` | GET | Checks OAuth state, exchanges the code, resolves/creates the user, and starts a session |
| `/api/chat` | POST | Selects an LLM service candidate and forwards the prompt to its `/cad/task` endpoint |
| `/api/health` | GET | Probes configured LLM and CAD service candidates and reports health |
| `/api/user/data` | GET, PUT | Reads or saves the authenticated user's structured data; PUT has a 2 MiB content-length limit |
| `/api/user/attachments` | POST | Authenticated image upload; maximum 10 MiB |
| `/api/user/attachments/[filename]` | GET | Authenticated, metadata-checked attachment retrieval |
| `/api/user/voice-notes` | POST | Authenticated audio upload; maximum 10 MiB |
| `/api/user/profile-picture` | GET | Returns the current authenticated user's profile image |
| `/api/user/models` | POST | Records model name/source in the user's data |
| `/api/admin/users/[id]/role` | PATCH | Admin-only role change with self-demotion protection |

Routes use explicit JSON status/error responses for validation and service failures. Protected data routes obtain the current user from the session helper before reading or writing user data.

## 4. Request and Data Models

### 4.1 Authentication records

The backend distinguishes:

- `StoredUser`: private account record, including password salt/hash and role.
- `PublicUser`: safe account fields returned to the frontend.
- `StoredSession`: hashed token, user ID, creation time, and expiry.
- `UserData`: chat state, usage counters/timestamps, model records, attachments, voice notes, and update time.

### 4.2 CAD conversion request

`POST /convert` accepts the geometry as the raw request body. Query parameters identify the target format, source input format, output name, and optional source filename. The response is the converted binary file plus headers for filename, conversion quality, details, and FreeCAD version.

### 4.3 Inference request

FastAPI request models include text generation options such as model name, maximum tokens, temperature, top-p, stop sequences, optional grammar, and optional JSON schema. The `/cad/task` request contains a prompt and optional output name.

### 4.4 LangGraph agent state

`AgentState` carries the user's input and answers, extracted requirements, completeness score, missing fields, design/CAD plans, generated commands, command and geometry validation results, FreeCAD execution data, repair count, exports, and history. `MemorySaver` checkpoints graph state by thread configuration for interruptible multi-turn use.

## 5. Authentication and Session Algorithms

### 5.1 Registration validation and credential storage

**Purpose:** Reject malformed account input and persist credentials without storing the raw password.

**Impact:** Provides the local authentication provider with a salted password verifier.

**Steps:**

1. Parse the submitted multipart form.
2. Trim names and email; require names between 1 and 80 characters.
3. Validate email format and a maximum length of 254 characters.
4. Require a valid, non-future date of birth and an accepted declaration.
5. Require a password of at least 8 characters containing lowercase, uppercase, and numeric characters; require confirmation to match.
6. Require a profile picture with an image MIME type and size no greater than 2 MiB.
7. Normalize email to lowercase and trim whitespace.
8. Generate a random 16-byte salt and derive a 64-byte password key with Node.js `scrypt`.
9. Store the salt and derived key in the private user record; store profile-image bytes through the selected provider.

On login, the same derivation is repeated with the saved salt; the candidate and stored derived keys are compared with `timingSafeEqual`.

**Size calculation:** a 16-byte salt contains `16 * 8 = 128` bits; the 64-byte derived verifier contains `64 * 8 = 512` bits. The actual salt and verifier values cannot be shown as fixed examples because they depend on randomness and the submitted password.

### 5.2 Session token lifecycle

**Purpose:** Authenticate requests without placing the raw session token in the database.

**Steps:**

1. Generate a random 32-byte token and return it only through the session cookie.
2. Store `SHA-256(token)` with the user ID and an expiry time seven days after creation.
3. Configure the `cad_session` cookie as `HttpOnly`, `SameSite=Lax`, path `/`, and `Secure` in production.
4. For a request, hash the cookie token and look up its session record.
5. Reject missing or expired sessions; delete an expired session record.
6. Resolve the associated user and return only the public-user projection to frontend routes.
7. On logout, delete the session by token hash and clear the cookie.

`requireUser()` redirects unauthenticated page requests to `/signin`; `requireAdmin()` redirects non-admin users to `/chat`. API routes use status responses instead of page redirects.

**Expiry example:** if a session is created at `2026-01-01 12:00 UTC`, the stored expiry is `createdAt + 7 days = 2026-01-08 12:00 UTC`. A request at or after that expiry is rejected.

### 5.3 Google OAuth callback

1. Create a 16-byte random state value and store it in a short-lived, HTTP-only cookie (10 minutes).
2. Redirect to Google's authorization endpoint with `openid email profile` scopes and the state value.
3. On callback, require a code and require the callback state to match the cookie state.
4. Exchange the code for an access token, then fetch the profile from Google's user-info endpoint.
5. Normalize the email and find or create the local account.
6. Create the GenCAD session, update login metadata, clear the OAuth state cookie, and redirect to `/chat`.

The current implementation uses the authorization-code flow and state comparison; this description does not imply other OAuth protections not present in the route code.

## 6. Persistence Providers

### 6.1 Local provider (default)

`GENCAD_AUTH_BACKEND` defaults to `local`. `getAuthBackend()` returns a singleton provider implementing a shared `CloudAuthProvider` contract. Unsupported configuration values fail explicitly.

The local provider uses:

- SQLite at `CAD_DATA_ROOT/auth/auth.sqlite` (default root: `<application cwd>/data`)
- SQLite `users`, `sessions`, `user_data`, and `migrations` tables
- Per-user folders for attachments, voice notes, models, and profile pictures
- JSON user-data and legacy JSON registries migrated into SQLite

Structured payloads and user files are encrypted at rest. Writes are serialized by an in-process promise queue; SQLite uses WAL mode and a 5-second busy timeout. User-file paths are constructed under the user's folder from sanitized filenames.

### 6.2 Local encryption algorithm

**Purpose:** Encrypt local structured records and file bytes.

**Steps:**

1. Generate a random 32-byte AES key on first initialization.
2. Protect the key using Windows DPAPI for the current Windows user and store the protected key in the auth data directory.
3. For each value, generate a fresh 12-byte IV.
4. Encrypt with AES-256-GCM and collect the authentication tag.
5. Store a versioned encoding containing the IV, tag, and ciphertext.
6. On read, validate the prefix and fields, initialize AES-256-GCM with the key/IV, set the tag, and authenticate/decrypt the ciphertext.
7. For files, encode bytes to base64 before using the payload format, then decode after decryption.

The local encryption key is tied to the Windows user context. Moving the encrypted files to a different machine/user requires a supported migration/key strategy; copying the ciphertext alone does not make it portable.

### 6.3 PostgreSQL and MinIO provider

When `GENCAD_AUTH_BACKEND=postgres`, the provider uses PostgreSQL for user/session/user-data records and MinIO for user files. Required configuration includes `DATABASE_URL`, `MINIO_ENDPOINT`, `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY`, and a base64-encoded 32-byte `GENCAD_DATA_ENCRYPTION_KEY`.

User and user-data JSON payloads and file contents are encrypted with AES-256-GCM before being written. Sessions store a SHA-256 token hash and expiry. File keys are namespaced by user. The provider initializes its tables and bucket on first use; the explicit local-to-PostgreSQL migration copies records/files to an empty target.

This provider is the self-hosted multi-instance path; do not share the local SQLite/WAL directory between app instances. See [Windows multi-instance deployment](./V1.0/cad-assembly-viewer/docs/windows-multi-instance.md).

### 6.4 User-data normalization and file ownership

1. Merge submitted partial user data with defaults.
2. Accept only expected object/array shapes for chat, usage, models, attachments, and voice notes.
3. Cap the normalized arrays at 500 models and 1,000 attachments/voice notes.
4. Recalculate message count from user-role chat messages and update activity timestamps when saving.
5. Associate uploaded file metadata with the authenticated user and store file bytes under that provider's user-scoped storage.
6. For attachment retrieval, validate the filename, confirm it appears in the current user's metadata, then read the file through the same provider.

Attachment upload accepts images only; voice-note upload accepts audio only. Both have a 10 MiB limit. User-data PUT rejects a declared content length above 2 MiB.

**Worked data examples:**

- Message count is `sum over sessions(count(messages where role == "user"))`. If three sessions contain 2, 1, and 0 user messages, the persisted user-message count is `2 + 1 + 0 = 3`.
- If user data contains 530 model records, normalization keeps the first 500. If it contains 1,050 attachments, normalization keeps the first 1,000.
- `10 MiB = 10 * 1,024 * 1,024 = 10,485,760 bytes`; `2 MiB = 2,097,152 bytes`.

## 7. Service Discovery and Fallback Algorithms

### 7.1 Candidate construction

**Purpose:** Normalize primary and fallback service URLs and remove duplicates.

**Steps:**

1. Read the primary URL and comma-separated fallback URLs from environment configuration.
2. Trim whitespace and trailing slashes.
3. Normalize valid URLs to origin plus pathname.
4. Preserve configured order and remove duplicate strings.
5. Probe candidate `/health` endpoints with a timeout.

The shared helper is in [service-fallback.ts](./V1.0/cad-assembly-viewer/lib/service-fallback.ts).

**Worked example:** primary URLs `[A, B]` and fallbacks `[B, C]` become `[A, B, C]`; the second `B` is removed while preserving order. If health results are `A=false`, `B=true`, `C=true`, the first healthy service selected is `B`.

### 7.2 Chat route service selection

1. Read and trim the request prompt; return HTTP 400 for an empty prompt.
2. Build candidates from `LLM_API_URL`, then public URL fallback, then the default `http://127.0.0.1:8000`; append configured fallbacks.
3. Probe each candidate's health endpoint (1.5-second timeout) and select the first healthy service.
4. If none are healthy, attempt the first candidate so the resulting connection failure can be reported to the client.
5. POST to the selected service's `/cad/task` with the prompt and a name derived from the frontend `model` field.
6. Convert downstream non-2xx responses to HTTP 502; connection/route failures become HTTP 503; successful replies become a JSON message and CAD result metadata.

**Current integration limitation:** Although the request type accepts a session ID and attachments, the route forwards only `prompt` and `name`. It does not forward chat history or attachment bytes/references.

**Probe-time example:** the chat route probes candidates sequentially with a 1.5-second timeout each. For three candidates that all time out, the nominal timeout budget is `3 * 1.5 = 4.5 seconds`, excluding request scheduling and other network overhead.

### 7.3 Health aggregation

The `/api/health` route probes every configured LLM and CAD candidate, records each candidate's base URL and healthy flag, and reports the first healthy candidate per service. `activeMode` is `llm` if any LLM candidate is healthy, otherwise `cad` if any CAD candidate is healthy, otherwise `offline`. The endpoint's `ok` flag is true if either service is healthy.

## 8. LLM Service and CAD Generation Paths

### 8.1 FastAPI model service

The FastAPI lifespan creates a `ModelManager` and a `CADBackendAgent`. It scans the configured models directory for `.gguf` files and, if found, selects a default model using the configured name-priority tokens (Phi, Llama, Qwen, Mistral, DeepSeek, StarCoder, Gemma, then other names). It registers that model as active. On shutdown it stops the managed llama.cpp server.

Available endpoint families include:

- `/models`, `/models/recommended`, `/models/load`, `/models/{name}/start`, `/models/{name}/stop`, `/models/download`
- `/generate` for text completion
- `/generate/structured` for JSON/schema-constrained completion
- `/cad/command` and `/cad/requirements` for engineering-oriented structured prompts
- `/cad/task` for the CAD task executor described below

`ModelManager` detects `llama-server` and `llama-cpp-python`, selects the available backend, starts the server when requested, and sends generation requests with token limits, sampling options, stop sequences, and optional grammar.

The FastAPI application currently configures CORS with wildcard origins and credentials. It is intended as a local service in the present architecture; do not treat that CORS setting as a production network boundary.

### 8.2 Current web chat CAD-task algorithm

The web app's current `/api/chat` route calls `/cad/task`. That FastAPI handler invokes `CADBackendAgent.execute()`; it does not call `ModelManager.generate()` or the LangGraph workflow.

**Steps:**

1. Reject a blank prompt or an uninitialized CAD agent.
2. Normalize the requested output name to lowercase letters, digits, and underscores.
3. Select a script template by prompt keywords, in this order: screw/bolt, plate, hole pattern, shaft, then generic block.
4. Generate a Python script using fixed dimensions for that template.
5. Write the script into the configured output directory.
6. Run `FreeCADCmd` as a child process with the script path and `shell=False`.
7. Report success only when the process exits with code zero and the expected STL file exists; otherwise return error details.

The templates create a screw, plate, hole-pattern plate, shaft, or generic block and export STL. Dimensions are hard-coded; this path does not currently extract dimensions from the prompt or use LLM inference. This behavior is important when reasoning about the current chat feature.

**Worked routing example:** a prompt containing both `plate` and `hole pattern` selects the plain plate template because the plate check comes first. A prompt containing `hole pattern` but not `plate`, `screw`, `bolt`, or `shaft` selects the hole-pattern template. No hole-count or dimension arithmetic is performed on the prompt.

### 8.3 Separate LangGraph CAD workflow

`CADAgent` defines a separate LangGraph with 13 processing nodes plus graph termination:

1. Input analysis classifies intent using keyword checks.
2. Requirement extraction calls the LLM client and initializes `QuestionEngine`.
3. Completeness check routes to planning or clarification; fallback completeness is `1 - missingRequiredCount / requiredCount`.
4. Question generation prioritizes a missing field; the ask-user node interrupts execution and applies the answer.
5. Design planning and CAD planning produce a plan and command sequence.
6. Command validation gates execution through the CAD command schema.
7. The FreeCAD controller executes accepted commands.
8. Deterministic geometry validation gates export.
9. On failure, error analysis and repair can retry planning up to three times.
10. Export stores generated artifacts/experience data and ends the graph.

The graph uses `MemorySaver` for in-memory checkpointing by thread. Repository search shows it is used by agent/demo code; the current web `/api/chat` route instead calls `/cad/task`. Treat the graph as a separate backend workflow unless integration is explicitly added.

**Worked completeness example:** in the fallback path, suppose 5 required fields are checked and 2 are missing:

`score = 1 - (2 / 5) = 0.6`

Since `0.6 < 0.7`, routing asks a clarification. With 1 missing field, the score is `1 - (1 / 5) = 0.8`, but the route still asks because `missing_fields` is non-empty. If no required fields are configured, the fallback score is `1.0`. When `QuestionEngine` is available, its `is_complete()` result controls routing instead of this fallback formula.

Detailed model prompting and agent logic belong in the LLM-specific documentation; this document records the backend interfaces and routing distinction.

## 9. FreeCAD Conversion Service

### 9.1 Process startup and readiness

1. Next.js `instrumentation.ts` calls `startCadService()` for the Node.js runtime; Edge runtime skips it.
2. Respect `CAD_SERVICE_AUTOSTART=0` by leaving the conversion service disabled.
3. Probe the configured service URL; if an instance is already healthy, adopt it rather than starting another.
4. Otherwise resolve `FREECAD_CMD` or search standard Windows FreeCAD locations, then spawn `FreeCADCmd` with `tools/cad-service/server.py`.
5. Set the CAD service port from the configured service URL and pass only the selected runtime/configuration environment variables.
6. Track readiness in the background for up to 90 seconds; the Next.js server need not block on FreeCAD's kernel warm-up.
7. Stop the managed child process when the Next.js process exits or receives a shutdown signal.

The HTTP client tries configured service candidates in order and surfaces a `CadServiceError` if no conversion succeeds. On connection failures with later candidates available, it can poll `/health` every 500 ms for up to 45 seconds before proceeding to the next candidate; the current loop does not repeat the failed POST to the same candidate.

### 9.2 Conversion request validation

The service is a Python stdlib `HTTPServer` running inside FreeCAD. It accepts:

- `GET /health` — FreeCAD version, input/target capabilities, and unsupported-format reasons.
- `POST /convert` — raw binary body and target/input/name query parameters.

**Request steps:**

1. Require the `/convert` route and parse/normalize format parameters.
2. Check input format against the supported B-rep and mesh sets.
3. Require a valid positive `Content-Length` no larger than 256 MiB.
4. Read exactly that many bytes and reject a short body.
5. Create a temporary working directory and write the input bytes to a temporary source file.
6. Convert to the selected target and verify that the output exists and is non-empty.
7. Return the binary output with MIME type and metadata headers; remove temporary files on success or failure.

Default binding is loopback. CORS allows only configured origins; external binding with wildcard origin is rejected by service configuration. The service uses a single-process `HTTPServer`, so conversions are handled serially.

**Body-limit calculation:** `256 MiB = 256 * 1,024 * 1,024 = 268,435,456 bytes`. A request of 268,435,457 bytes is one byte over the configured limit and receives HTTP 413.

### 9.3 Mesh-to-B-rep conversion

**Purpose:** Allow mesh inputs such as STL to be written in B-rep formats where possible.

**Steps:**

1. Load and reject an empty source mesh.
2. Sew mesh topology into a FreeCAD shape using tolerance `1e-6`.
3. If the result already contains solids, return them as a compound.
4. Otherwise, try converting each shell to a solid and retain only closed solids.
5. If any closed solids were recovered, return them as a compound; otherwise retain the shell shape.
6. Export through FreeCAD and re-read/validate B-rep output.
7. Mark mesh-derived B-rep as faceted; it remains a mesh-derived approximation, not restored analytic design intent.

### 9.4 B-rep-to-mesh conversion

**Purpose:** Produce a renderable mesh from STEP/IGES/BREP sources.

**Steps and calculations:**

1. Read the source shape and reject files with no faces.
2. Tessellate the shape with FreeCAD's `shape.tessellate(tolerance=0.1)`.
3. For each triangle with vertices `P1`, `P2`, `P3`, compute the face normal:

   `N = (P2 - P1) x (P3 - P1)`

4. Normalize `N` by its length when `|N| > 1e-12`; otherwise use a zero normal.
5. Write each triangle in binary STL format and import that file as a FreeCAD mesh.
6. Export the mesh to the requested mesh format and mark output quality as faceted.

**Worked normal example:** let `P1=(0,0,0)`, `P2=(3,0,0)`, and `P3=(0,4,0)`. Then `P2-P1=(3,0,0)`, `P3-P1=(0,4,0)`, and their cross product is `N=(0,0,12)`. Its length is `sqrt(0^2+0^2+12^2)=12`, so the unit normal is `(0,0,1)`.

### 9.5 Output quality and supported formats

The service supports B-rep targets STEP/STP, IGES/IGS, and BREP; mesh targets STL, OBJ, and 3MF; and DXF linework. DWG, Parasolid X_T, and SAT are explicitly unsupported by the current FreeCAD build.

B-rep output is re-read and checked for topological validity. The service reports quality as analytic for B-rep-source output and faceted for mesh-derived output. DXF output is reported as linework.

## 10. Error Handling and Operational Boundaries

- Request validation errors use 400/413/415/422 status codes as applicable; missing sessions return 401 and insufficient admin permissions return 403.
- The chat bridge returns 502 for a downstream task failure and 503 when the local inference/CAD task endpoint cannot be reached.
- The CAD conversion client tries configured service candidates, waits for warm-up where appropriate, and surfaces a `CadServiceError` instead of silently substituting an empty result.
- Local provider mode depends on Windows DPAPI for its encryption key. The PostgreSQL/MinIO mode uses an explicitly configured application data key.
- Generated CAD tasks write scripts and STL files under the configured output directory. The web chat bridge returns task status and path metadata; it does not currently stream the generated STL into the viewer.
- The current `/api/chat` handler does not call `getCurrentUser()` itself. It is not equivalent to the authenticated user-data APIs; access policy should be considered before exposing this endpoint beyond the intended local application boundary.
- The CAD conversion service accepts raw geometry bytes and has a 256 MiB request-body cap. Its listener defaults to loopback and should not be exposed without explicit network/CORS configuration.

## 11. Backend Validation

Relevant package scripts and tests:

- `pnpm test` in `V1.0/cad-assembly-viewer` — Node tests for provider, service, and exporter libraries.
- `pnpm build` in `V1.0/cad-assembly-viewer` — Next.js production build.
- Python tests under `Chat Model/cad/controller/tests` — CAD controller and agent behavior.
- `pnpm test:e2e` in `V1.0/cad-assembly-viewer` — browser-level flows that exercise backend-facing routes.

For service changes, test the specific API/service boundary and failure paths before running broader integration or deployment checks.
