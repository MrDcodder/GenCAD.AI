# GenCAD.AI - Project Report

## 1. Project Overview

GenCAD.AI is a local-first, AI-assisted mechanical CAD application. It allows users to describe or inspect mechanical parts and assemblies through a browser interface, view procedural 3D geometry, edit parameters and scripts, manage cloud projects and chat history, and export models.

The current implementation contains three related but distinct application areas:

1. A React and Three.js browser CAD studio.
2. A Supabase authentication and PostgreSQL persistence integration.
3. A Python CAD and local-LLM ecosystem that includes FreeCAD control, geometry validation, parameter extraction, macro generation, sketch analysis, memory, training, and LangGraph workflows.

The browser-facing CAD studio is the active replacement UI. The Python modules are a broader research and implementation stack; several modules operate independently and are not yet connected to every browser request.

## 2. Project Objectives

- Convert natural-language design requests into structured mechanical CAD geometry.
- Provide an interactive 3D viewport for generated and editable assemblies.
- Support procedural primitives and parametric dimensions.
- Preserve projects, chat messages, and user identity in the cloud.
- Produce editable CAD scripts and browser-exportable STL geometry.
- Provide deterministic validation and bounded CAD operations.
- Support local LLM inference instead of requiring hosted model inference for local workflows.
- Use Supabase for authentication and persistent PostgreSQL data.

## 3. Technology Stack

### Frontend and Browser Runtime

| Technology | Purpose |
|---|---|
| React 19 | Component UI, state management, and application routing |
| TypeScript | Static typing for project, parameter, feature, message, and viewport contracts |
| Vite | Development server and production bundling |
| Tailwind CSS 4 | Styling and responsive layout |
| Three.js | WebGL rendering, geometry construction, cameras, lighting, and STL export |
| OrbitControls | Interactive orbit, pan, zoom, and camera damping |
| Lucide React | Interface icons |
| Express | Local web server and llama.cpp/Qwen CAD API route |
| tsx | TypeScript server execution |

### Authentication and Data

| Technology | Purpose |
|---|---|
| Supabase Auth | Google OAuth and session management |
| Supabase JavaScript Client | Browser authentication and PostgreSQL operations |
| Supabase PostgreSQL | Projects, profiles, and chat-message persistence |
| Row Level Security | User-scoped table access |
| PostgreSQL JSONB | Parameters, features, and CAD parts |

### CAD and AI Backend

| Technology | Purpose |
|---|---|
| Python | Backend agents, validation, extraction, and file processing |
| FastAPI | Local HTTP inference and CAD-task endpoints |
| llama.cpp-compatible GGUF models | Local language-model inference |
| LangGraph | State-machine orchestration for the standalone CAD agent |
| FreeCAD/OpenCASCADE | Native solid geometry, macro execution, import, and export |
| Qdrant | Optional vector/semantic memory |
| SQLAlchemy | Separate project, design, conversation, and feedback memory model |
| EasyOCR/Tesseract | Text and dimension extraction from sketches |
| OpenCV concepts and image processing | Grayscale, edges, contour analysis, and primitive detection |
| llama.cpp CUDA Server | Local Qwen 2.5 Coder 7B GGUF inference |

## 4. System Architecture

```mermaid
flowchart LR
    U[User] --> LP[Landing Page]
    LP --> AUTH[Supabase Google Auth]
    AUTH --> AP[App Router]
    AP --> W[CAD Workspace]

    W --> PV[Three.js Procedural Viewport]
    W --> PE[Parameter and Feature Editor]
    W --> PM[Project and Message Service]
    W --> EX[STL and KCL Export]

    PM --> SB[(Supabase PostgreSQL)]
    W --> GE[Express / llama.cpp CAD Endpoint]

    GE --> AI[Qwen 2.5 Coder 7B on CUDA]
    AI --> VV[Sanitized 3D Project Model]

    PV --> WC[Three.js Geometry Primitives]

    subgraph Standalone Python Stack
        FA[FastAPI/LLM Server]
        FC[FreeCAD Controller]
        GV[Geometry Validator]
        PE2[Parameter Extraction]
        MG[Macro Generation]
        AG[LangGraph CAD Agent]
        SV[Sketch-to-CAD Pipeline]
        ME[Memory and Learning]

        FA --> AG
        AG --> FC
        FC --> GV
        PE2 --> AG
        MG --> FC
        SV --> FC
        ME --> AG
    end
```

### 4.1 Actual End-to-End User Prompt Workflow

```mermaid
sequenceDiagram
    actor User
    participant Landing as Landing Page
    participant Auth as Supabase Google Auth
    participant Studio as React CAD Workspace
    participant API as Express CAD API
    participant Llama as llama.cpp Server
    participant Qwen as Qwen 2.5 Coder 7B
    participant Validator as Browser/Server Validation
    participant Three as Three.js Canvas
    participant DB as Supabase PostgreSQL

    User->>Landing: Opens GenCAD.AI
    Landing->>Auth: Selects Sign in with Google
    Auth-->>Landing: OAuth callback and session
    Landing->>Studio: Opens /studio

    User->>Studio: Types CAD prompt and mode
    Studio->>Studio: Adds current project parameters and parts
    Studio->>API: POST /api/cad/generate

    API->>API: Checks prompt, length, and current state
    API->>Llama: Ensures CUDA server health
    Llama->>Qwen: Sends system instructions and prompt
    Qwen->>Qwen: Extracts parameters and design intent
    Qwen->>Qwen: Produces CAD JSON and FreeCAD macro
    Qwen-->>Llama: Returns generated text
    Llama-->>API: Returns chat-completion content

    API->>API: Extracts JSON object
    API->>Validator: Rejects unsafe Python macro operations
    Validator-->>API: Returns validated response
    API-->>Studio: Returns result JSON and CUDA provider status

    Studio->>Studio: Sanitizes parameters and primitive parts
    Studio->>Studio: Generates or applies KCL code
    Studio->>Three: Updates project geometry and feature list
    Three->>Three: Builds procedural Three.js meshes
    Three-->>User: Displays model in the canvas

    Studio->>DB: Saves project parameters and parts
    Studio->>DB: Saves user and assistant chat messages
    User->>Studio: Edits parameters or exports
    Studio->>Three: Rebuilds viewport from edited dimensions
    Studio-->>User: Downloads STL, KCL, FCMacro, or PNG
```

1. **Application launch:** `GenCAD-AI.bat` starts the CUDA llama.cpp server on port `8080`, then starts the Express/Vite application on port `3000`, and opens the browser.
2. **Authentication:** The user signs in through Supabase Google OAuth. Google redirects to the Supabase callback, and Supabase then redirects the session back to `/studio`.
3. **Prompt submission:** The workspace captures text, modeling mode, active project name, unit, parameters, and current parts.
4. **Request handling:** Express validates the prompt and sends a detailed engineering instruction to the local llama.cpp chat-completions endpoint.
5. **Parameter extraction:** Qwen identifies dimensions, units, primitive types, holes, counts, positions, and relevant feature values.
6. **Structured JSON creation:** Qwen returns project metadata, assistant text, parameter entries, primitive geometry, KCL-style code, and FreeCAD macro code.
7. **Macro safety check:** The server rejects unsafe patterns such as `os.system`, `subprocess`, `eval`, `exec`, or direct file-system access.
8. **Browser normalization:** React sanitizes primitive types, numeric bounds, dimensions, units, IDs, and array limits before state update.
9. **Canvas generation:** `CadViewport` maps primitive types to Three.js geometries and constructs the mesh scene, lighting, datum planes, grid, and camera framing.
10. **State persistence:** Project rows and chat messages are saved to Supabase PostgreSQL using owner-based filtering and RLS.
11. **Editing:** Parameter changes update primitive dimensions, regenerate KCL, and rebuild the Three.js viewport.
12. **Export:** Visible meshes become ASCII STL, scripts become KCL text, Qwen output becomes `.FCMacro`, and the viewport becomes PNG.

## 5. Complete Feature Inventory

### 5.1 Marketing and Landing Interface

- Responsive full-width product landing page.
- GenCAD.AI wordmark and navigation to Platform, Capabilities, Workflow, and About sections.
- Google sign-in button and Supabase authentication state.
- Hero section describing parametric CAD and natural-language modeling.
- Capability cards for natural-language generation, feature-tree editing, output export, and script synchronization.
- Workflow and about sections explaining the system process.
- Current authentication and error states.
- Visual fallback handling for unavailable landing-page images.

### 5.2 Authentication

- Supabase session initialization.
- Supabase Google OAuth sign-in.
- OAuth redirect to the studio route.
- Google account metadata mapping to a common application user shape.
- Session state subscription for sign-in and sign-out events.
- User profile upsert into the `users` table.
- Sign-out and auth error display.
- Compatible `uid` identity used throughout existing workspace code.
- Row Level Security policies for user-owned profiles, projects, and messages.

### 5.3 CAD Workspace

- Studio route entry and landing/workspace route switching.
- Current project title and unit display.
- Project selection and project tabs.
- New project creation.
- Project renaming.
- Project deletion.
- Cloud project loading by owner identity.
- Auto-created starter box project for a new user/project state.
- Chat and assistant modes.
- Prompt composer and message history.
- Generate/modify request handling.
- Parameter sliders and numeric inputs.
- Feature-tree-style part visibility controls.
- Unit switching between millimeters, centimeters, and inches.
- Script editor for parameter and generated CAD code.
- Libraries modal and preset selection.
- Command palette.
- Workspace and viewport controls.

### 5.4 Procedural 3D Geometry

The active browser implementation supports these CAD primitive types:

| Primitive | Geometry implementation |
|---|---|
| Box | Three.js box geometry |
| Rounded box | Extruded rounded rectangle with bevel parameters |
| Cylinder | Three.js cylinder geometry |
| Tube | Extruded circle with a concentric circular hole |
| Sphere | Three.js sphere geometry |
| Cone/frustum | Three.js tapered cylinder geometry |
| Torus | Three.js torus geometry |
| Gear | Custom tooth shape with central bore and extruded thickness |
| Flange | Extruded disc with central bore and circular bolt-hole pattern |
| Bracket | Custom L-shaped extruded profile |
| Hex prism | Six-sided extruded solid with optional bore |

### 5.5 Viewport Features

- Perspective and orthographic camera modes.
- Isometric, front, back, top, bottom, left, and right views.
- Bounding-box fitting.
- Orbit controls with damping.
- Grid visibility.
- XZ, XY, and YZ datum plane visualization.
- Shading modes for CAD, metallic, and wireframe rendering.
- Part selection through raycasting.
- Selection highlighting.
- Visual plane and helper objects.
- Room environment reflections and ACES tone mapping.
- Software-GPU detection with antialiasing and pixel-ratio adjustments.
- WebGL framebuffer and geometry cleanup.
- PNG viewport snapshots.
- STL export of visible model geometry.

### 5.6 Parametric Editing

- Numeric parameter names and values.
- Parameter minimum, maximum, and step bounds.
- Parameter-to-part synchronization.
- Unit-aware model dimension handling.
- Name sanitization and type validation.
- KCL-style script generation.
- Script variable parsing using assignment regex.
- Parameter-clamp protection after script edits.
- Automatic feature reconstruction from primitive parts.
- Grounding of generated solids on the Y-axis.

### 5.7 Project and Chat Persistence

- Supabase `users` table for profile metadata.
- Supabase `projects` table for project state.
- Supabase `project_messages` table for conversation history.
- Project owner filtering.
- Message owner and project filtering.
- Project and message upsert operations.
- Project update and delete operations.
- Sorted project list by update time.
- Ordered chat history by creation time.
- Input sanitization and maximum field-length limits.
- JSONB storage for parameters, features, and parts.

### 5.8 Export Features

- STL export from visible Three.js meshes.
- World-matrix application for part transforms.
- Vertex-normal calculation by cross-product of triangle vectors.
- ASCII STL output with face normals and triangle vertices.
- Automatic filename sanitization.
- Browser blob and object-URL download.
- PNG snapshot capture.
- KCL-style script download.

### 5.9 AI Generation

- Express `/api/cad/generate` endpoint.
- Local llama.cpp chat-completions API.
- Text prompt, assistant mode, and current-project context input.
- Precise, Concept, and Auto mode hints.
- JSON response schema for project name, reply, change summary, parameters, parts, and script.
- Prompt-length and required-key checks.
- JSON extraction and fallback error responses.
- Parameter and primitive sanitization before canvas generation.
- FreeCAD macro safety filtering before macro export.
- Output mapped into the browser project model.
- No hosted Gemini API key or cloud billing is required for CAD text generation.

The active browser endpoint is separate from the standalone local FastAPI LLM service.

## 6. Browser Application Modules

### `App.tsx`

- Wraps the application in an error boundary and auth provider.
- Routes between landing and workspace states.
- Synchronizes sign-in state with `/studio` navigation.
- Synchronizes sign-out with `/` navigation.

### `AuthContext.tsx`

- Initializes Supabase session state.
- Maps Supabase users to application users.
- Subscribes to auth-state changes.
- Starts Google OAuth.
- Performs sign-out.
- Upserts user-profile records.

### `supabase.ts`

- Creates the browser Supabase client.
- Validates environment variables.
- Maps Supabase auth users to the workspace identity format.
- Provides a basic connection check.

### `projectService.ts`

- Lists user projects.
- Creates and updates project records.
- Deletes projects.
- Loads chat messages.
- Saves user and assistant messages.
- Sanitizes project and message fields.

### `CadViewport.tsx`

- Initializes the Three.js renderer, scene, camera, lighting, planes, grid, and controls.
- Builds and updates procedural geometry.
- Handles part selection and camera transitions.
- Supports orthographic/perspective switches.
- Captures images and exports STL.

### `CadWorkspace.tsx`

- Coordinates project state, chat state, viewport state, and workspace controls.
- Calls the generation endpoint and applies returned geometry.
- Persists projects and messages.
- Maintains view, unit, feature, parameter, and selection state.

### `LandingPage.tsx`

- Presents the public GenCAD.AI brand and capabilities.
- Starts authentication or opens the signed-in workspace.

### Utility Modules

- `cadGeometry.ts`: procedural geometry factory.
- `kclGenerator.ts`: parameter/script generation and script-to-parameter synchronization.
- `exportCad.ts`: STL serializer and browser file download.
- `validation.ts`: IDs, units, parameters, parts, features, limits, and data sanitization.
- `presets.ts`: predefined CAD project presets.

## 7. Python and AI Modules

### 7.1 Model and Inference Runtime

- `llm_manager.py`: GGUF model registration, llama-server/Python backend selection, generation, structured generation, and model lifecycle.
- `llm_server.py`: FastAPI endpoints for model listing/loading, text generation, CAD requirements, and CAD-task execution.
- `prompt_templates.py`: eight reusable prompt categories and engineering system instructions.
- `process_queries.py`: natural-language query processing support.

### 7.2 CAD Agent and Session Control

- `cad_agent.py`: standalone LangGraph agent with requirement, planning, execution, validation, repair, export, and memory stages.
- `cad_session_agent.py`: session-oriented CAD workflow coordination.
- `cad_backend_agent.py`: active FastAPI CAD-task script selector and FreeCAD child-process executor.
- `cad_analyzer.py`: CAD model analysis support.
- `cad_filter/`: query classification, preprocessing, rules, semantic classification, decision handling, and response filtering.

### 7.3 FreeCAD Controller

- `cad/controller/freecad_controller.py`: central FreeCAD operations and document control.
- `document.py`: document/body lifecycle.
- `geometry.py`: primitive and geometric operations.
- `features.py`: pads, pockets, fillets, chamfers, and feature operations.
- `sketch.py`, `sketch_new.py`: sketch and constraint operations.
- `export.py`: STEP, IGES, STL, and related export.
- `command_schema.py`: strict CAD operation and parameter schema.
- `command_protocol.py`: command protocol and execution contracts.
- `cad_platform.py`: platform abstraction around the FreeCAD environment.

### 7.4 Geometry, Parameter, and Operation Validation

- `geometry_validator.py`: deterministic bounding-box, volume, surface-area, topology, feature, and assembly checks.
- `parameter_extraction/`: schemas, prompt extraction, response parsing, unit conversion, engineering checks, and context handling.
- `parameter_validation/`: parameter, feature, structural, readiness, engineering-rule, and error validation.
- `missing_parameter_detection/`: parameter registries, missing-feature detection, and clarification prompts.
- `cad_operation_planning/`: operation registry, plan creation, dependency analysis, and plan validation.

### 7.5 Macro Generation and Execution

- `macro_generator.py`: macro generation entry point.
- `macro_generation/`: templates, operation mapping, variable management, and macro assembly.
- `step_macro_generator.py`: natural-language-to-Step/Python macro utility.
- `macro_execution/`: executor, configuration, session, and result handling.
- `macro_validation/`: syntax, security, imports, API, variable, output, and plan-consistency validation.
- `macro_freecad.FCMacro` and individual Python macro files: plate, shaft, bracket, and hole-pattern examples.

### 7.6 Sketch-to-CAD and Image Analysis

- `sketch_analyzer.py`: sketch/image analysis.
- `sketch_vectorizer.py`: image and contour vectorization.
- `vendor/sketch-to-cad/`: image preprocessing, DXF utilities, environment checks, and sketch-to-CAD conversion assets.
- OCR: text and dimension extraction.
- Canny edge detection: boundary extraction.
- Hough transforms: line and circle detection.
- Contour approximation: primitive recognition.
- Constraint inference: parallel, perpendicular, coincidence, and concentric relationships.
- Pixel-to-millimeter mapping: image scale conversion.

### 7.7 Memory and Learning

- `memory_system.py`: SQLAlchemy CAD project/design data and optional Qdrant collections.
- `learning_system.py`: design-experience records, hashes, embeddings, retrieval, and feedback.
- Working memory: LangGraph agent state for a conversation thread.
- Project memory: separate SQLAlchemy or local persistence structures.
- Semantic memory: Qdrant collections or hash-vector fallback.
- Experience replay: similarity retrieval for planning context.

### 7.8 Training and Dataset Pipeline

- `dataset_factory.py`: dataset construction utilities.
- `datasets/dataset_structure.py`: dataset and record structures.
- `training/prepare_dataset.py`: training-data preparation.
- `training/train.py`: model training entry point.
- `training/router.py`: routing trained capabilities.
- `training/export_gguf.py`: export into GGUF-compatible artifacts.
- Training data may contain natural-language CAD prompts, parameter values, geometry plans, macro code, validation records, and generated output metadata.

## 8. Main Algorithms and Techniques

### 8.1 Supabase Session and OAuth Flow

1. Initialize the browser Supabase client with project URL and publishable/anon key.
2. Read the current session.
3. Subscribe to auth state changes.
4. Map the Supabase user to application fields.
5. Start Google OAuth with a studio redirect and account-selection prompt.
6. Return through the browser OAuth callback.
7. Upsert user profile data.
8. Enter or leave the workspace according to session state.

### 8.2 Project Sanitization and Persistence

1. Sanitize project IDs and filenames.
2. Clamp parameters to minimum and maximum bounds.
3. Validate unit values and part types.
4. Limit arrays to configured maximum lengths.
5. Serialize project parts as JSON.
6. Upsert or update a Supabase row by project ID and owner ID.
7. Filter project and message retrieval by ownership.

### 8.3 Three.js Procedural Geometry

A generic CAD part is represented by:

- Part ID.
- Display name.
- Primitive type.
- XYZ position.
- XYZ rotation.
- Dimensions.
- Color.
- Metallic and roughness values.
- Visibility.

The geometry builder maps primitive type to Three.js geometry:

- Boxes use `BoxGeometry`.
- Cylinders, spheres, cones, and torus use built-in Three.js geometry.
- Hollow and patterned parts use `Shape`, `Path`, `ExtrudeGeometry`, and Boolean-style hole paths.
- Gear teeth are generated through alternating angular radius segments.
- Flange bolt holes are placed evenly around a computed bolt-circle radius.
- Hex solids use six regular-polygon vertices.
- Brackets use an L-shaped 2D profile extruded into 3D.

### 8.4 Gear Generation

For a tooth count $n$, the angular pitch is:

$$
\Delta\theta = \frac{2\pi}{n}
$$

The current generator alternates root-radius and outer-radius points across each tooth. A tooth shape is extruded and optionally beveled. The bore is represented as a circular hole in the extruded shape.

### 8.5 Flange Bolt-Circle Generation

For bolt-hole count $n$, hole index $i$, and bolt-circle radius $r$, the hole position is:

$$
x_i = r\cos\left(\frac{2\pi i}{n}\right)
$$

$$
y_i = r\sin\left(\frac{2\pi i}{n}\right)
$$

The implementation computes a safe hole radius from flange geometry and the spacing between adjacent bolt holes.

### 8.6 Camera and View Fitting

The viewport computes a bounding box around the part group. The framing radius is the maximum bounding-box dimension divided by two. Camera distance for perspective fitting is:

$$
d = \frac{r \times 1.4}{\tan(FOV/2)}
$$

where $r$ is the bounding radius and $FOV$ is the camera vertical field of view.

Camera transitions use a 0.6-second ease-in/ease-out function and animated camera position and target.

### 8.7 STL Triangulation and Normal Calculation

The exporter traverses visible meshes and:

1. Updates world matrices.
2. Reads position buffers and indexes.
3. Applies the mesh world matrix to each vertex.
4. Builds vectors between triangle vertices.
5. Crosses the vectors to produce a triangle normal.
6. Normalizes the normal.
7. Writes each triangle in ASCII STL format.

For vertices $A$, $B$, and $C$, the normal is:

$$
\vec{n} = \frac{(C-B)\times(A-B)}{|(C-B)\times(A-B)|}
$$

### 8.8 KCL Script and Bidirectional Parameter Sync

The script generator converts parameters and primitive dimensions into KCL-style text. Common operations include rectangles, extrusions, circles, gear construction, flange construction, brackets, and hex prisms.

The script parser extracts assignments using a regular expression and maps matching names back to parameter entries. Values are clamped against parameter bounds. Primary parameter values such as length, width, height, radius, inner radius, thickness, tooth count, and bolt-hole count are synchronized back to primitive dimensions.

### 8.9 Input Sanitization

- IDs allow only alphanumeric characters, underscores, and hyphens.
- Filenames allow only alphanumeric characters, dots, underscores, and hyphens.
- Numeric values are converted to finite numbers and clamped.
- Units are restricted to `mm`, `cm`, and `in`.
- Primitive types are restricted to the defined set.
- Colors are restricted to six-digit hex values.
- Strings are length-limited before persistence.
- Array lengths are bounded.

### 8.10 LangGraph Agent State Machine

The standalone agent uses a graph of nodes and conditional routing:

1. Input analysis.
2. Requirement extraction.
3. Completeness evaluation.
4. Clarifying-question generation.
5. User-interaction pause.
6. Design planning.
7. CAD operation planning.
8. Command validation.
9. FreeCAD execution.
10. Geometry validation.
11. Error analysis.
12. Repair.
13. Export.
14. End.

A repair counter limits retries. Validation failure routes to error analysis and repair, while successful geometry proceeds to export and memory storage.

### 8.11 Requirement Completeness and Question Prioritization

Requirement fields are assigned impact scores and categories. Questions are prioritized by:

$$
score = \min(base \times categoryWeight \times requiredBoost
\times (1+0.1d) \times (1+0.05u), 1.0)
$$

where $d$ is the number of direct dependents and $u$ is the number of fields an answer may unlock.

High-impact, required fields are selected before optional or low-impact fields. The current implementation also contains a completeness implementation caveat: its denominator is the remaining required status set, so the numerical score can be all-or-nothing rather than a linear percentage.

### 8.12 Experience Retrieval and RAG

The learning module creates experience records containing prompts, requirements, CAD plans, generated files, validation outcomes, retries, and feedback.

Deduplication hashes are computed using:

- A SHA-256 hash of sorted requirement JSON.
- A SHA-256 hash of normalized prompt text.

Each hash is reduced to 16 hexadecimal characters for record identity. Similar experiences are requested before design planning and can be inserted into the planning context.

The Qdrant hash-vector fallback uses 16 MD5 bytes expanded to 384 dimensions. It is a deterministic placeholder, not a semantic embedding model. For local fallback search, requirements are compared using shared top-level-key overlap divided by the larger key count.

### 8.13 Structured JSON and Grammar Techniques

- Prompt instructions require JSON output.
- GBNF grammar support constrains generic JSON syntax.
- The first JSON object is parsed from model output.
- JSON syntax is parsed independently of JSON schema compliance.
- A separate CAD command validator checks operation names and parameters before FreeCAD execution.
- Component and parameter mapping convert structured values into CAD operations.

### 8.14 Deterministic Geometry Validation

The standalone validator computes:

- Bounding box.
- Volume.
- Surface area.
- Solid count.
- Face, edge, and vertex count.
- Topological validity.
- Hole diameter and position.
- Fillet and chamfer dimensions.
- Pad and pocket dimensions.
- Assembly intersections.
- Clearance violations.

Validation reports store expected, actual, tolerance, and pass/fail fields. Failed reports can trigger repair.

### 8.15 Keyword-Based CAD Task Execution

The current FastAPI `/cad/task` route selects fixed templates using ordered prompt keywords:

1. Screw or bolt.
2. Plate.
3. Hole pattern.
4. Shaft.
5. Generic block.

It writes a FreeCAD Python script and executes `FreeCADCmd` with `shell=False`. Success requires an exit code of zero and an expected STL file. This path currently uses hard-coded dimensions and does not extract all dimensions from free text.

### 8.16 Sketch and Image Processing Pipeline

1. Image preprocessing and grayscale conversion.
2. Contrast enhancement.
3. Canny edge detection.
4. OCR text extraction.
5. Hough line and circle detection.
6. Contour approximation.
7. Primitive classification.
8. Unit and dimension association.
9. Constraint inference.
10. Pixel-to-millimeter scale conversion.
11. FreeCAD command generation.

### 8.17 Macro Validation

Macro validation checks:

- Python syntax.
- Variables and undeclared values.
- Security-sensitive operations.
- Imports.
- API availability and naming.
- Operation plan consistency.
- Generated output existence and validity.

### 8.18 Training Pipeline

The training subsystem prepares datasets, formats records, optionally performs model training, converts or exports a result, and may produce GGUF-compatible output. It includes prompt, parameter, operation, validation, and macro relationships.

## 9. Data Model

### 9.1 Browser Application User

```text
uid
email
displayName
photoURL
emailVerified
```

### 9.2 Supabase User

```text
id
 display_name
email
photo_url
created_at
updated_at
```

### 9.3 Supabase Project

```text
id
owner_id
name
active_file_name
unit
kcl_code
parameters JSONB
features JSONB
parts JSONB
created_at
updated_at
```

### 9.4 Supabase Chat Message

```text
id
project_id
owner_id
role
text
mode
summary
created_at
```

### 9.5 CAD Parameter

```text
name
value
unit
min
max
step
```

### 9.6 CAD Feature

```text
id
name
kind
axisLabel
visible
partId
```

### 9.7 CAD Part

```text
id
name
type
position [x, y, z]
rotation [rx, ry, rz]
dimensions
color
metalness
roughness
visible
```

### 10.1 OAuth and Session Workflow

Google OAuth uses the Supabase callback rather than a direct application callback:

```text
Browser -> Supabase Google provider -> Google -> Supabase callback -> application /studio
```

The Google Cloud OAuth client registers:

```text
https://gzdlejzgydmciwjzp.supabase.co/auth/v1/callback
```

Supabase owns the provider exchange and browser session. It then redirects the user back to an allowed application URL such as:

```text
http://127.0.0.1:3000/studio
```

The Google Client Secret must remain in Supabase's provider configuration, not in the browser, source code, or public environment file.

## 10. Database and Supabase Security

- Supabase Auth owns user identity.
- Application data uses Supabase PostgreSQL.
- User profile rows use `auth.uid() = id`.
- Project rows use `auth.uid() = owner_id`.
- Message rows use `auth.uid() = owner_id`.
- RLS enables owner-only CRUD in normal browser sessions.
- Service-role credentials must not be placed in browser environment variables.
- The browser uses only the project URL and public anon/publishable key.

The schema is provided in `gencad.ai_UI/supabase/schema.sql` and must be executed in the Supabase SQL editor before project persistence is used.

## 11. Development and Build Stages

### Stage 1: Requirements and Interface Design

- Define mechanical CAD scope.
- Design landing-page and studio concepts.
- Define user workflow.
- Define viewer, project, chat, feature-tree, and export interactions.

### Stage 2: Frontend Infrastructure

- Create Vite and React application.
- Configure TypeScript and Tailwind CSS.
- Establish application routes and error handling.
- Create the landing and workspace components.

### Stage 3: CAD Rendering

- Integrate Three.js.
- Build procedural primitives.
- Configure orbit controls and camera views.
- Implement lighting and visualization modes.
- Implement parameter and feature synchronization.

### Stage 4: Authentication

- Replace prototype/mock authentication with Supabase Auth.
- Configure Google OAuth through Supabase.
- Register the Supabase callback in Google Cloud Console.
- Map Supabase sessions to workspace identity.
- Implement sign-in and sign-out state.

### Stage 5: Persistence

- Replace Firebase storage calls with Supabase PostgreSQL calls.
- Define projects, profiles, and messages tables.
- Add RLS policies.
- Implement project and chat CRUD services.

### Stage 6: AI Integration

- Add local Qwen/CUDA Express generation endpoint.
- Define CAD JSON response schema.
- Sanitize generated parameters and geometry.
- Update project state from model responses.

### Stage 7: Local CAD Intelligence

- Implement or integrate the Python LLM runtime.
- Add prompt templates and structured output.
- Build the LangGraph CAD agent.
- Implement CAD command plans and deterministic validation.
- Add repair and memory stages.

### Stage 8: Export and File Handling

- Implement KCL-style script generation.
- Implement PNG snapshots.
- Implement ASCII STL export.
- Preserve browser-safe downloads.

### Stage 9: Validation and Testing

- Run the Vite production build.
- Run TypeScript checking.
- Test browser startup and route rendering.
- Repair missing imports and JSX/build errors.
- Inspect browser console output.

### Stage 10: Deployment Preparation

- Add environment configuration.
- Maintain the local BAT/PowerShell session lifecycle and process shutdown.
- Configure the Supabase schema and authentication provider.
- Configure production callback URLs.
- Prepare local and container deployment scripts.
- Document remaining external service requirements.

## 12. Testing and Quality Measures

- TypeScript static validation through `tsc --noEmit`.
- Vite production compilation.
- Browser smoke testing through the internal browser.
- React error boundary coverage.
- Input boundary checks and sanitization limits.
- CAD type and unit validation.
- Numeric clamping and finite-number checks.
- Max array and string lengths.
- Supabase RLS ownership restrictions.
- Health and service fallback patterns in the broader backend.
- Python unit test files for extraction, parameter validation, FreeCAD controller behavior, filter behavior, and structured JSON generation.

## 13. Current Integration Status

### Implemented and Active

- Replaced Vite UI.
- Supabase browser client and Google OAuth code.
- Supabase project/message persistence code.
- Supabase profile upsert code.
- Three.js viewport and procedural geometry.
- Parameter synchronization and KCL generation.
- PNG and STL browser export.
- Express local-Qwen CAD-generation endpoint.
- BAT/PowerShell launcher for Qwen CUDA and the web application.
- Production build and TypeScript check.
- Internal browser rendering.

### Requires External Configuration

- Supabase SQL schema must be applied.
- Google OAuth provider must be enabled in Supabase.
- Supabase redirect URLs must include the local and production callback origins.
- `QWEN_URL` must point to the local llama.cpp server, normally `http://127.0.0.1:8080`.
- Google OAuth credentials are required in the provider dashboard.

### Broader Stack Still Separate or Partially Integrated

- The standalone LangGraph CAD agent is separate from the active browser Qwen endpoint.
- The FastAPI `/cad/task` keyword backend is separate from the browser `/api/cad/generate` endpoint.
- The browser now calls the local llama.cpp/Qwen runtime directly.
- Supabase project persistence is active only after the SQL schema and RLS policies are applied.
- Some memory, training, Qdrant, and dataset modules are standalone rather than fully wired into the browser workflow.
- The standalone sketch pipeline requires external OCR and CAD runtime configuration.

## 14. Limitations and Risks

- Browser geometric solids are procedural approximations, not a native B-rep feature kernel.
- KCL generation is script-like and requires validation against an actual CAD kernel.
- Generated STL geometry is a tessellated output, not guaranteed manufacturing-ready B-rep geometry.
- Qwen responses remain dependent on prompt adherence and local model quality.
- The hash-vector fallback is not semantic embedding.
- The question-engine completeness score needs correction for a true percentage calculation.
- The FastAPI keyword task route uses fixed dimensions and ordered template selection.
- The local GGUF structured-output grammar currently does not strictly validate every JSON schema field.
- Supabase RLS must be present and correctly deployed for owner isolation.
- Cross-system persistence differs between the browser UI, Supabase, Python memory, SQLite, PostgreSQL/MinIO, and file storage.
- Local model files, CUDA/llama.cpp availability, FreeCAD, and Supabase determine feature availability.

## 15. Future Development Scope

- Connect the local LangGraph and GGUF pipeline to the browser studio.
- Replace KCL-style placeholders with a validated kernel format or native CAD API commands.
- Add real STEP, IGES, OBJ, 3MF, and DXF exports to the replacement UI.
- Add native sketch and feature editing.
- Add assembly constraints and collision checking.
- Add real-time collaborative editing.
- Add deterministic geometry verification for generated primitives.
- Add a production embedding model for experience retrieval.
- Add dataset provenance and versioning to the browser workflow.
- Add automated integration tests for OAuth, RLS, project CRUD, chat persistence, AI output, and STL generation.
- Deploy Supabase migrations through version-controlled tooling.
- Integrate observability, audit logs, backup, recovery, and quota monitoring.

## 16. Commands Used for the Application

```powershell
cd gencad.ai_UI
pnpm run dev
pnpm run build
pnpm run lint
```

The development server runs the Express/TypeScript server and Vite middleware on port `3000`.

## 17. Main Repository Locations

- Browser application: `gencad.ai_UI/`
- Browser source: `gencad.ai_UI/src/`
- Express/Qwen server: `gencad.ai_UI/server.ts`
- Supabase client: `gencad.ai_UI/src/supabase.ts`
- Supabase auth: `gencad.ai_UI/src/context/AuthContext.tsx`
- Supabase project service: `gencad.ai_UI/src/services/projectService.ts`
- Database schema: `gencad.ai_UI/supabase/schema.sql`
- Python AI/CAD stack: `Chat Model/`
- System architecture: `system_architecture.md`
- Backend architecture: `backend_architecture.md`
- Frontend architecture: `frontend_architecture.md`
- Database architecture: `database_architecture.md`
- LLM architecture: `llm_architecture.md`

## 18. Report Conclusion

GenCAD.AI combines a browser-based parametric 3D CAD workspace with Supabase identity and persistence, local Qwen/CUDA geometry generation, Three.js visualization, and an extensive Python CAD research stack. The current replacement UI provides a complete interactive shell for landing, authentication, project handling, geometry editing, chat, viewport operations, and export.

The most mature browser-facing stages are interface rendering, Supabase authentication, project persistence, procedural geometry, parameter synchronization, and STL/script export. The more advanced FreeCAD, LangGraph, local-LLM, macro-validation, sketch, memory, and training systems provide the project's deeper CAD and AI capabilities but remain partly standalone or awaiting full end-to-end integration.
