# GenCAD LLM Architecture

## 1. Purpose and Scope

This document describes the local language-model runtime, prompt interfaces, retrieval utilities, clarification logic, and the standalone LangGraph CAD agent currently in the repository. It distinguishes implemented behavior from documented intentions and includes worked calculations for numeric algorithms.

The web application's current chat route does **not** call the LLM generation endpoints or the LangGraph agent. It forwards requests to `/cad/task`, which selects fixed FreeCAD script templates using keywords. The LLM service and LangGraph workflow are separate paths.

Primary implementation references:

- [Local model manager](<./Chat Model/llm_manager.py>)
- [FastAPI inference service](<./Chat Model/llm_server.py>)
- [Prompt templates](<./Chat Model/prompt_templates.py>)
- [LangGraph CAD agent](<./Chat Model/cad_agent.py>)
- [Requirement question engine](<./Chat Model/question_engine.py>)
- [Experience retrieval and RAG](<./Chat Model/learning_system.py>)
- [Project and semantic memory](<./Chat Model/memory_system.py>)
- [CAD command schema and validator](<./Chat Model/cad/controller/command_schema.py>)
- [Deterministic geometry validator](<./Chat Model/geometry_validator.py>)
- [Web chat API route](<./V1.0/cad-assembly-viewer/app/api/chat/route.ts>)
- [Keyword-based CAD task backend](<./Chat Model/cad_backend_agent.py>)

## 2. Service and Execution Paths

### 2.1 Local LLM service

`llm_server.py` exposes a FastAPI service, normally on port `8000`. Its model-management and inference endpoints include:

| Endpoint | Responsibility |
|---|---|
| `GET /health` | Reports service health |
| `GET /models` | Lists GGUF files and reports registered/active state |
| `GET /models/recommended` | Returns the recommended model catalog |
| `POST /models/load` | Registers a model and attempts to start `llama-server` |
| `POST /models/{name}/start` / `stop` | Starts or stops the local server process |
| `POST /models/download` | Schedules a recommended model download |
| `POST /generate` | Generates unstructured text |
| `POST /generate/structured` | Generates JSON-like output |
| `POST /cad/command` | Generates CAD command JSON |
| `POST /cad/requirements` | Extracts engineering requirements |

During startup, the service searches the configured model directory for `*.gguf` files and registers the first model after sorting by name priority: `phi`, `llama`, `qwen`, `mistral`, `deepseek`, `starcoder`, then `gemma`; unmatched names sort after those, alphabetically. Startup sets the model as active but does not itself start a `llama-server` process.

### 2.2 Active web-chat path

The web route sends the prompt to the selected service's `/cad/task` endpoint. That endpoint calls `CADBackendAgent`, which chooses a fixed script based on keywords such as “plate”, “shaft”, “screw”, or “hole pattern”; dimensions in those scripts are hard-coded. This route does not call `/generate`, `/generate/structured`, `ModelManager.generate()`, or `CADAgent`.

Consequently, a locally loaded LLM model does not currently control the web chat's CAD output. This is an important integration boundary, not a model limitation.

### 2.3 Standalone LangGraph path

`CADAgent` is a separate workflow built from 13 processing nodes: input analysis, requirement extraction, completeness check, question generation, user interaction, design planning, CAD planning, command validation, FreeCAD execution, geometry validation, error analysis, repair, and export. It uses a `MemorySaver` checkpointer and can pause for user clarification.

The graph's main sequence is:

1. Detect a simple intent from words in the prompt.
2. Extract structured requirements through the LLM service.
3. Use `QuestionEngine` to select clarification questions or proceed to planning.
4. Retrieve up to three similar experiences and append them to the planning prompt.
5. Generate a design plan and then FreeCAD commands.
6. Validate commands before execution; validate resulting geometry afterward.
7. Ask the LLM for an error analysis and retry through the repair node, up to three attempts.
8. Export successful geometry and store a successful experience record.

Repository references show the agent is a separate module; it is not called by the active `/api/chat` route.

## 3. LLM Models and Runtime

### 3.1 Model format and backends

Models are local GGUF files. `ModelManager` supports two inference backends:

- **`llama-server` HTTP API:** generation is sent to the local `/completion` endpoint.
- **`llama-cpp-python`:** the Python binding constructs a `Llama` instance and performs generation directly.

Backend detection prefers `llama-server`, then `llama-cpp-python`. If neither is detected during initialization, the selected backend is still the server option, and generation returns an explicit “no backend available” error if it cannot fall back.

The Python path constructs a `Llama` instance inside each generation call; the manager does not cache that Python model object. The server path relies on an already-started server. Since automatic startup only registers a model, use `/models/load` or `/models/{name}/start` to start `llama-server` before server-backed inference.

### 3.2 Runtime configuration

| Parameter | Default | Use |
|---|---:|---|
| Context size (`n_ctx`) | 4096 tokens | Model context capacity |
| Maximum output (`max_tokens`) | 2048 tokens | Generation limit |
| Temperature | 0.1 | Sampling randomness |
| Top-p | 0.95 | Nucleus sampling threshold |
| Repeat penalty | 1.1 | Penalizes repeated tokens |
| Threads | 4 | CPU inference threads |
| GPU layers | -1 | Requests all layers on GPU |
| Seed | -1 | Runtime/default seed behavior |
| Generation timeout | 120 seconds | HTTP inference request timeout |

These are configuration values passed to llama.cpp; token sampling itself is performed by that runtime, not by custom sampling code in GenCAD.

**Context-budget illustration:** for the default `/generate` and `/generate/structured` request limits, a 4096-token context and a requested 2048-token output limit leave a nominal:

```text
4096 - 2048 = 2048 tokens for prompt and other context
```

This is only an upper-bound illustration. Prompt tokens, special tokens, model-specific context behavior, and runtime truncation affect the actual available prompt length. The LangGraph `LLMClient` explicitly requests up to 4096 output tokens for structured generation, equal to the default context size; long prompts may therefore exceed practical context capacity or be constrained by the runtime.

### 3.3 Recommended local models

The repository recommends these quantized GGUF candidates. The recommendation descriptions are from the model catalog; the repository contains no benchmark proving one is best for GenCAD.

| Model | Declared parameters | Approx. file size | Catalog description |
|---|---:|---:|---|
| Phi-3 Mini Instruct | 3.8B | 2.3 GB | Instruction following and structured output |
| Llama 3.2 3B Instruct | 3B | 2.0 GB | Reasoning and tool use |
| Qwen 2.5 3B Instruct | 3B | 1.9 GB | Code and structured output |
| Gemma 2 2B IT | 2B | 1.5 GB | Fast instruction following |
| StarCoder2 3B | 3B | 1.8 GB | Code generation |

**Why local GGUF is used:** the implementation supports local inference through llama.cpp and therefore does not require an external hosted inference API for model generation. The repository does not include a model-quality evaluation or automatic selection based on CAD task accuracy.

## 4. Prompt and Output Models

### 4.1 Shared prompt conventions

`prompt_templates.py` defines a shared engineering system prompt that asks for metric units, precise parameters, FreeCAD conventions, valid JSON, and `null` for missing requirements rather than guessing. These are instructions to the model, not programmatic guarantees.

The template registry contains eight task types:

| Template | Intended output |
|---|---|
| `extract_requirements` | Part type, dimensions, holes, features, manufacturing, tolerances, loads, and constraints |
| `plan_cad_sequence` | Ordered operations, parameters, dependencies, estimated feature count, complexity |
| `generate_commands` | FreeCAD operation/parameter command list |
| `correct_error` | Root cause, corrected commands, retry count |
| `modify_design` | Affected features and modification commands |
| `generate_questions` | One clarification question and its impact |
| `geometry_reasoning` | Analysis, calculations, results, assumptions, confidence |
| `select_material` | Material recommendations and selected properties |

The LangGraph agent uses requirement extraction, design planning, command generation, and error correction. Its question node normally uses the deterministic `QuestionEngine`; the LLM question template is a fallback. The other templates are available in the registry but are not all invoked by the current graph.

### 4.2 Structured-output behavior and limitation

`ModelManager.generate_structured()` appends “Respond with valid JSON only”, supplies a GBNF grammar when none is provided, extracts the first `{...}` span from generated text, and parses that span with `json.loads`.

Although the API accepts a JSON Schema, `_schema_to_grammar()` currently ignores the schema contents and returns a generic JSON grammar. The parsed response is not validated against JSON Schema field names, types, required keys, enums, or numeric bounds. Thus:

1. The grammar constrains output to generic JSON syntax, not the requested schema.
2. Prompt wording asks for schema compliance but cannot enforce it.
3. `json.loads` confirms syntactic JSON only.
4. CAD command validation provides a separate, narrower validation step before agent execution.

The `/generate/structured` endpoint returns the parsed result in its `data` field. The model's actual values should be treated as untrusted output until validated for the intended task.

## 5. Algorithms and Methods

This section is separate from the model catalog: it describes the algorithms around inference and the formulas implemented or passed to the runtime.

### 5.1 Temperature and top-p sampling

GenCAD passes `temperature` and `top_p` to llama.cpp. At a conceptual level, temperature rescales logits `z_i` before softmax:

```text
p_i = exp(z_i / T) / sum_j exp(z_j / T)
```

For logits `[2, 1, 0]`:

- At `T = 1`, probabilities are approximately `[0.665, 0.245, 0.090]`.
- At `T = 0.5`, probabilities are approximately `[0.867, 0.117, 0.016]`.

Lower temperature concentrates probability on the highest-logit token. With top-p set to `0.8`, tokens are considered in descending probability order until their cumulative probability reaches at least `0.8`. For an already ordered distribution `[0.60, 0.25, 0.10, 0.05]`, the first two sum to `0.85`, so the retained nucleus is the first two tokens. llama.cpp applies the sampling operation; the examples explain the parameters passed by the service.

### 5.2 Requirement schema and question ordering

`RequirementSchema` tracks each field's path, value, status, question, category, impact score, and optional dependencies. Part-specific schemas designate required dimensions: for example, a plate requires width, height, and thickness; a shaft requires diameter and length; a bracket additionally requires hole diameter and count.

`QuestionPrioritizer.compute_impact_score()` applies these steps:

1. Start with the field's base impact.
2. Multiply by its category weight.
3. If required, multiply by `1.5`.
4. If the field has `d` dependents, multiply by `1 + 0.1d`.
5. If answering it unlocks `u` fields, multiply by `1 + 0.05u`.
6. Cap the result at `1.0`.

Formula:

```text
score = min(base × category_weight × required_boost
            × (1 + 0.1d) × (1 + 0.05u), 1.0)
```

**Worked example — required plate width:** base impact `1.0`, dimensions weight `1.0`, required boost `1.5`, two listed dependents (`holes.positions` and `holes.spacing`), and two dependents counted as unlocked:

```text
1.0 × 1.0 × 1.5 × (1 + 0.1 × 2) × (1 + 0.05 × 2)
= 1.0 × 1.0 × 1.5 × 1.2 × 1.1
= 1.98
capped score = min(1.98, 1.0) = 1.0
```

Unfilled fields are sorted by this dynamic impact score, highest first. `QuestionEngine.get_next_question()` returns no question once `completeness_score()` reaches `0.8`.
The question payload's `impact_score` value is the field's stored base score, even though ordering uses the dynamically computed score above.

**Completeness implementation caveat:** the current score counts fields whose *current status* is `REQUIRED` in its denominator, then counts resolved fields among that same set. Answering a required field changes its status to `CONFIRMED` (or `ASSUMED`), so that field is removed from the denominator rather than counted as filled. For a plate with three required fields, the score is therefore `0/3 = 0` initially; after confirming one field it becomes `0/2 = 0`; after confirming all three, the denominator is zero and the method returns `1.0`. In practice the score is all-or-nothing rather than a progressive fraction. The `0.8` threshold consequently does not express “80% of the original required fields.” This is current behavior and a likely scoring defect, not an intended formula.

`create_schema_from_requirements()` maps nested extraction fields and legacy flat keys into the schema. `get_requirements_dict()` exports fields in confirmed or assumed status.

### 5.3 Experience records, deduplication, and retrieval

`DesignExperienceRecord` can capture prompt, requirements, strategy, CAD commands, generated files, validation results, outcome, retries, feedback, part type, tags, and an embedding.

Before storage, two deduplication hashes are calculated:

```text
requirements_hash = first 16 hex characters of SHA-256(sorted JSON requirements)
problem_hash      = first 16 hex characters of SHA-256(lowercase, trimmed problem)
```

The Qdrant path looks for an existing record with the same `problem_hash` and updates it when found. If Qdrant is unavailable, the fallback store is an in-process Python dictionary, so fallback records do not persist across process restarts.

#### Hash-vector fallback

The embedding helper is explicitly a placeholder, not a trained text embedding model. It calculates an MD5 digest (16 bytes), maps each byte `b` to:

```text
v = (b / 255) × 2 - 1
```

and repeats the 16 mapped values until the vector has 384 dimensions (24 repetitions).

For example, digest byte `128` becomes:

```text
(128 / 255) × 2 - 1 = 1 / 255 ≈ 0.00392
```

Qdrant is configured for cosine distance over these 384 values. Because MD5 is a cryptographic hash, similar text does not produce reliably similar vectors; Qdrant cosine scores from this fallback should not be interpreted as semantic similarity.

#### Local fallback score

When Qdrant search is unavailable, `_local_search()` filters for successful records and optionally matching part type. It compares only top-level requirement keys:

```text
similarity = shared top-level keys / max(query key count, record key count)
```

Records with a score above `0.3` are returned, sorted highest first.

**Worked example:** query keys `{width, height, holes}` and stored keys `{width, height, material}` have two shared keys and three keys on each side:

```text
similarity = 2 / max(3, 3) = 0.667
```

This passes the `0.3` local threshold. It measures key overlap only, not whether the values or geometry are close.

`CADAgent.node_design_plan()` requests at most three similar experiences and `RAGPlanner` adds their problems, requirements, strategies, command counts, and validation statuses to the planning prompt. The Qdrant search applies a `part_type` filter when supplied and a default minimum score of `0.7`, but does not filter the Qdrant results by success outcome; the local fallback does filter to successful records.

The code also includes optional semantic-memory utilities in `memory_system.py`, with Qdrant collections for solutions, designs, corrections, knowledge, and API examples. Its `embed_text()` uses the same hash-vector placeholder. This separate memory manager is not the memory implementation used by the current `CADAgent` constructor, which creates an `ExperienceStore`.

### 5.4 Experience complexity score

`ExperienceCapture._compute_complexity()` defines a score from `0` to `1`:

```text
score = min(command_count / 20, 0.5)
        + 0.1 if holes.count > 4
        + 0.1 if a fillet radius is set
        + 0.1 if a chamfer distance is set
        + 0.1 if the hole pattern is circular
final = min(score, 1.0)
```

**Worked example:** 10 commands, more than four holes, and a fillet:

```text
min(10 / 20, 0.5) + 0.1 + 0.1
= 0.5 + 0.1 + 0.1
= 0.7
```

The current LangGraph export node constructs experience records directly and does not call `ExperienceCapture.finalize()`, so those records keep the dataclass default `complexity_score = 0.0` unless another caller computes it.

### 5.5 CAD command validation

Before the standalone agent executes generated commands, `validate_commands()` checks each command in order:

1. The command must be a dictionary and contain an `operation`.
2. The operation must exist in the allow-listed `COMMAND_SCHEMAS`.
3. Required parameter names must be present.
4. Each supplied parameter must be declared and pass its top-level type check.
5. The list is accepted only if every command passed.

This is structural validation, not full CAD semantic validation. It does not generally enforce numeric ranges, geometry feasibility, array element types, or consistency between separate commands. An empty command list also leaves `all_valid` as `True`; a later execution stage may still reject an empty list.

### 5.6 Deterministic geometry validation

`GeometryValidator` is independent of the LLM. It checks available bounding-box measurements, volume, surface area, topology and solid count, operation-specific features, requirement dimensions, and assembly collisions. The LangGraph uses the validator's report to choose export or error analysis.

The graph currently invokes it once on the final object with operation name `cad_generation`. Because feature-specific checks are selected by operation-name substrings such as `hole`, `fillet`, or `pad`, those checks are not triggered by this graph call's operation name.

For supported dimension requirements, the tolerance rule is:

```text
deviation = abs(actual - target)
PASS when deviation <= tolerance
```

The default absolute tolerance is `0.1` in the same units as the measured dimension.

**Worked example:** target `50.0 mm`, actual `49.92 mm`, tolerance `0.1 mm`:

```text
deviation = abs(49.92 - 50.0) = 0.08 mm
0.08 <= 0.1, so PASS
```

An actual value of `49.89 mm` gives `0.11 mm` deviation and fails.

Topology expects one solid: zero solids fail, more than one produce a warning, and one passes that check. The report's `passed()` method requires overall status exactly `pass`; a warning is not considered a pass.

**Integration limitation:** the validator's dimension comparison recognizes flattened keys such as `width`, `height`, `depth`, `thickness`, and `length`. The LangGraph passes `extracted_requirements["tolerances"]`, which the extraction template represents as a nested object. A nested key such as `dimension` is not one of the recognized dimension keys and is skipped. Therefore, the standard nested tolerance shape is not automatically compared as a dimensional target by this call path.

## 6. Implementation Boundaries and Limitations

- The web chat currently routes to keyword-selected, hard-coded CAD templates rather than LLM inference.
- Structured generation parses JSON but does not validate the supplied JSON Schema.
- The default GGUF model is registered at startup but a server-backed model still needs a running `llama-server`.
- The hash-vector fallback is deterministic but not semantically meaningful.
- Qdrant experience retrieval may include non-success outcomes; local fallback retrieval is success-only.
- Clarification completeness is non-progressive because of the status-filtering behavior described above.
- CAD command validation checks basic command structure and top-level types, not geometric validity.
- Requirement and geometry validation are separate from model output; geometry checks can only run when the CAD platform is available.
- The standalone LangGraph pipeline is not connected to the active web chat route.

## 7. Related Architecture Documents

- [System architecture](./system_architecture.md)
- [Frontend architecture](./frontend_architecture.md)
- [Backend architecture](./backend_architecture.md)
