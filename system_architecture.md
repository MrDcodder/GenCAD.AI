# GenCAD.AI — System Architecture Context

## 1. Project Objective

GenCAD.AI is a GenAI-backed CAD assistant designed for the creation of small mechanical parts and assemblies. The core objective is to enable users to describe a design in natural language and receive an editable, viewable, and exportable 3D CAD model in return. The system operates as two coordinated layers: an AI backend that translates language into geometry, and a frontend viewer that provides visualization, inspection, and export capabilities. The target scope covers small parts and assemblies, with natural language as the primary input modality, supplemented by reference attachments.

## 2. High-Level Architectural Overview

The system is organized into six logical layers:

1. **Client Layer** — Browser-based chat interface and 3D assembly viewer.
2. **Application Layer** — Next.js server handling routing, API endpoints, and session management.
3. **AI Backend Layer** — Python-based LangGraph agent orchestrating a local LLM, FreeCAD control, and validation.
4. **CAD Conversion Service Layer** — Local HTTP service exposing FreeCAD/OpenCASCADE capabilities for geometry import and format conversion.
5. **CAD Kernel Layer** — FreeCAD 1.1 with the OpenCASCADE geometric modeling kernel.
6. **Data Layer** — Local file-system storage organized around per-user isolation.

Data flows from the client through the application layer to either the AI backend (for generation) or the CAD conversion service (for import/export), with persistent state maintained in the data layer.

## 3. Client Layer — Presentation and Visualization

The client layer is built with Next.js, React, TypeScript, and Tailwind CSS, rendered through Three.js for 3D visualization.

### Chat Interface
The chat UI provides a message list, message composer, model switcher, search functionality, and sidebar navigation. Users submit natural language design requests, attach reference images, and review AI-generated responses. The interface supports multi-turn conversations where the agent may ask clarifying questions before proceeding to model generation.

### 3D Assembly Viewer
The viewer displays generated or uploaded CAD models in an interactive Three.js scene. Key capabilities include:

- Hierarchical assembly tree for part selection and navigation
- Shading and edge display modes
- Grid overlay and projection toggling
- View cube with standard and isometric camera positions
- Section tool with per-axis clipping planes
- Explode and collapse operations with adjustable offset
- Multi-point measurement tools with clear-all functionality
- Context menus and properties dialogs
- Reversible command history with undo/redo
- Jump points for rapid navigation
- Model paging and per-model deletion

### Export Dock
A persistent dock interface presents export options organized by format capability. Four formats are generated locally in the browser (STL, OBJ, 3MF, DXF), while B-rep formats such as STEP are routed through the CAD conversion service. The base model is treated as canonical STEP data, ensuring that analytic export preserves surface definitions when the source is native CAD.

## 4. Application Layer — Routing and API Coordination

The application layer is implemented in Next.js and manages client-server communication.

### Routes
The application exposes distinct routes for chat, assistant interaction, model viewing, administration, and authentication. API endpoints are grouped under `/api/` and handle authentication, chat persistence, user data operations, and administrative functions.

### Component Domains
Frontend components are organized by domain: authentication, chat, viewer, administration, and shared UI primitives. The viewer layer includes Three.js managers for scene construction, camera control, and geometry loading. The export layer contains format-specific exporters for local generation and a backend bridge for service-mediated conversion.

### State Hydration
Client application state hydrates on login and persists on a debounce interval, ensuring that chat sessions, open models, and viewer configurations survive page reloads within a user session.

## 5. AI Backend Layer — Agent Orchestration

The AI backend is the core intelligence layer, implemented in Python and built around a LangGraph state machine.

### LangGraph Agent — 14-Node State Machine

The agent executes a deterministic graph with conditional routing:

1. **Input Analysis** — Classifies user intent as create, modify, or analyze.
2. **Requirement Extraction** — Uses the LLM to convert natural language into structured engineering requirements.
3. **Completeness Check** — Scores requirement completeness on a 0–1 scale and identifies missing fields.
4. **Question Generation** — Produces clarifying questions for incomplete requirements.
5. **Ask User** — Pauses execution to collect user responses asynchronously.
6. **Design Plan** — Generates a high-level design strategy from confirmed requirements.
7. **CAD Plan** — Translates the design plan into a sequence of FreeCAD commands.
8. **Command Validation** — Validates the command sequence against a strict JSON schema (31 supported operations).
9. **FreeCAD Execution** — Executes validated commands through the FreeCAD controller.
10. **Geometry Validation** — Runs deterministic geometric validation on the resulting model.
11. **Error Analysis** — Uses the LLM to interpret execution or validation failures.
12. **Repair** — Generates corrected commands and feeds them back into the plan.
13. **Export** — Serializes the final model to FCStd, STEP, and STL formats.
14. **End** — Terminates the graph execution.

Conditional edges route the graph based on completeness, validation pass/fail, and repair attempt counts. A maximum repair limit prevents infinite loops; after exhaustion, control returns to the user with a diagnostic summary.

### State Management
Agent state is checkpointed using MemorySaver, keyed by thread ID, enabling multi-turn conversation persistence. The state tracks session metadata, user input, extracted requirements, design and CAD plans, command history, execution results, validation reports, error context, repair attempts, and export artifacts.

## 6. Local LLM Inference Layer

The backend relies on a locally deployed large language model rather than cloud inference.

### Model Characteristics
The target model is a 3B–4B parameter architecture, quantized to 4-bit GGUF format, optimized for approximately 4 GB of VRAM. Candidate models evaluated during development include Phi-3, Llama-3.2, Qwen2.5, Gemma-2, and StarCoder2, benchmarked on FreeCAD API understanding, engineering terminology, JSON reliability, tool selection, reasoning, error correction, and context handling.

### Inference Server
A FastAPI server wraps model inference, exposing structured output endpoints for CAD command generation and requirement extraction. The server manages model loading, health checks, and CORS configuration. Structured output is enforced through GBNF grammars combined with JSON parsing to ensure machine-readable LLM responses.

### Prompt Templates
Eight engineering-specific prompt templates with associated JSON schemas standardize LLM interactions across input analysis, requirement extraction, design planning, CAD planning, error analysis, and question generation.

## 7. Requirement Engineering and Question Engine

Before CAD generation, the system converts unstructured requests into machine-checkable specifications.

### Requirement Schema
Each part type (plate, bracket, shaft, hole pattern, custom) maintains a schema covering part type, dimensions, material, manufacturing process, holes, hole positions, tolerances, fillets, chamfers, surface finish, load requirements, and assembly constraints. Each field carries a status: required, optional, unknown, assumed, or confirmed.

### Question Prioritization
Rather than presenting all missing fields simultaneously, the question engine scores questions by impact and dependency. It asks one question at a time, prioritizing high-impact variables first. Completeness scoring gates progression to design planning, with an automatic stop threshold at 80 percent completeness for required fields.

## 8. CAD Execution Core — FreeCADController

The CAD execution core is a Python abstraction over the FreeCAD API that constrains the agent to controlled operations rather than arbitrary system commands.

### Supported Operations
The controller exposes operations for document and body creation, sketching (lines, circles, rectangles, constraints), feature creation (pad, pocket, hole, revolve, fillet, chamfer), boolean operations (union, cut), patterning (linear, circular), mirroring, measurement, validation, saving (FCStd), and export (STEP, IGES, STL).

### Command Schema
All CAD commands are represented in a strict JSON format. A complete design is expressed as an ordered array of command objects, each specifying an operation and parameter dictionary. The schema is validated before any command reaches FreeCAD.

### Auto-Validation
The controller supports automatic validation after every feature operation, producing a validation report that includes pass/fail status, expected versus actual values, and configurable per-dimension tolerances.

### Step Macro Generator
A standalone utility converts natural language prompts directly into executable FreeCAD Python macros. It auto-detects part type from keywords, extracts dimensions and parameters via regex, and generates macros for plates, L-brackets, shafts, and hole patterns, outputting STEP files when executed in FreeCAD.

## 9. Geometry Validation Engine

Validation is fully deterministic and independent of the LLM, ensuring that geometric correctness is never left to probabilistic judgment.

### Solid-Level Checks
After each operation or completed design, the validator computes bounding box, volume, surface area, solid count, face count, edge count, vertex count, and topological validity.

### Feature-Level Checks
Individual features are validated for hole diameter and position, fillet radius, chamfer size, pad length, and pocket depth against specified targets and tolerances.

### Assembly-Level Checks
For multi-part designs, the engine performs intersection and collision detection, plus clearance checking between components.

### Output
Each validation produces a structured report with per-check results, expected versus actual values, and configurable tolerances. Failed validations trigger the error analysis and repair nodes in the agent graph.

## 10. Error Handling and Repair Loop

When command validation or geometry validation fails, the agent enters a repair cycle:

- **Error Analysis**: The LLM interprets the FreeCAD error or validation failure and proposes a corrected command sequence.
- **Repair**: Corrected commands are substituted into the CAD plan and re-executed.
- **Retry Limit**: The cycle repeats up to three times. If the model still fails validation, the problem is returned to the user with diagnostic information rather than looping indefinitely.

## 11. CAD Conversion Service and Kernel

### FreeCAD Conversion Service
A local HTTP service runs inside FreeCAD 1.1, leveraging the OpenCASCADE kernel. It is stdlib-only and requires no external Python package installation. The service is auto-started by the Next.js application instrumentation, which spawns the FreeCAD command-line executable, adopts an already-running instance if present, and shuts the child down with the server.

Endpoints include a health check returning FreeCAD version and a per-format support matrix, and a conversion endpoint accepting raw geometry bytes and returning the target format with metadata on filename, quality (analytic/faceted/linework), and detail level.

### CAD Kernel
FreeCAD 1.1 with OpenCASCADE provides B-rep solid modeling, tessellation for display meshes, and STEP import/export. The kernel distinguishes between analytic CAD sources and mesh sources: when a model is loaded from STEP or IGES, the original CAD bytes are preserved as a canonical source, allowing analytic STEP export. Mesh-only sources (STL) produce faceted results when converted to solid formats.

### Supported Formats
Import and export cover STEP, IGES, BREP, STL, OBJ, 3MF, and DXF. DWG and Parasolid X_T are verified unsupported by the kernel and are listed with unavailability reasons rather than silently mislabeled. SolidWorks files must be saved as STEP before import.

## 12. Export Pipeline

Export is bifurcated by format capability:

**Local Browser-Side Export (instant, no service required):**
- STL — binary STL via Three.js STLExporter
- OBJ — via Three.js OBJExporter, retaining per-part names
- 3MF — OPC/ZIP package written manually with content types, relationships, and 3D model XML, declaring millimeter units
- DXF — 2D top-view linework with triangle edges projected to XY as LINE entities plus a convex hull LWPOLYLINE

**Service-Mediated Export (via FreeCAD conversion service):**
- STEP — analytic B-rep when canonical source is available; faceted when derived from mesh
- IGES and BREP — available through the service kernel, though not yet exposed in the UI

Repeated exports of unchanged models reuse cached blobs to avoid redundant computation.

## 13. Data, Database, and Storage Layer

The local, single-machine deployment uses encrypted SQLite for auth and user records, with per-user file-system directories for user-owned content. Extend this existing SQLite store for the planned dataset and project metadata: it is embedded, needs no separate service, and supports transactional records for a single host. Large or binary artifacts remain in file or object storage; the database stores metadata and references rather than CAD files, images, or dataset contents. For multi-instance self-hosting, the documented deployment path uses PostgreSQL and MinIO; do not share the local SQLite/WAL directory between app instances.

### Database Responsibilities
As dataset workflows are implemented, extend SQLite with the dataset catalog, ownership and visibility, source and license provenance, audit events, preprocessing configurations and runs, dataset versions, and links from projects or model-generation runs to the dataset versions they used. Existing auth and user records already use SQLite; project and dataset records are proposed additions. Database changes that create or update related records use transactions so that metadata cannot indicate a completed operation when its corresponding records were not committed.

The database stores stable artifact identifiers and relative paths, content hashes, media types, sizes, and lifecycle status. Artifact paths are resolved beneath configured storage roots, and application routes enforce the same user-ownership checks used for other user files. File operations and database transactions cannot be made atomically together; ingestion and preprocessing therefore use explicit in-progress and failure states, and reconcile incomplete records during recovery rather than reporting them as ready.

### Local Storage Layout
Each user account retains an isolated directory containing:
- `profile.md` — account profile written on first sign-in
- `state.json` — persistent chat and application state
- `attachments/` — uploaded reference files
- `voice-notes/` — in-browser recorded audio persisted per user
- `models/` — opened and generated model artifacts
- `datasets/` — original and processed dataset artifacts owned by that user

The SQLite database and its migration/version metadata live under the application’s configured local data directory, not inside a user-controlled upload directory. Original dataset files are preserved as immutable inputs; processed outputs are stored separately and linked to their source and preprocessing run.

### Data Isolation and Account Data
Chat sessions hydrate on login and save on debounce, scoped to the signed-in user. Image attachments and dataset artifacts are served only through ownership-checked routes, preventing cross-user access. Dataset catalog queries and artifact access apply owner or explicitly granted shared visibility checks. Auth and user records remain in the existing encrypted SQLite store; user-owned files remain under per-user directories. Logout immediately revokes access.

### Dataset Selection, Auditing, and Preprocessing
Dataset ingestion follows a traceable lifecycle: **discovered → selected → quarantined/ingesting → audited → preprocessing → ready**, with rejected, failed, and superseded outcomes recorded when applicable.

1. **Select and register:** Record the dataset’s origin, owner, intended use, license or usage restrictions, format, units where known, and selection rationale. Keep provenance and usage eligibility visible to reviewers; do not make a dataset available to generation workflows until it passes the required checks.
2. **Ingest safely:** Place incoming files in a quarantine area, enforce configured size and supported-format limits, calculate cryptographic hashes, and record file manifests before processing. Preserve originals and reject path traversal or unsupported content.
3. **Audit:** Record validation outcomes and timestamps, including file integrity, parseability, missing or malformed metadata, duplicate content, unit and coordinate-system information, and any domain-specific CAD or geometry quality checks. Audit events identify the actor or process, action, affected dataset/version, and result; they are append-only from the application’s perspective.
4. **Preprocess reproducibly:** Run bounded, explicit transformations such as format normalization, unit normalization when source units are known, metadata extraction, deduplication, and configured quality filtering. Store the preprocessing configuration, software/version identifiers, input hashes, output manifest, warnings, and outcome so that a version can be reproduced or investigated. Do not silently infer unknown units or discard records.
5. **Publish a version:** Mark a dataset version ready only after its audit and preprocessing succeed. Store immutable version metadata and artifact references; downstream projects and generation runs pin the version they used. A changed input or transformation creates a new version instead of overwriting prior artifacts.

Selection criteria, quality thresholds, and allowed sources are policy/configuration decisions and should be reviewed before operational ingestion. Early deployments should expose audit summaries and failures for human review rather than automatically treating every imported dataset as trusted.

## 14. Memory System — Three-Level Architecture

The system implements a tiered memory architecture to support conversation context, design history, and cross-project learning.

### Working Memory
Managed by LangGraph state, working memory holds the current conversation context: active requirements, questions and answers, CAD commands, errors, validation results, and the current model state. It exists in memory per conversation thread.

### Project Memory
SQLite-backed structured storage for projects, designs, versions, requirements, decisions, assumptions, file references, CAD history, feedback, dataset catalog metadata, audit records, and preprocessing runs. Large artifacts remain in file storage; the database links them to projects and immutable dataset versions.

### Semantic Memory
A local vector database stores embeddings for successful CAD solutions, previous designs, error corrections, engineering knowledge, design patterns, and FreeCAD API examples. Collections are organized by content type: solutions, designs, corrections, knowledge, and API examples. Auto-embedding is used with a hash-based fallback when embedding services are unavailable. The vector index is derived and rebuildable; SQLite and file storage remain authoritative for record metadata and source artifacts.

## 15. Learning System — Design Experience Records

After every successful generation, the system creates and stores a Design Experience Record capturing the problem statement, requirements, design strategy, commands used, generated files, validation results, repair count, and user feedback.

Before planning new designs, the agent retrieves up to three similar successful experiences from semantic memory and injects them as reference context into the LLM prompt. This retrieval-augmented planning improves first-pass success rates without modifying model weights. User feedback can be attached to experiences through a recording interface, and experience storage falls back to local persistence when the vector database is unavailable.

## 16. CAD File Analysis

The system can ingest existing CAD files and convert them into AI-readable representations.

### Format Detection and Analysis
Auto-detection by file extension routes files to specialized analyzers:
- **STEP/IGES** — Extracts units, dimensions, bounding box, volume, surface area, solid count, face count, edge count, vertex count, topology, and assembly hierarchy.
- **STL** — Performs mesh analysis including bounding box, volume, surface area, and mesh topology.
- **FCStd** — Extracts the full FreeCAD document tree, including bodies, sketches, pads, pockets, fillets, chamfers, constraints, parameters, expressions, and dependencies.

The output is a structured JSON representation that preserves feature-tree information, which is more valuable to the agent than a rendered mesh alone.

## 17. Sketch and Image Understanding

A dedicated pipeline converts hand-drawn or reference sketches into FreeCAD-ready geometry, treating images as engineering information sources rather than mesh targets.

### Pipeline Stages
1. **Image Preprocessing** — Grayscale conversion, contrast enhancement, and Canny edge detection.
2. **OCR Engine** — Extracts text and dimensions using EasyOCR or Tesseract.
3. **Primitive Detector** — Identifies lines, circles, arcs, and rectangles using Hough transforms and contour approximation.
4. **Dimension Extractor** — Combines OCR text with geometric inference to associate values with primitives.
5. **Constraint Inferrer** — Detects parallel, perpendicular, coincident, and concentric relationships.
6. **Sketch-to-CAD Converter** — Produces a FreeCAD command sequence with a pixel-to-millimeter scale factor.

The output is a sequence of FreeCAD sketch commands ready for execution by the CAD controller.

## 18. End-to-End Data Flows

### Flow A: Natural Language to CAD Model
1. User submits a design request through the chat interface.
2. The LangGraph agent performs input analysis and requirement extraction.
3. If requirements are incomplete, the agent generates questions and pauses for user response.
4. Once complete, the agent produces a design plan and translates it into a CAD command sequence.
5. Commands are validated against the JSON schema; failures trigger LLM-based error analysis and repair.
6. Valid commands execute in FreeCAD through the controller.
7. The resulting geometry undergoes deterministic validation; failures loop back to error analysis and repair (maximum three attempts).
8. On success, the model exports to FCStd, STEP, and STL.
9. A Design Experience Record is stored for future retrieval.
10. The completed model is pushed to the frontend viewer for inspection and export.

### Flow B: Viewer Session
1. User authenticates and loads the chat or viewer route.
2. Client state hydrates from the user’s dedicated data directory.
3. The user selects or opens a model, which loads into the Three.js scene with assembly tree and part selection.
4. The user inspects the model using measurement, sectioning, explode, and navigation tools.
5. The user initiates export; local formats download instantly from the browser, while STEP and other B-rep formats are generated by the CAD conversion service and streamed to the client.

### Flow C: Image or Sketch to CAD
1. User uploads a reference sketch image through the chat interface.
2. The sketch analyzer preprocesses the image, runs OCR, detects primitives, extracts dimensions, and infers constraints.
3. The converter outputs FreeCAD commands with an appropriate scale factor.
4. The commands enter the standard CAD execution and validation flow.
5. The resulting model is exported and displayed in the viewer.

### Flow D: Dataset Selection, Audit, and Preprocessing
1. A user or administrator registers a candidate dataset with its source, ownership, intended use, license, format, and selection rationale.
2. The system places source files in quarantine, validates supported formats and configured size limits, records a manifest, and calculates content hashes.
3. Audit checks record integrity, parseability, metadata completeness, duplicates, units, coordinate systems, and applicable CAD or geometry quality results.
4. An authorized reviewer selects or rejects the candidate based on provenance, usage eligibility, and quality results.
5. Approved inputs pass through a versioned preprocessing run that records its configuration, software versions, input hashes, outputs, warnings, and status.
6. Only successfully audited and processed dataset versions are marked ready. Their metadata and audit history are stored in SQLite, while original and derived artifacts remain in user-scoped file storage.
7. Projects and generation runs reference the exact dataset version used, allowing results to be traced back to their inputs and processing history.

## 19. Technology Stack Summary

| Layer | Technology |
|-------|-----------|
| Frontend | Next.js, React, TypeScript, Tailwind CSS |
| 3D Rendering | Three.js |
| Backend Language | Python |
| Agent Orchestration | LangGraph (StateGraph, MemorySaver) |
| LLM Runtime | llama.cpp / llama-cpp-python, GGUF 4-bit quantized |
| Inference Server | FastAPI |
| CAD Kernel | FreeCAD 1.1 with OpenCASCADE |
| Conversion Service | Python stdlib HTTP server |
| Structured Output | GBNF grammar, JSON schemas |
| Structured Database | Encrypted SQLite (single-machine); PostgreSQL (multi-instance self-hosted) |
| Semantic Memory | Local vector database (derived, rebuildable index) |
| Artifact Storage | Per-user local directories; MinIO for multi-instance self-hosting |
| Prompt Engineering | Engineering-specific templates with JSON schemas |

This architecture provides a complete path from natural language intent to validated, exportable CAD geometry, supported by persistent memory, learning from prior designs, and a rich client-side visualization environment.