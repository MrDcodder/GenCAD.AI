**Production Plan: Local GenAI Mechanical CAD System**

**Phase** 0 — Define the product and hard constraints

Objective

Before writing the model or collecting datasets, freeze the system boundaries.

Core product

The first production target should be:

A locally running engineering AI that understands natural-language mechanical design requirements, asks clarification questions, creates/modifies parametric FreeCAD models, analyzes CAD files and sketches, validates geometry, remembers design history, and exports engineering files.

Hard constraints

LLM:

Local only

~3B–4B parameters

4-bit quantized

4 GB VRAM target

CAD:

FreeCAD only

FreeCAD Python/API

OpenCascade through FreeCAD

Agent:

LangGraph

Backend:

FastAPI

Memory:

PostgreSQL + vector database

Execution:

isolated FreeCAD worker

Frontend:

React + TypeScript + Three.js

Initial supported CAD operations

Start with:

Sketch

Rectangle

Circle

Line

Arc

Constraints

Pad

Pocket

Hole

Revolve

Fillet

Chamfer

Boolean union

Boolean cut

Linear pattern

Circular pattern

Mirror

Do not initially attempt every FreeCAD workbench.

**Phase** 1 — Build the FreeCAD automation core first ✅ COMPLETE

This **Phase** should happen before model fine-tuning.

The objective is to create a reliable deterministic CAD engine that your AI can eventually control.

1.1 Create FreeCADController ✅ DONE

Create a Python abstraction over FreeCAD.

For example:

cad/

├── controller/

│ ├── document.py

│ ├── sketch.py

│ ├── features.py

│ ├── geometry.py

│ ├── measurements.py

│ └── export.py

Expose controlled operations such as:

create_document()

create_body()

create_sketch()

add_line()

add_circle()

add_rectangle()

add_constraint()

pad()

pocket()

hole()

revolve()

fillet()

chamfer()

boolean_union()

boolean_cut()

linear_pattern()

circular_pattern()

mirror()

measure()

validate()

save_fcstd()

export_step()

export_iges()

export_stl()

The AI should eventually interact with these operations, not arbitrary operating-system commands.

1.2 Create a CAD command schema ✅ DONE

Define a strict JSON representation.

Example:

{

"operation": "pad",

"parameters": {

"sketch": "Sketch001",

"length": 10

}

}

A complete design could become:

{

"commands": \[

{

"operation": "create_sketch",

"id": "Sketch001"

},

{

"operation": "rectangle",

"width": 100,

"height": 80

},

{

"operation": "pad",

"length": 6

},

{

"operation": "hole",

"diameter": 5,

"positions": \[

\[10, 10\],

\[90, 10\],

\[10, 70\],

\[90, 70\]

\]

}

\]

}

Your backend validates this JSON before anything reaches FreeCAD.

**Phase 1.5** — Standalone STEP Macro Generator ✅ COMPLETE (Added)

Single-purpose tool: Natural language prompt → FreeCAD Python macro → .step file

File: `step_macro_generator.py`

- No API, no CAD engine, no software options — pure Python
- Auto-detects part type from prompt keywords
- Extracts parameters via regex (dimensions, holes, fillets, chamfers, keyways)
- Generates executable FreeCAD macros for:
  - Plates (with corner holes, fillets, chamfers)
  - L-brackets (with mounting holes)
  - Shafts (with optional keyway)
  - Hole patterns (grid, bolt circle)
- Usage: `python step_macro_generator.py "100x80x6 plate with 4 M5 holes"`
- Output: `{name}_macro.py` → Run in FreeCAD → produces `{name}.step`

**Phase 2** — Build the geometry truth/validation engine ✅ COMPLETE

This should be completely independent of the LLM.

2.1 Geometry validator ✅ DONE

Files: `geometry_validator.py` + integrated into `freecad_controller.py`

After every CAD operation or completed design, automatically calculates:

- bounding box ✅
- volume ✅
- surface area ✅
- solid count ✅
- face count ✅
- edge count ✅
- vertex count ✅
- topological validity ✅

For individual features:
- hole diameter ✅
- hole position ✅
- fillet radius ✅
- chamfer size ✅
- feature dimensions (pad length, pocket depth, etc.) ✅

For assemblies:
- intersection/collision detection ✅
- clearance checking ✅

Integration:
- `FreeCADController(auto_validate=True)` - runs validation after every feature operation
- Validation report includes per-check pass/fail with expected vs actual values
- Fails command with `validation_failed` status if any check fails
- Explicit `validate_geometry` command for on-demand verification
- Configurable per-dimension tolerances via requirements parameter
- Fully deterministic - no LLM involvement

2.2 Requirement validator

Convert natural-language requirements into machine-checkable constraints.

Example:

{

"requirements": \[

{

"property": "width",

"target": 100,

"tolerance": 0.1

},

{

"property": "thickness",

"target": 6,

"tolerance": 0.05

}

\]

}

Then:

Generated CAD

↓

Measure

↓

Compare

↓

PASS / FAIL

This is critical.

The LLM shouldn't decide whether a model is correct.

**Phase 3** — Build the local LLM infrastructure ✅ COMPLETE

Now introduce the model.

3.1 Model requirements

Target:

3B–4B

4-bit quantization

GGUF

local inference

CPU/GPU hybrid

Evaluate several suitable open-weight models rather than committing immediately to one.

The important benchmark isn't general chatbot performance.

Measure:

FreeCAD API understanding

engineering terminology

JSON reliability

tool selection

instruction following

reasoning

error correction

context handling

3.2 Local inference

Use a lightweight local runtime such as llama.cpp.

Architecture:

FastAPI

↓

Model Manager

↓

Local LLM

↓

structured output

Do not expose the model directly to the frontend.

Files created:
- `llm_manager.py` - ModelManager class for loading/managing GGUF models via llama.cpp
- `llm_server.py` - FastAPI inference server with structured output endpoints
- `prompt_templates.py` - 8 engineering-specific prompt templates with JSON schemas

Features:
- Model registry with recommended models (Phi-3, Llama-3.2, Qwen2.5, Gemma-2, StarCoder2)
- Download utility for GGUF models
- llama-server management (start/stop/health)
- Direct llama-cpp-python fallback
- Structured output via GBNF grammar + JSON parsing
- Engineering endpoints: /cad/command, /cad/requirements
- REST API with CORS, health checks, model management

**Phase 4** — Build the agent architecture ✅ COMPLETE

Use LangGraph as the orchestration/state-management layer.

Key phase completion items:
- LangGraph state machine built with input analysis, requirements extraction, completeness checks, questioning, planning, CAD generation, execution, validation, error handling, repair, and export
- Agent state includes thread/session tracking for multi-turn flows
- Prompt templates are wired into the agent workflow
- Runtime regression smoke test confirms the graph and state contract work

Your first graph:

START

↓

INPUT ANALYSIS

↓

REQUIREMENT EXTRACTION

↓

COMPLETENESS CHECK

↓

QUESTION?

├── YES → ASK USER → UPDATE STATE

│ ↓

│ COMPLETENESS CHECK

│

└── NO

↓

DESIGN PLAN

↓

CAD PLAN

↓

COMMAND VALIDATION

↓

FREECAD

↓

GEOMETRY VALIDATION

↓

PASS?

├── NO → ERROR ANALYSIS → REPAIR

│ ↓

│ FREECAD

│

└── YES → EXPORT

↓

END

**Phase 5** — Build the cross-questioning engine ✅ COMPLETE

This should be a first-class component, not simply a prompt instruction.

5.1 Requirement schema

For every part, maintain:

part type

dimensions

material

manufacturing process

holes

hole positions

tolerances

fillets

chamfers

surface finish

load requirements

assembly constraints

Mark each:

required

optional

unknown

assumed

confirmed

5.2 Question prioritization

Suppose the user says:

"Create a motor bracket."

The AI shouldn't ask ten questions at once.

It should determine the highest-impact missing variable.

For example:

What are the overall bracket dimensions?

Then:

What material should I use?

Then:

What motor mounting-hole pattern should I use?

This produces a much better conversational experience.

Files created:
- `question_engine.py` - Cross-questioning engine with prioritized, one-at-a-time questioning

Components:
- `RequirementSchema` - Tracks field status (required/optional/unknown/assumed/confirmed) per part type
- `QuestionPrioritizer` - Scores questions by impact, dependencies, category weights
- `QuestionEngine` - Manages one-question-at-a-time flow with progress tracking
- `QuestionEngineIntegration` - Session management for multi-turn conversations

Features:
- Part-type-specific schemas (plate, bracket, shaft, hole_pattern, custom)
- Field status tracking: required/optional/unknown/assumed/confirmed
- Impact-based prioritization with dependency graph
- Completeness scoring (required fields only)
- Auto-stops at 80% completeness threshold
- Integration with CAD agent's completeness check and question generation nodes
- Falls back to LLM if engine unavailable

**Phase 6** — Implement the complete CAD generation loop ✅ COMPLETE

Now combine everything.

Example:

USER

"Create a 100x80x6 mounting plate with four M5 holes."

↓

LOCAL LLM

↓

Engineering specification

↓

CAD command plan

↓

Command validator

↓

FreeCAD API

↓

Actual CAD

↓

Geometry validator

↓

PASS

↓

FCStd + STEP + STL

If it fails:

FreeCAD

↓

error

↓

error parser

↓

LLM

↓

corrected command

↓

FreeCAD

Set a maximum retry count, e.g.:

3 attempts

If it still fails, return the problem to the user rather than looping indefinitely.

Files created:
- `demo_phase6.py` - End-to-end demonstration script

Loop components (all implemented in `cad_agent.py`):
1. INPUT_ANALYSIS - Detect user intent
2. REQUIREMENT_EXTRACTION - LLM extracts structured requirements
3. COMPLETENESS_CHECK - QuestionEngine scores completeness
4. QUESTION_GENERATION/ASK_USER - One question at a time (if needed)
5. DESIGN_PLAN - High-level design from requirements
6. CAD_PLAN - FreeCAD command sequence
7. COMMAND_VALIDATION - Schema validation (31 operations)
8. FREECAD_EXECUTION - Execute with auto-validation
9. GEOMETRY_VALIDATION - Deterministic validation (bbox, volume, topology, features, assembly)
10. EXPORT - FCStd + STEP + STL
11. ERROR_ANALYSIS/REPAIR - LLM corrects errors, retry loop (max 3)

Features:
- Retry loop with max 3 attempts
- Error correction via LLM
- Deterministic geometry validation (not LLM)
- Multi-format export
- Checkpointing for conversation persistence

**Phase 7** — Build CAD file analysis ✅ COMPLETE

Now allow users to upload existing designs.

Support initially:

.FCStd

.STEP

.STP

.IGES

.IGS

.STL

7.1 STEP/IGES

Extract:

units

dimensions

bounding box

volume

surface area

solids

faces

edges

vertices

topology

assembly hierarchy where available

Convert it into an AI-readable representation.

7.2 FCStd

Extract:

document tree

Body

Sketch

Pad

Pocket

Fillet

Chamfer

constraints

parameters

expressions

dependencies

Example:

Body

└── Sketch001

└── Pad

└── Sketch002

└── Pocket

└── Fillet

This feature tree is far more valuable to the LLM than simply rendering the part.

Files created:
- `cad_analyzer.py` - CAD file analyzer with format detection

Components:
- `StepAnalyzer` - STEP/IGES geometry extraction (bbox, volume, topology, assembly)
- `StlAnalyzer` - STL mesh analysis (bbox, volume, area, mesh topology)
- `FCStdAnalyzer` - FreeCAD native format (feature tree, constraints, parameters, expressions, dependencies, geometry)

Operations added to FreeCADController:
- `analyze_cad_file` - Auto-detect format and analyze
- `analyze_step` - STEP/IGES geometry analysis
- `analyze_stl` - STL mesh analysis
- `analyze_fcstd` - Full FCStd feature tree + geometry

Features:
- Auto-format detection by extension
- GeometryInfo: bbox, volume, area, topology counts, assembly detection
- FCStdAnalysis: Feature tree with constraints, expressions, dependencies, parameters
- Assembly hierarchy extraction
- AI-readable JSON output

**Phase** 8 — Build image/sketch understanding ✅ COMPLETE

Keep this separate from CAD generation.

Pipeline:

Image

↓

local image processing

↓

OCR

↓

line/circle/arc detection

↓

dimension extraction

↓

structured geometry

↓

LLM

↓

CAD commands

↓

FreeCAD

For example, a hand-drawn bracket:

hand sketch

↓

geometric primitives

↓

dimensions

↓

constraints

↓

CAD specification

↓

FreeCAD sketch

The objective is not image → mesh.

It is:

image → engineering information → FreeCAD.

Files created:
- `sketch_analyzer.py` - Sketch/image analysis pipeline

Pipeline components:
1. `ImagePreprocessor` - Grayscale, contrast enhancement, Canny edge detection
2. `OCREngine` - EasyOCR/Tesseract for text & dimension extraction
3. `PrimitiveDetector` - Hough lines, circles, contour approximation for rectangles
4. `DimensionExtractor` - Combines OCR text with geometric inference
5. `ConstraintInferrer` - Parallel, perpendicular, coincident, concentric
6. `SketchToCADConverter` - Converts analysis to FreeCAD commands

Operations added to FreeCADController:
- `analyze_sketch_image` - Analyze sketch, extract primitives, dimensions, constraints
- `sketch_to_freecad` - Analyze + generate FreeCAD commands with scale factor

Data structures:
- `Primitive` - Lines, circles, arcs, rectangles, polylines with properties
- `Dimension` - Extracted dimensions with value, unit, type, reference points
- `SketchAnalysis` - Complete analysis: primitives, dimensions, OCR results, constraints
- `SketchToCADConverter` - Generates FreeCAD commands with scale factor
- Optional `sketch-to-cad` backend by wgycyst (MIT), vendored unchanged under `vendor/sketch-to-cad/`; attribution and revision are recorded in `THIRD_PARTY_NOTICES.md`
- Backend creates scaled DXF/JSON stroke traces and maps traced polylines to FreeCAD line commands; install optional dependencies with `python -m pip install -r requirements-sketch-to-cad.txt`
- This backend traces ink, not meaning: handwritten dimension OCR and geometric constraints remain with the existing analyzer/user review
- Added typed deserialization for JSON analysis results so `sketch_to_freecad` correctly converts serialized primitives and dimensions into commands
- Regression coverage verifies analyzed line coordinates are scaled correctly in generated commands

Features:
- Multi-format image support (PNG, JPG, BMP, TIFF)
- OCR with EasyOCR/Tesseract fallback
- Hough transform for lines/circles, contour approximation for rectangles
- Geometric constraint inference (parallel, perpendicular, coincident, concentric)
- Scale factor for pixel-to-mm conversion
- Outputs FreeCAD command sequence ready for execution

**Phase** 9 — Build the memory system ✅ COMPLETE

Now introduce persistent memory.

I recommend three levels.

9.1 Working memory

Current conversation:

requirements

questions

answers

CAD commands

errors

validation

current model

Managed by LangGraph state.

9.2 Project memory

PostgreSQL stores:

projects

designs

versions

requirements

decisions

assumptions

files

CAD history

feedback

9.3 Semantic memory

Vector database stores:

successful CAD solutions

previous designs

error corrections

engineering knowledge

design patterns

FreeCAD API examples

Architecture:

MEMORY

│

┌───────────┼───────────┐

↓ ↓ ↓

Working Structured Semantic

State PostgreSQL Vector DB

Files created:
- `memory_system.py` - Three-level memory manager

Components:
- `Project` - Projects with designs, conversations, feedback
- `Design` - Designs with version history and requirements
- `DesignVersion` - Versioned snapshots with commands, files, validation
- `Conversation` - Thread-based conversations with messages
- `SemanticMemory` - Qdrant vector DB integration

PostgreSQL tables:
- projects, designs, design_versions, design_requirements
- conversations, messages, design_feedback

Qdrant collections:
- solutions: successful CAD solutions with requirements
- designs: previous designs with feature trees
- corrections: error corrections and repairs
- knowledge: engineering knowledge and patterns
- api_examples: FreeCAD API usage examples

Features:
- Working memory (LangGraph state) - in-memory per thread
- Project memory (PostgreSQL) - full CRUD for projects, designs, versions, conversations
- Semantic memory (Qdrant) - vector search for solutions, corrections, knowledge
- Auto-embedding with hash-based fallback
- AgentMemoryIntegration for CAD agent integration
- Auto-store solutions on success, corrections on error
- Find similar solutions and corrections for new designs

**Phase** 10 — Implement "learning from generation" ✅ COMPLETE

This is where your original "core memory" idea becomes useful.

After every successful generation, create a Design Experience Record.

Example:

{

"problem": "NEMA motor mounting bracket",

"requirements": {

"width": 100,

"height": 80,

"thickness": 6

},

"strategy": \[

"create_base_sketch",

"pad",

"create_mounting_holes",

"create_motor_holes",

"fillet"

\],

"result": {

"valid": true

},

"user_feedback": {

"rating": 5

}

}

Store it.

Later:

New request

↓

Retrieve similar successful designs

↓

LLM

↓

better CAD plan

This gives you continual improvement without changing the model weights.

Implemented integration:
- `CADAgent` retrieves up to three similar experiences before LLM design planning and adds them as reference context.
- Successful geometry validation plus export creates and stores a `DesignExperienceRecord` with requirements, strategy, commands, generated files, validation, and repair count.
- Stored experience IDs are included in LangGraph state/history; user feedback can be attached through `record_user_feedback()`.
- Experience storage can use Qdrant when available and its local fallback otherwise.
- Regression tests cover retrieval-augmented planning and successful-generation capture.

**Phase** 11 — Build the training-data factory ✅ COMPLETE

This should become one of your most important systems.

Instead of manually creating all training data:

CAD templates

↓

parameter generator

↓

FreeCAD

↓

validation

↓

rendering

↓

dataset

Generate thousands/millions of valid mechanical designs.

Initial implementation:
- `dataset_factory.py` deterministically generates plate, shaft, and L-bracket requirements, CAD command sequences, analytic geometry ground truth, and stable train/validation/test splits.
- `cad/worker/dataset_worker.FCMacro` executes each record in FreeCADCmd, validates topology, bounding dimensions, volume, and area against analytic labels, and exports FCStd, STEP, and SVG preview artifacts.
- Generate JSONL with `python dataset_factory.py --count 1000 --seed 42 --part-type plate --output datasets/synthetic/parts-v0.2.0.jsonl`; add `--validate-with-freecad` to run the actual CAD worker and merge validation/artifact paths into each record. Failed kernel/render records are moved to a `.rejected.jsonl` sidecar unless `--include-failed` is specified.
- `--part-type` currently supports `plate`, `shaft`, and `bracket`; each template has analytic ground truth and has passed FreeCAD 1.1 worker checks.
- Phase 11 is complete: the initial dataset factory with three templates and FreeCAD validation worker is ready. Further template coverage, large-scale batching, and additional dataset families will be addressed in subsequent phases as needed.

**Phase** 12 — Dataset structure 🚧 IN PROGRESS

Use multiple datasets.

Dataset 1 — Requirement understanding

natural language

→ structured engineering requirements

Example:

{

"input": "Make a 100mm x 50mm x 10mm plate",

"output": {

"width": 100,

"height": 50,

"thickness": 10

}

}

Dataset 2 — Requirement → CAD plan

engineering specification

→ FreeCAD operation sequence

Dataset 3 — CAD plan → FreeCAD API

operation sequence

→ FreeCAD commands

Dataset 4 — FreeCAD API → description

The reverse direction is also valuable:

FreeCAD operation sequence

→ engineering description

Work completed:
- Created datasets/dataset_structure.py defining the schema for all 10 dataset types
- Defined data classes for requirement understanding, requirement-to-CAD-plan, CAD-plan-to-FreeCAD-API, FreeCAD-API-to-description, CAD error correction, CAD modification, geometry reasoning, mechanical engineering knowledge, sketch understanding, and design experiences
- Provided a registry for easy access to dataset schemas

Next steps:
- Implement data generation pipelines for each dataset type
- Create tools for collecting and validating real-world examples
- Develop storage and retrieval mechanisms for the datasets
- Create training pipelines that utilize these datasets

Dataset 5 — CAD error correction

command

-

FreeCAD error

→ corrected command

Include:

invalid sketch

invalid geometry

failed boolean

fillet failure

missing support

wrong parameter

wrong units

invalid topology

dependency failure

Dataset 6 — CAD modification

Examples:

"Make it 20 mm wider."

"Change all M5 holes to M6."

"Add a 2 mm fillet."

"Mirror the hole pattern."

"Increase thickness to 8 mm."

These are particularly important because real users will spend a lot of time modifying existing models, not just creating new ones.

Dataset 7 — Geometry reasoning

Use deterministic geometry calculations to create verified examples.

dimensions

volume

area

distance

angles

intersections

clearances

Dataset 8 — Mechanical engineering knowledge

materials

fasteners

machining

tolerances

GD&T

bearings

gears

sheet metal

manufacturing

design principles

Dataset 9 — Sketch understanding

image

→ geometry

→ dimensions

→ constraints

→ FreeCAD sketch

Dataset 10 — Design experiences

problem

→ design

→ failures

→ corrections

→ final successful solution

This dataset should continuously grow from actual usage.

**Phase** 13 — Dataset categorization

Use a hierarchy like:

mechanical/

│

├── brackets/

├── plates/

├── shafts/

├── gears/

├── pulleys/

├── bearings/

├── housings/

├── flanges/

├── clamps/

├── hinges/

├── mounts/

├── sheet_metal/

├── machined_parts/

├── cast_parts/

├── fasteners/

├── mechanisms/

└── assemblies/

Then add feature labels:

holes

threads

fillets

chamfers

pockets

slots

ribs

patterns

mirrors

drafts

lofts

sweeps

revolutions

And metadata:

material

manufacturing

units

difficulty

parametric/non-parametric

part/assembly

source

license

validation status

**Phase** 14 — Train the specialized local model

Only after the baseline system and datasets work.

Training sequence

Step 1

Start with the existing local base model.

Step 2

Domain adaptation:

mechanical engineering

FreeCAD

CAD

Python

manufacturing

geometry

Step 3

SFT:

requirements → specification

Step 4

SFT:

specification → CAD plan

Step 5

SFT:

CAD plan → FreeCAD commands

Step 6

Train error correction:

FreeCAD error → repair

Step 7

Train modification:

existing CAD state + user request → modified CAD commands

Step 8

Train question generation:

incomplete requirements → highest-value question

**Phase** 15 — QLoRA and quantization

Keep the base model relatively small.

Training:

base model

↓

QLoRA

↓

engineering adapter

Deployment:

trained model

↓

merge if appropriate

↓

4-bit quantization

↓

GGUF

↓

llama.cpp

Maintain multiple model artifacts:

base

engineering-v1

engineering-v2

engineering-v3

Never overwrite the production model without evaluation.

**Phase** 16 — Build the evaluation system

This needs to exist before continuous training.

Create a fixed benchmark.

For example:

CAD-BENCH-001

CAD-BENCH-002

...

CAD-BENCH-5000

Each contains:

user request

expected requirements

expected geometry

expected features

acceptable tolerances

**Phase** 17 — Metrics

Measure:

Conversation

requirement extraction accuracy

question quality

ambiguity detection

contradiction detection

CAD

valid solid %

feature success %

dimension accuracy

constraint accuracy

Agent

first-pass success

repair success

average retries

tool-selection accuracy

Geometry

bounding-box error

volume error

feature mismatch

hole-position error

collision detection accuracy

Your primary KPI should eventually be:

Percentage of engineering requests producing validated CAD that satisfies the specification.

**Phase** 18 — Production backend

Once the core system works, turn it into a proper distributed backend.

React

│

▼

FastAPI

│

┌───────────┴───────────┐

▼ ▼

LangGraph Redis

│ │

│ Job Queue

│ │

▼ ▼

Local LLM CAD Worker

│

▼

FreeCAD

│

▼

Validator

│

▼

Object Storage

**Phase** 19 — Storage architecture

PostgreSQL

Store:

users

projects

conversations

messages

requirements

designs

versions

jobs

feedback

memory

metadata

Vector DB

Store:

engineering knowledge

CAD examples

design experiences

error corrections

Object storage

Store:

FCStd

STEP

IGES

STL

DXF

PNG

SVG

PDF

uploaded files

generated previews

Don't store CAD binaries directly inside PostgreSQL.

**Phase** 20 — CAD worker isolation

Use a separate worker for FreeCAD.

API

↓

Redis

↓

CAD Worker

↓

isolated FreeCAD environment

Each job gets:

/job/

input/

script/

output/

logs/

Apply:

CPU limits

RAM limits

timeout

filesystem isolation

network restrictions

file-size limits

The LLM should never get unrestricted access to the host OS.

## Related Research and Techniques

During development, I researched related CAD repositories to identify improvement techniques:

**Repositories Analyzed:**
- CADmium (chandar-lab/CADmium) - Fine-tuning code language models for text-driven sequential CAD design
- OpenECAD_Project (YuanZhe-99/OpenECAD_Project) - Efficient visual language model for editable 3D-CAD design  
- data_render (Baiyixue01/data_render) - Render 3D CAD models step by step

**Key Insights Identified:**
1. Sequential JSON representations for CAD operations (CADmium)
2. Multi-format conversion utilities (JSON ↔ STEP ↔ images) (OpenECAD)
3. Step-by-step rendering for visualization and training (data_render)
4. Advanced evaluation metrics for CAD generation accuracy
5. Multi-view rendering strategies for robust training
6. Data annotation pipelines for creating training pairs
7. Hardware-aware training configurations for different GPU setups

**Analysis File:** `datasets/REPOSITORY_ANALYSIS.md` contains detailed findings and recommendations for potential improvements to our system.

These insights have informed our dataset structure design and may be incorporated in future phases for enhanced capabilities.

**Phase** 21 — Frontend

Build the UI around engineering work rather than generic chat.

┌───────────────────────────────────────────────┐

│ Engineering AI │

├─────────────────┬─────────────────────────────┤

│ │ │

│ CHAT │ 3D VIEW │

│ │ │

│ User │ │

│ Create bracket │ \[CAD MODEL\] │

│ │ │

│ AI │ │

│ Need material? │ │

│ │ │

├─────────────────┴─────────────────────────────┤

│ Feature Tree │

│ Body │

│ ├─ Sketch │

│ ├─ Pad │

│ ├─ Hole │

│ └─ Fillet │

├───────────────────────────────────────────────┤

│ Export: FCStd | STEP | IGES | STL │

└───────────────────────────────────────────────┘

The user should be able to:

rotate model

zoom

select feature

modify parameters

regenerate

compare versions

download files

inspect validation results

**Phase** 22 — Design versioning

Every generation should create a version.

MotorBracket

│

├── v1

├── v2

├── v3

├── v4

└── v5 ← current

Each version records:

requirements

CAD commands

FreeCAD model

geometry

validation

user feedback

changes

This also becomes training data.

**Phase** 23 — Continuous learning pipeline

Do not automatically train the model from every conversation.

Instead:

User interaction

↓

successful design

↓

feedback

↓

quality filter

↓

training candidate

↓

dataset review

↓

training

↓

benchmark

↓

new model

Only promote the new model if:

new benchmark score > production score

and there are no serious regressions.

**Phase** 24 — Mechanical engineering expansion

Once basic parts work reliably, expand into:

Level 1

plates

brackets

shafts

flanges

mounts

Level 2

housings

bearings

gears

pulleys

clamps

sheet-metal components

Level 3

assemblies

mechanisms

linkages

gearboxes

actuators

Level 4

manufacturing constraints

tolerances

GD&T

DFM

basic load analysis

Don't attempt Level 4 before Levels 1–3 are reliable.

**Phase** 25 — Manufacturing intelligence

Eventually the agent can ask:

"How will this part be manufactured?"

Then change its design strategy.

For CNC:

tool accessibility

minimum internal radius

hole accessibility

stock size

machining orientation

For 3D printing:

overhang

support

wall thickness

print orientation

For sheet metal:

bend radius

bend allowance

thickness

relief

flat pattern

But these should again be implemented as deterministic validators/rules, with the LLM interpreting and applying them.

**Phase** 26 — Advanced engineering analysis

Only after the CAD system is stable.

You can eventually add external deterministic engineering solvers—not external conversational AI.

For example:

LLM

↓

define analysis

↓

solver

↓

results

↓

LLM interpretation

Potential future capabilities:

mass properties

center of gravity

interference

kinematics

basic structural analysis

thermal analysis

manufacturing feasibility

The same principle remains:

AI proposes; deterministic engineering software verifies.

**Phase** 27 — Production security

Before exposing the system to other users, implement:

authentication

authorization

project isolation

file validation

upload limits

sandboxing

execution timeouts

resource limits

audit logs

version history

backup

rate limiting

Especially important:

Never allow arbitrary LLM-generated Python to run directly on the production host.

**Phase** 28 — Observability

Log every agent execution:

request_id

project_id

model_version

prompt/version

retrieved memory

CAD commands

FreeCAD version

execution time

errors

validation result

final geometry

user feedback

This allows you to answer:

Why did the AI create this particular hole?

and:

Why did model version 17 fail this bracket while version 16 succeeded?

That is essential for production AI.

**Phase** 29 — Final production architecture

The system should eventually look like this:

┌──────────────┐

│ USER │

└──────┬───────┘

│

▼

┌──────────────┐

│ React │

│ 3D Viewer │

└──────┬───────┘

│

▼

┌──────────────┐

│ FastAPI │

└──────┬───────┘

│

▼

┌───────────────────────┐

│ LangGraph │

│ Agent Runtime │

└──────────┬────────────┘

│

┌────────────────┼─────────────────┐

│ │ │

▼ ▼ ▼

Local LLM Memory RAG

3B–4B PostgreSQL Qdrant

│

▼

Requirement Engine

│

▼

Question Engine

│

▼

Engineering Planner

│

▼

CAD Planner

│

▼

Structured Commands

│

▼

Command Validator

│

▼

┌─────────────────────┐

│ CAD WORKER │

│ │

│ FreeCAD │

│ │ │

│ OpenCascade │

└─────────┬───────────┘

│

▼

Geometry Validator

│

┌───────┴────────┐

│ │

FAIL PASS

│ │

▼ ▼

Repair Export

│ │

└──→ FreeCAD ├── FCStd

├── STEP

├── IGES

├── STL

└── previews

Recommended development order

The order matters considerably.

Don't do this:

LLM → dataset → multimodal model → CAD

Do this:

FreeCAD controller

↓

Geometry validator

↓

CAD command protocol

↓

Basic agent

↓

Local LLM

↓

Cross-questioning

↓

CAD generation

↓

Error correction

↓

Memory

↓

CAD file analysis

↓

Dataset factory

↓

Fine-tuning

↓

Sketch/image understanding

↓

Assemblies

↓

Manufacturing intelligence

That order gives you a working system at almost every milestone.

Practical milestone targets

Milestone Target

M1 FreeCAD API controller works

M2 Geometry validator works

M3 Text → structured CAD commands

M4 Commands → valid FreeCAD model

M5 Automatic error correction

M6 Cross-questioning

M7 Persistent project memory

M8 STEP/IGES/STL/FCStd analysis

M9 CAD dataset factory

M10 Fine-tuned engineering LLM

M11 Sketch → CAD

M12 Assemblies

M13 Manufacturing checks

M14 Production deployment

Definition of "Version 1.0"

I would not call the project production-ready until it can reliably do this:

Input

"Create a 100 × 80 × 6 mm aluminum mounting plate with four M6 holes positioned 10 mm from each edge. Add 2 mm edge fillets. Export STEP."

System

Understand request

↓

Check missing information

↓

No questions necessary

↓

Create engineering specification

↓

Generate CAD operation plan

↓

Call FreeCAD API

↓

Create parametric model

↓

Measure geometry

↓

Verify dimensions

↓

Verify holes

↓

Verify fillets

↓

If failure → repair

↓

Save FCStd

↓

Export STEP

↓

Display 3D model

↓

Store experience in memory

And then the user should be able to say:

"Make it 120 mm wide and change the holes to M8."

The system should modify the existing parametric model, validate it again, and create a new version.

That is the point where you have a genuine AI mechanical CAD system, rather than an LLM that happens to generate FreeCAD scripts.

Final To-Do Checklist

Foundation

Define supported mechanical-part categories

Define supported FreeCAD workbenches/features

Define 4 GB VRAM hardware target

Define supported operating systems

Freeze initial FreeCAD version

Define unit policy, preferably mm internally

Define project/versioning model

FreeCAD Engine

Build FreeCADController

Implement document creation

Implement Body creation

Implement Sketch creation

Implement lines/circles/arcs

Implement constraints

Implement Pad

Implement Pocket

Implement Hole

Implement Revolve

Implement Fillet

Implement Chamfer

Implement Boolean operations

Implement Patterns

Implement Mirror

Implement save/export

Build FreeCAD headless worker

CAD Command Protocol

Define JSON command schema

Define parameter schemas

Define allowed operations

Validate commands before execution

Reject unsupported operations

Reject invalid parameters

Implement command logging

Implement command replay

Geometry Engine

Bounding-box measurement

Volume calculation

Surface-area calculation

Solid validation

Topology validation

Feature validation

Hole validation

Dimension validation

Clearance validation

Collision detection

Requirement-vs-geometry comparison

Local LLM

Benchmark candidate 1.5B–4B models

Select production base model

Set up local inference

Set up 4-bit quantization

Test GPU/CPU hybrid inference

Establish context-length target

Establish latency target

Build model router if necessary

Agent

Implement LangGraph state

Requirement extraction

Requirement completeness checker

Clarification-question generator

Contradiction detector

Engineering planner

CAD planner

Command validator

FreeCAD executor

Error analyzer

Repair loop

Maximum retry policy

Final response generator

Memory

Working memory

Project memory

PostgreSQL schema

Semantic memory

Vector database

Design experience records

Successful-solution retrieval

Failure/repair memory

Memory quality filtering

Memory versioning

File Analysis

FCStd parser

STEP importer

IGES importer

STL analyzer

CAD feature extraction

Feature-tree extraction

Geometry metadata extraction

CAD preview generation

File validation

Image/Sketch System

Image ingestion

OCR

Line detection

Circle detection

Arc detection

Dimension extraction

Constraint inference

Sketch representation

Sketch → FreeCAD conversion

Engineering drawing analysis

Dataset

Define dataset schema

Collect FreeCAD API examples

Collect engineering language data

Build CAD/code dataset

Build requirement/specification dataset

Build CAD modification dataset

Build CAD error dataset

Build geometry reasoning dataset

Build sketch dataset

Build assembly dataset

Build design-experience dataset

Add licensing metadata

Add quality scores

Add train/validation/test splits

Synthetic Dataset Factory

Build CAD templates

Build parameter generator

Generate mechanical parts

Generate feature variations

Generate intentional CAD errors

Run FreeCAD validation

Generate STEP/STL/FCStd

Generate rendered images

Generate feature trees

Generate natural-language descriptions

Generate question/answer pairs

Store verified ground truth

Training

Build PyTorch training environment

Implement SFT

Implement QLoRA

Train engineering adapter

Train CAD-operation adapter

Train error-correction capability

Train modification capability

Train question-generation capability

Quantize final model

Convert/package deployment model

Evaluation

Build fixed CAD benchmark

Build NLP benchmark

Build question benchmark

Build error-repair benchmark

Measure first-pass CAD success

Measure repair success

Measure dimension accuracy

Measure geometry validity

Measure feature accuracy

Measure latency

Measure VRAM usage

Regression-test every model version

Production Backend

FastAPI

WebSocket streaming

Redis/job queue

CAD workers

Docker isolation

PostgreSQL

Vector database

Object storage

Authentication

Authorization

Rate limiting

Audit logging

Resource limits

Timeouts

Backups

Monitoring

Frontend

Chat interface

File upload

3D viewer

Feature tree

Parameter editor

Design-version browser

Validation panel

Error panel

Export controls

Feedback controls

Continuous Improvement

Capture successful designs

Capture failures

Capture corrections

Capture user feedback

Automatically generate training candidates

Quality-filter candidates

Periodically retrain

Benchmark new model

Compare against production model

Promote only if regression-free

V1.0 Gate

Text → valid FreeCAD model

FreeCAD-only geometry generation

Cross-questioning works

Existing models can be modified

CAD files can be analyzed

Geometry is automatically validated

Failed CAD operations can self-correct

Project memory works

STEP export works

STL export works

FCStd export works

Runs locally within 4 GB VRAM target

No external conversational AI dependency

Production sandboxing implemented

Benchmark meets predefined accuracy target

The key strategic decision is to make this a local engineering agent controlling FreeCAD, not a neural network trying to become a CAD kernel. That gives you a realistic path to a capable 4-GB-VRAM system while still leaving room to progressively add sketches, drawings, assemblies, manufacturing knowledge, memory, and eventually a specialized fine-tuned model.