# GenCAD Database Architecture

## 1. Purpose and Scope

This document inventories the database and persistent-storage systems currently present in GenCAD: tables, columns, keys, relationships, storage formats, encryption, migrations, and operational boundaries. The codebase does not use a single shared database for every feature.

The main implemented application backend stores accounts and user state through one of two selectable providers:

- **Local mode (default):** SQLite for encrypted records, plus encrypted files on the local filesystem.
- **PostgreSQL mode (optional deployment):** PostgreSQL for encrypted records, plus MinIO for encrypted user files.

Separate CAD-memory code defines a SQLAlchemy project/design schema and a Qdrant semantic store. These are distinct from the web application's authentication/user-data store. Dataset records in `Chat Model/datasets` are predominantly JSONL files and CAD artifacts, not rows in any of these SQL databases.

Primary implementation references:

- [Local SQLite storage](<./V1.0/cad-assembly-viewer/lib/auth/store.ts>)
- [PostgreSQL and MinIO provider](<./V1.0/cad-assembly-viewer/lib/auth/postgres-backend.ts>)
- [Provider selection and interface](<./V1.0/cad-assembly-viewer/lib/auth/cloud-backend.ts>)
- [Persisted TypeScript data shapes](<./V1.0/cad-assembly-viewer/lib/auth/types.ts>)
- [Local encryption and key handling](<./V1.0/cad-assembly-viewer/lib/auth/storage-crypto.ts>)
- [Python SQLAlchemy and Qdrant memory](<./Chat Model/memory_system.py>)
- [LLM design experience store](<./Chat Model/learning_system.py>)
- [Dataset schemas](<./Chat Model/datasets/dataset_structure.py>)
- [Dataset processing and quality checks](<./Chat Model/datasets/processed/finalize_user_query_dataset.py>)
- [PostgreSQL/MinIO Compose deployment](<./V1.0/cad-assembly-viewer/compose.yaml>)
- [Local-to-PostgreSQL migration operations](<./V1.0/cad-assembly-viewer/docs/windows-multi-instance.md>)
- [System architecture](./system_architecture.md)
- [Backend architecture](./backend_architecture.md)

## 2. Storage System Map

| Store | Runtime / format | What it stores | Default / integration status |
|---|---|---|---|
| Application local store | Node.js `node:sqlite`; `auth.sqlite` | Users, sessions, user-data encrypted payloads, migration markers | Default application provider |
| Application local files | Filesystem under `data/users/<userId>/` | Profile pictures, attachments, voice notes, model files | Used with local provider; files encrypted |
| Application shared store | PostgreSQL via `pg` | Encrypted user records, session index, encrypted user-data payloads | Optional when `GENCAD_AUTH_BACKEND=postgres` |
| Application object store | MinIO, S3-compatible objects | Encrypted profile pictures, attachments, voice notes | Used with PostgreSQL provider |
| CAD project memory | SQLAlchemy; defaults to SQLite file `memory.db`, can accept another SQL URL | Projects, designs, versions, requirements, conversations, messages, feedback | Separate Python subsystem; no application call sites found outside its own module |
| CAD semantic memory | Qdrant vector collections | Documents and generated-design experiences with payload metadata | Separate Python subsystem; hash-based embedding fallback |
| Dataset repository | JSONL, JSON, Python dataclasses, FreeCAD macros and CAD files | Source prompts, extracted requirements, generation results, model artifacts, quality summaries | File-based; not a relational dataset database |
| LangGraph state | LangGraph `MemorySaver` | In-process agent checkpoints keyed by thread | Working memory, not durable relational storage |

The web app selects **one** auth provider per process. It does not dual-write local SQLite and PostgreSQL. The SQLAlchemy memory schema and Qdrant memory do not become part of the application provider when PostgreSQL mode is selected.

## 3. Application Provider Selection

`getAuthBackend()` reads `GENCAD_AUTH_BACKEND`:

| Value | Provider |
|---|---|
| `local` or unset | Local SQLite and local filesystem |
| `postgres` | PostgreSQL and MinIO |
| Any other value | Throws an unsupported-backend error |

The interface presents common account, session, user-data, and file operations independently of storage choice. There is no silent fallback from a configured PostgreSQL backend to local storage.

### Connection and storage configuration

| Setting | Purpose |
|---|---|
| `GENCAD_AUTH_BACKEND` | Selects `local` or `postgres`; defaults to `local` |
| `CAD_DATA_ROOT` | Optional local data root; defaults to application working directory's `data` folder |
| `DATABASE_URL` | PostgreSQL connection string; required in PostgreSQL mode |
| `MINIO_ENDPOINT` | MinIO service endpoint; required in PostgreSQL mode |
| `MINIO_ACCESS_KEY`, `MINIO_SECRET_KEY` | MinIO credentials |
| `MINIO_BUCKET` | Optional bucket name; defaults to `gencad-user-files` |
| `GENCAD_DATA_ENCRYPTION_KEY` | Base64-encoded 32-byte encryption key required by PostgreSQL/MinIO mode |

The provided Compose setup selects PostgreSQL mode, persists PostgreSQL and MinIO data in named volumes, and runs an initialization service that creates the MinIO bucket and limited-access service account. See [compose.yaml](<./V1.0/cad-assembly-viewer/compose.yaml>).

## 4. Local Application Database: SQLite

### 4.1 Location and initialization

By default, the database path is:

```text
<application working directory>\data\auth\auth.sqlite
```

Set `CAD_DATA_ROOT` to change the root. The database is initialized lazily by the local provider. Initialization enables SQLite WAL journaling and a 5000 ms busy timeout, creates tables if they do not exist, initializes the Windows-protected encryption key, and runs legacy-data migrations.

### 4.2 Tables

The local schema is intentionally small and stores each domain record as an encrypted payload. Names and column casing below reflect the SQLite DDL.

#### `users`

| Column | Type | Constraints / meaning |
|---|---|---|
| `id` | TEXT | Primary key; UUID string |
| `payload` | TEXT | Required encrypted JSON representing a `StoredUser` |

The encrypted user payload contains fields such as first/last name, date of birth, normalized email, password salt/hash, profile-picture filename, accepted declaration, creation/login timestamps, login count, and role. Those fields are not individually queryable columns in SQLite.

#### `sessions`

| Column | Type | Constraints / meaning |
|---|---|---|
| `tokenHash` | TEXT | Primary key; SHA-256 hash of the bearer token |
| `payload` | TEXT | Required encrypted JSON representing a `StoredSession` |

The stored session payload contains `tokenHash`, `userId`, `createdAt`, and `expiresAt`. The raw session token is returned to the caller but is not stored. Expired sessions are deleted when looked up.

#### `user_data`

| Column | Type | Constraints / meaning |
|---|---|---|
| `userId` | TEXT | Primary key; corresponds by convention to a user ID |
| `payload` | TEXT | Required encrypted JSON representing `UserData` |

`userId` has no SQLite foreign-key constraint to `users.id`. A newly created user's default user-data record is written separately from the user row.

The `UserData` JSON payload contains:

- `chat`: active chat session and a map of sessions/messages
- `usage`: message/login counts and activity timestamps
- `models`: list of registered model metadata
- `attachments`: list of attachment metadata
- `voiceNotes`: list of voice-note metadata
- `updatedAt`: last data update timestamp

Chat sessions, messages, models, attachment metadata, and voice-note metadata are nested JSON objects/arrays, not separate relational tables.

#### `migrations`

| Column | Type | Constraints / meaning |
|---|---|---|
| `name` | TEXT | Primary key; migration identifier |
| `completedAt` | TEXT | Required ISO timestamp |

The table records completed local data migrations; it is not a schema-version history with reversible migration scripts.

### 4.3 Local relationships and keys

```text
users.id
  ├── conventionally matches sessions.payload.userId
  └── conventionally matches user_data.userId

sessions.tokenHash  <- SHA-256(raw session token)
user_data.userId    <- user ID
```

Only each table's primary key is enforced by SQLite. There are no foreign keys, unique email index, or secondary indexes in the local DDL. Email lookup reads/decrypts the user records and compares normalized emails in application code. Session lookup similarly loads/decrypts records before resolving the hashed token key.

### 4.4 File layout outside SQLite

Local user files are stored under:

```text
<CAD_DATA_ROOT>\users\<userId>\
  attachments\
  voice-notes\
  models\
  <profile picture filename>
```

The relational database does not store file bytes. `UserData` holds metadata such as ID, display name, MIME type, size, generated filename, and creation timestamp. File contents are encrypted separately. Profile-picture filename is included in the encrypted user payload.

## 5. PostgreSQL and MinIO Application Store

### 5.1 PostgreSQL tables

The provider creates its tables and one secondary index on initialization. It uses normalized relational key columns for lookup and relationships while storing most application fields as encrypted opaque payloads.

#### `gencad_users`

| Column | PostgreSQL type | Constraints / meaning |
|---|---|---|
| `id` | UUID | Primary key |
| `email` | TEXT | Required, unique; normalized to lowercase and trimmed |
| `payload` | BYTEA | Required encrypted serialized `StoredUser` |

`email` is separately indexed by the unique constraint and is used for account lookup. `StoredUser` content within `payload` includes the password hash/salt and profile metadata.

#### `gencad_sessions`

| Column | PostgreSQL type | Constraints / meaning |
|---|---|---|
| `token_hash` | TEXT | Primary key; SHA-256 hash of raw token |
| `user_id` | UUID | Required foreign key to `gencad_users.id`, `ON DELETE CASCADE` |
| `created_at` | TIMESTAMPTZ | Required |
| `expires_at` | TIMESTAMPTZ | Required |

Additional index:

```text
gencad_sessions_user_id_idx(user_id)
```

The session token itself is not stored. Session expiry is checked during lookup; an expired matching row is deleted then.

#### `gencad_user_data`

| Column | PostgreSQL type | Constraints / meaning |
|---|---|---|
| `user_id` | UUID | Primary key and foreign key to `gencad_users.id`, `ON DELETE CASCADE` |
| `payload` | BYTEA | Required encrypted serialized `UserData` |

The payload has the same logical nested fields as local `UserData`. User data updates use a database transaction and row lock (`SELECT ... FOR UPDATE`) to serialize changes to this single payload per user.

### 5.2 PostgreSQL relationship diagram

```text
gencad_users (1)
  ├──< gencad_sessions (many; ON DELETE CASCADE)
  └──── gencad_user_data (zero-or-one row; ON DELETE CASCADE)
```

PostgreSQL does not normalize chat sessions/messages, models, attachment metadata, or voice notes into separate SQL tables. Those remain inside the encrypted `gencad_user_data.payload` JSON. The `user_id` foreign keys enforce ownership only for sessions and the one user-data row; they do not describe individual objects inside the payload.

### 5.3 MinIO object layout

User file bytes are stored in the configured bucket (default `gencad-user-files`) under object names of the form:

```text
<userId>/<kind>/<safe generated filename>
```

Kinds used by the provider are `profile`, `attachments`, and `voice-notes`. Database metadata in the user and user-data payloads points to the object filename; it does not hold the object bytes. The provider encrypts file bytes before upload and decrypts them on read.

The PostgreSQL foreign-key cascade removes session and user-data rows when a user is deleted. There is no corresponding MinIO foreign key or general object-cleanup trigger; database row deletion alone does not remove a user's objects.

### 5.4 Transactions and consistency

- User-data updates are performed in PostgreSQL transactions with row-level locking.
- User profile updates use a transaction and `FOR UPDATE`.
- Creating a user inserts the user row, then may write a profile object and user-data row as separate steps. On failure it deletes the user row as compensation, but PostgreSQL and MinIO cannot participate in one atomic transaction.
- The database and MinIO are separate durability domains and should be backed up together with the encryption key.

## 6. Encryption and Sensitive Data

### 6.1 Local mode

Local payloads and file contents use AES-256-GCM with a random 12-byte IV and authentication tag. The local 32-byte key is stored in a file protected by Windows DPAPI for the current Windows user (`storage-key.dpapi`). Local encrypted storage explicitly requires Windows DPAPI; changing Windows user/context or losing the protected key can make records unreadable.

The encrypted-payload format includes a versioned prefix and base64-encoded IV, tag, and ciphertext. Payloads are encrypted as text; file bytes are base64-encoded before being encrypted and decoded after decryption.

### 6.2 PostgreSQL/MinIO mode

The application requires a base64-encoded 32-byte `GENCAD_DATA_ENCRYPTION_KEY`. PostgreSQL payloads and MinIO object bytes are encrypted with AES-256-GCM using a fresh 12-byte IV and authentication tag. The key is not stored in PostgreSQL or MinIO.

Keep encryption-key backups separate from storage backups. Losing the key renders encrypted payloads and objects unrecoverable; rotating it requires a data re-encryption strategy not implemented by the provider.

### 6.3 Passwords and session tokens

- Passwords use Node.js `scrypt`, a 16-byte random salt represented as hex, and a 64-byte derived key represented as hex.
- Password comparison uses a timing-safe equality function.
- Session tokens are random 32-byte values represented as hex; only their SHA-256 hashes are stored as lookup keys.

Encryption, password hashing, and token hashing serve different purposes: encryption protects recoverable payload contents, password hashing verifies credentials without storing the password, and token hashing avoids persisting the usable session secret.

## 7. Local-to-PostgreSQL Migration

The application has a one-time `migrate:postgres` script that copies local provider data to PostgreSQL and MinIO. The migration:

1. Requires an initialized PostgreSQL/MinIO target with no users.
2. Reads local users and each user's user-data payload.
3. Copies profile pictures, attachments, and voice notes to MinIO.
4. Inserts users and user data into PostgreSQL.
5. Does **not** migrate active sessions; users must sign in again.
6. Leaves the source local `data/` directory intact.

The PostgreSQL provider also imports each user's profile, files, and payload within its migration helper. The bulk migration checks that the target is empty before proceeding. A backup should be made before migration; PostgreSQL and MinIO writes are not a single cross-system atomic transaction.

Local startup also includes SQLite migrations:

- Legacy `users.json` and `sessions.json` registries are imported into SQLite and removed after successful migration.
- Legacy per-user `state.json` is imported to `user_data`.
- Existing unencrypted user files and database payloads are encrypted.
- A `migrations` row records each migration name; encrypted database migration runs transactionally.

## 8. Separate CAD Project-Memory SQL Schema

`Chat Model/memory_system.py` declares a second SQLAlchemy schema for project-level CAD history. Although comments label this “PostgreSQL models,” the constructor defaults to `sqlite:///memory.db` (or `POSTGRES_URL` if set). The implementation calls `Base.metadata.create_all()`; no versioned schema migration framework is defined in this module.

This schema is not the same as the web application's `gencad_users`/`gencad_user_data` data model. It has no foreign-key relationship to application users; the `owner` and `created_by` values are plain strings.

### 8.1 Tables, columns, and keys

#### `projects`

| Column | SQLAlchemy type | Constraints / purpose |
|---|---|---|
| `id` | String(36) | Primary key; UUID string |
| `name` | String(255) | Required |
| `description` | Text | Optional |
| `created_at` | DateTime | Creation timestamp |
| `updated_at` | DateTime | Updated timestamp |
| `owner` | String(255) | Optional owner identifier; not an FK |
| `project_metadata` | JSON | Optional project metadata |

#### `designs`

| Column | SQLAlchemy type | Constraints / purpose |
|---|---|---|
| `id` | String(36) | Primary key; UUID string |
| `project_id` | String(36) | Required FK to `projects.id` |
| `name` | String(255) | Required |
| `description` | Text | Optional |
| `part_type` | String(100) | Optional type label |
| `current_version` | Integer | Defaults to 1 |
| `created_at`, `updated_at` | DateTime | Creation/update timestamps |
| `design_metadata` | JSON | Optional design metadata |

#### `design_versions`

| Column | SQLAlchemy type | Constraints / purpose |
|---|---|---|
| `id` | String(36) | Primary key; UUID string |
| `design_id` | String(36) | Required FK to `designs.id` |
| `version_number` | Integer | Required version number |
| `requirements_snapshot` | JSON | Requirements snapshot for this version |
| `cad_commands` | JSON | Stored command sequence |
| `freecad_file_path` | String(512) | Optional FCStd path |
| `step_file_path` | String(512) | Optional STEP path |
| `stl_file_path` | String(512) | Optional STL path |
| `geometry_validation` | JSON | Optional geometry-validation result |
| `created_at` | DateTime | Creation timestamp |
| `created_by` | String(255) | Optional actor label; not an FK |
| `feedback_rating` | Integer | Optional rating, intended 1–5 |
| `feedback_notes` | Text | Optional feedback |

Unique composite index: `(design_id, version_number)`.

#### `design_requirements`

| Column | SQLAlchemy type | Constraints / purpose |
|---|---|---|
| `id` | String(36) | Primary key; UUID string |
| `design_id` | String(36) | Required FK to `designs.id` |
| `part_type` | String(100) | Optional |
| `dimensions`, `holes`, `features` | JSON | Structured requirement groups |
| `material`, `manufacturing` | String(100) | Optional labels |
| `tolerances`, `load_requirements`, `assembly_constraints` | JSON | Optional structured requirements |
| `created_at`, `updated_at` | DateTime | Creation/update timestamps |

There is no unique constraint on `design_id`, so the schema permits multiple requirement records per design.

#### `conversations`

| Column | SQLAlchemy type | Constraints / purpose |
|---|---|---|
| `id` | String(36) | Primary key; UUID string |
| `project_id` | String(36) | Required FK to `projects.id` |
| `thread_id` | String(36) | Required, unique LangGraph/application thread key |
| `title` | String(255) | Optional |
| `status` | String(50) | Defaults to `active`; comments list active/completed/archived |
| `created_at`, `updated_at` | DateTime | Creation/update timestamps |
| `conversation_metadata` | JSON | Optional metadata |

#### `messages`

| Column | SQLAlchemy type | Constraints / purpose |
|---|---|---|
| `id` | String(36) | Primary key; UUID string |
| `conversation_id` | String(36) | Required FK to `conversations.id` |
| `role` | String(50) | Required; comments list user/assistant/system |
| `content` | Text | Message text |
| `content_type` | String(50) | Defaults to `text`; comments list text/json/command/question |
| `cad_commands` | JSON | Optional command data |
| `validation_result` | JSON | Optional validation output |
| `created_at` | DateTime | Creation timestamp |
| `message_metadata` | JSON | Optional metadata |

#### `design_feedback`

| Column | SQLAlchemy type | Constraints / purpose |
|---|---|---|
| `id` | String(36) | Primary key; UUID string |
| `design_version_id` | String(36) | Required FK to `design_versions.id` |
| `rating` | Integer | Optional rating, intended 1–5 |
| `comments` | Text | Optional comments |
| `issues` | JSON | Optional issue list |
| `created_at` | DateTime | Creation timestamp |
| `created_by` | String(255) | Optional actor label; not an FK |

### 8.2 Relationships

```text
projects (1)
  ├──< designs (many)
  │      ├──< design_versions (many)
  │      │       └──< design_feedback (many)
  │      └──< design_requirements (many)
  └──< conversations (many)
         └──< messages (many)
```

SQLAlchemy ORM relationships configure delete-orphan cascades from `Project` to its designs and conversations, from `Design` to versions and requirements, and from `Conversation` to messages. These are ORM-level cascades; the declared `ForeignKey` columns do not specify database-level `ON DELETE CASCADE`. `DesignFeedback` has a foreign-key column but no explicit ORM relationship in this module.

The module exposes project/design/version/conversation/message/feedback methods. However, source search found no construction of `MemoryManager` outside this module; treat this schema as a separately available subsystem rather than assuming it is the live web persistence path.

## 9. Qdrant Vector Storage

### 9.1 Semantic-memory collections

The `SemanticMemory` class in `memory_system.py` creates Qdrant collections with 384-dimensional vectors and cosine distance:

| Collection | Intended payload |
|---|---|
| `solutions` | Successful CAD solutions and requirements |
| `designs` | Previous designs and feature trees |
| `corrections` | Error corrections and repairs |
| `knowledge` | Engineering knowledge and patterns |
| `api_examples` | FreeCAD API examples |

Each Qdrant point contains a point ID, vector, and payload fields `content`, `metadata`, `timestamp`, and `collection`. The storage model is vector-plus-payload search, not relational tables or foreign-key joins.

### 9.2 Design-experience collection

`ExperienceStore` in `learning_system.py` separately uses the `design_experiences` collection, also with 384 dimensions and cosine distance. Point payloads represent a `DesignExperienceRecord`: problem, requirements, hashes, strategy, CAD commands, paths, validation, outcome, feedback, part type, tags, and complexity score.

It attempts deduplication by `problem_hash` before inserting. Qdrant and the application SQL databases are not transactionally connected. If Qdrant is unavailable, the experience fallback is an in-process Python dictionary and is lost on process restart.

Both Qdrant paths currently create deterministic hash-derived pseudo-vectors rather than semantic model embeddings. Therefore, cosine search results are not semantically meaningful in the usual embedding sense.

## 10. Dataset Persistence, Provenance, and Auditing

### 10.1 Storage formats

The `Chat Model/datasets` directory uses file-based storage:

- JSONL for query and processed dataset records (one JSON object per line).
- JSON summaries for aggregate processing/finalization results.
- Python dataclasses in `dataset_structure.py` to describe ten example types.
- FreeCAD macro (`.FCMacro`), FCStd, and STEP files for generated artifacts.

The dataclasses define example shapes for requirement understanding, requirement-to-plan, plan-to-API, error correction, modifications, geometry reasoning, engineering knowledge, sketch understanding, and design experience. They are schemas in Python code, not database tables, and no dataset SQL database or vector index is defined by this registry.

### 10.2 Provenance fields and processing

Processed JSONL examples can carry source identifiers, source dates/lines, categories, complexity, units, extraction method, and processing timestamp in a `metadata` object. The rule-based processing step copies prior metadata, adds `processed_date` and `extraction_method`, skips empty input rows, and emits structured input/output JSONL records.

This provides record-level provenance in data files, but there is no general dataset registry table, immutable audit log, or automatic dataset-version foreign-key relationship in the current code.

### 10.3 Finalization checks

The dataset finalization script checks that each row's macro, FCStd, and STEP files exist and are non-empty, and that generation execution and validation statuses are successful. It writes:

- A finalized JSONL dataset with records passing every check.
- A summary JSON with record count, pass/fail count, and status.
- Quality-check results on every row in the intermediate in-memory result.

The checked-in summary reports 106 records, 106 passed, 0 failed at the recorded generation time. These checks are a filesystem-based quality gate, not a SQL database audit subsystem. Finalized records refer to CAD artifacts by file path rather than storing binary geometry in SQL.

## 11. Keys, Relations, and Storage Boundaries at a Glance

| Domain | Primary identity | Relationships | Large/binary content |
|---|---|---|---|
| Local app users | `users.id` | Session/user-data references are application conventions, not SQLite FKs | Separate encrypted per-user files |
| PostgreSQL app users | `gencad_users.id` UUID | Sessions and user-data have enforced user FKs | Separate encrypted MinIO objects |
| CAD project memory | UUID string PK per entity | SQLAlchemy FKs between projects/designs/versions/conversations/messages/feedback | File paths recorded; CAD files remain external |
| Qdrant memory | Qdrant point ID | Metadata filtering; no relational FK | Text/payload and vector stored in Qdrant |
| Dataset artifacts | JSONL record ID/source fields, where present | Path strings link records to files; not enforced FKs | Macro, FCStd, STEP files in dataset directories |

## 12. Current Limitations and Operational Notes

- There are multiple independent stores and no cross-store transaction or unified query layer.
- Local SQLite uses encrypted opaque payloads, limiting SQL-level filtering and indexing on user fields.
- Local SQLite does not enforce user/session/user-data referential integrity; PostgreSQL does for sessions and user-data.
- Attachment and chat metadata are nested JSON and are not independently indexed.
- PostgreSQL/MinIO object cleanup on user deletion is not enforced by a database cascade.
- The CAD project-memory code defaults to SQLite despite PostgreSQL-oriented comments; use an explicit connection URL to select another SQLAlchemy-supported database.
- SQLAlchemy tables are created with `create_all()` and the module does not define schema evolution migrations.
- Local JSON/SQLite migration code encrypts legacy data; deployment migration does not copy active sessions.
- Qdrant fallback storage in the experience store is process-local, not durable.
- Dataset audit checks are file-processing scripts and summary JSON, not database-enforced constraints.
- Production operations must back up PostgreSQL, MinIO, and the PostgreSQL data-encryption key consistently. Local mode must back up the SQLite database, user files, and DPAPI-protected key in a recoverable Windows user context.

## 13. Related Architecture Documents

- [System architecture](./system_architecture.md)
- [Backend architecture](./backend_architecture.md)
- [LLM architecture](./llm_architecture.md)
- [Frontend architecture](./frontend_architecture.md)
