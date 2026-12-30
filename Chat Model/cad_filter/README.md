# CAD-Domain Filtering System — Token-Optimized

A lightweight, context-aware hybrid filter for the GenCAD.AI mechanical CAD assistant.
It classifies incoming user queries and ensures only supported CAD-domain requests
reach the main Qwen2.5-Coder-7B parameter-extraction pipeline.

**Optimized for minimum token consumption:** rule-based first (zero tokens), LLM
only when uncertain, result caching, compact prompts.

---

## Purpose

Prevent the application from behaving as a general-purpose chatbot by filtering
out unrelated queries (general chat, programming, entertainment, simulation, etc.)
before they reach the LLM. Distinguishes:

| Label | Meaning |
|---|---|
| `CAD_DESIGN` | Creating a new mechanical component |
| `CAD_MODIFICATION` | Modifying an existing component |
| `CAD_KNOWLEDGE` | CAD / mechanical modelling questions |
| `CAD_TROUBLESHOOTING` | Resolving CAD generation or execution errors |
| `ENGINEERING_PARAMETERS` | Dimension / geometry / property queries |
| `NON_CAD` | Unrelated to the application |
| `AMBIGUOUS` | Cannot classify confidently |
| `UNSUPPORTED_CAD` | CAD-related but outside supported capabilities |

---

## Token-Optimized Architecture (5 stages, two-tier)

```
User Input
  ↓
Stage A  Preprocessing          (whitespace, abbreviations, length checks) — ZERO tokens
  ↓
Stage B  Rule-based detection   (configurable dictionaries + regex)        — ZERO tokens
  ↓
[TIER 1 EARLY EXIT]             If rule confidence >= threshold → decide now, skip LLM
  ↓  (only if uncertain)
Stage C  Semantic classification (Qwen via llama.cpp, strict JSON)        — ~280 tokens/call
  ↓
Stage D  Context-aware follow-up (per-session context)                    — ZERO tokens
  ↓
Stage E  Decision engine        (confidence-based, disagreement handling) — ZERO tokens
  ↓
ACCEPT → main LLM parameter extraction
REJECT / CLARIFY / UNSUPPORTED → user-facing message, pipeline stopped
```

**Two-tier execution:**
1. **Tier 1 (Rule-only, 0 tokens):** High-confidence rule signals decide immediately — no LLM call.
2. **Tier 2 (Semantic, ~280 tokens):** Only invoked when rule signal is ambiguous/low confidence.

**Token-saving techniques:**
- Result cache: identical inputs within a session skip all classification
- Compact context: only `prev_classification` + `prev_component` sent to LLM
- Compact system prompt (1 short example, no verbose schema explanation)
- `max_tokens=120` for classification JSON (tiny output)
- Early exit threshold: rule confidence >= 0.70 skips LLM entirely

---

## Package structure

```
cad_filter/
├── __init__.py          # Public exports
├── config.py            # Configurable dictionaries, patterns, thresholds
├── preprocessing.py     # Stage A
├── rules.py             # Stage B
├── semantic_classifier.py  # Stage C (Qwen via llama.cpp, token-optimized)
├── context_manager.py   # Stage D
├── decision_engine.py   # Stage E (two-tier + early exit)
├── schemas.py           # Pydantic models
├── filter_service.py    # Public CadFilterService + classify() + token stats
├── responses.py         # User-facing messages
├── tests/               # Unit tests (21 tests)
├── evaluate_filter.py   # Evaluation script + report
└── README.md            # This file
```

## Public API

```python
from cad_filter import CadFilterService, classify

# Option 1: service instance (recommended, injects model_manager)
service = CadFilterService(model_manager=my_model_manager)
result = service.classify(
    user_input="Create a 100x80x6 mm plate with four holes",
    session_id="user_123",
)

# Option 2: module-level convenience
result = classify(user_input="hello", session_id="default")

if result.should_forward:
    # forward to Qwen parameter extraction
else:
    # show result.response_message to the user
    print(result.response_message)
```

**`FilterResult` fields:**
- `should_forward` — True when ACCEPT, pipeline may continue
- `response_message` — user-facing message for REJECT/CLARIFY/UNSUPPORTED
- `decision.classification` — one of the 8 labels
- `decision.decision` — ACCEPT / REJECT / CLARIFY / UNSUPPORTED
- `decision.confidence` — confidence in [0, 1] (not calibrated)
- `decision.agreement` — whether rule and semantic signals agreed
- `decision.semantic_signal is not None` — True if LLM was called (token consumption)

**Token telemetry:**
```python
stats = service.stats()
# {'cache_size': N, 'rule_only_decisions': N, 'cache_hits': N,
#  'semantic_stats': {'llm_calls': N, 'estimated_tokens_saved': N}}
```

## Configuration

Edit `cad_filter/config.py`:
- `GEOMETRIC_ENTITIES`, `GEOMETRIC_OPERATIONS`, `ENGINEERING_PARAMETERS`,
  `CAD_TERMINOLOGY` — rule detection dictionaries
- `NON_CAD_SIGNALS`, `UNSUPPORTED_CAD_SIGNALS` — rejection signals
- `FilterConfig` thresholds:
  - `accept_high_confidence` (default 0.70) — Tier 1 early-exit threshold
  - `reject_high_confidence` (default 0.70)
  - `semantic_high_confidence` (default 0.75)
  - `ambiguous_confidence` (default 0.40)
  - `max_input_length` (default 2000)

## Integration into llm_server.py

Add before parameter extraction:

```python
from cad_filter import CadFilterService

cad_filter = CadFilterService(model_manager=model_manager)

@app.post("/cad/generate")
async def generate_cad_with_llm(request: CADGenerateRequest):
    # --- CAD filter (token-optimized) ---
    filter_result = cad_filter.classify(
        user_input=request.prompt,
        session_id=request.session_id or "default",
    )
    if not filter_result.should_forward:
        return {"error": "domain_filtered",
                "message": filter_result.response_message,
                "classification": str(filter_result.decision.classification),
                "decision": str(filter_result.decision.decision),
                "confidence": filter_result.decision.confidence}
    # --- end filter ---

    # existing parameter extraction ...
```

The filter never modifies the FreeCAD generation pipeline and never executes
user-provided code.

## Testing

```powershell
cd "Chat Model"
python -m pytest cad_filter/tests/ -v
python cad_filter/evaluate_filter.py
```

## Performance (typical)

| Scenario | LLM calls | Tokens | Latency |
|---|---|---|---|
| Clear CAD ("create plate") | 0 | 0 | ~1 ms |
| Clear non-CAD ("hello") | 0 | 0 | ~1 ms |
| Cache hit | 0 | 0 | <0.5 ms |
| Ambiguous ("make it bigger") | 1 | ~280 | ~10-50 ms |

Most queries resolve at Tier 1 with **zero token consumption**.

## Security

- Input length limits
- Pydantic validation of all classifier outputs
- Safe fallback on malformed/failed classification (never auto-forwards)
- No execution of user-provided Python or classifier-generated content
- Result cache is per-process; no cross-session leakage
- The filter is NOT a security sandbox; downstream macro generation keeps its own validation
