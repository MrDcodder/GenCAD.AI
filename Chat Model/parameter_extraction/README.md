# Engineering Parameter Extraction Module

Converts natural-language mechanical component descriptions into structured,
validated engineering parameters using Qwen2.5-Coder-7B via llama.cpp.

Pipeline position (after CAD Domain Filter):

```
User Input
  ↓
CAD Domain Filter  (ACCEPT required)
  ↓
Parameter Extraction  (this module)
  ↓
Structured JSON → Pydantic Validation → Engineering Validation → CAD Planning
```

---

## Package Structure

```
parameter_extraction/
├── __init__.py          # Public exports
├── config.py            # ExtractorConfig (planned)
├── extractor.py         # Main ParameterExtractor orchestration
├── prompts.py           # System prompt + few-shot examples
├── schemas.py           # Pydantic models (ExtractionResult, ExtractedParameters, ...)
├── component_registry.py # Component definitions + synonyms
├── unit_converter.py    # Unit normalization to mm
├── parameter_mapper.py  # (planned) LLM output → standard params
├── context_handler.py   # Per-session conversation context
├── response_parser.py   # LLM JSON parsing with safe fallback
├── engineering_checks.py # Engineering validation (inner < outer, etc.)
├── tests/               # 30 unit tests (all passing)
└── README.md            # This file
```

---

## Public API

```python
from parameter_extraction import ParameterExtractor, extract

# Option 1: service instance (recommended, injects model_manager)
extractor = ParameterExtractor(model_manager=my_model_manager)
result = extractor.extract(
    user_input="Create a 100x80x6 mm plate with four holes",
    session_id="user_123",
)

# Option 2: module-level convenience
result = extract(
    user_input="Create a hollow cylinder OD 50 ID 30 height 100",
    session_id="default",
)

if result.success:
    params = result.parameters
    print(params.component_type)   # e.g. ComponentType.HOLLOW_CYLINDER
    print(params.status)           # complete / incomplete / unsupported / ambiguous / conflict / error
    print(params.parameters)       # dict of ParameterValue
    print(params.missing_parameters)
    print(params.ambiguities)
else:
    print(result.error.message)
```

`ExtractionResult` fields:
- `success` — bool
- `parameters` — `ExtractedParameters` or None
- `error` — `ExtractionError` or None
- `raw_input` — original user input

`ExtractedParameters` fields:
- `component_type` — one of 16 supported types
- `status` — complete / incomplete / unsupported / ambiguous / conflict / error
- `unit` — standard unit (always mm)
- `parameters` — dict of `ParameterValue` (value in mm + original value/unit)
- `features` — list of `GeometricFeature`
- `missing_parameters` — required params not provided
- `ambiguities` — ambiguous descriptions
- `assumptions` — explicit assumptions
- `confidence` — extraction confidence [0, 1]

---

## Supported Components

| Component | Required Parameters |
|---|---|
| box | length, width, height |
| cylinder | diameter, height |
| hollow_cylinder | outer_diameter, inner_diameter, height |
| cone | base_diameter, height |
| sphere | diameter |
| rectangular_plate | length, width, thickness |
| shaft | diameter, length |
| disc | diameter, thickness |
| prism | base_type, base_dimension, height |
| plate_with_holes | length, width, thickness, hole_count, hole_diameter |
| cylinder_with_holes | diameter, height, hole_count, hole_diameter |
| shaft_with_steps | sections |
| block_with_pockets | length, width, thickness, pocket_count |
| mounting_plate | length, width, thickness, hole_count, hole_diameter |
| simple_mounting_bracket | length, width, thickness, leg_width, hole_count, hole_diameter |

Component synonyms are recognized (tube/sleeve/spacer/bush → hollow_cylinder, etc.).

---

## Unit Normalisation

All values are converted to millimetres internally. Original values and units
are preserved for traceability:

- 50 mm → 50 mm
- 5 cm → 50 mm
- 0.1 m → 100 mm
- 2 inches → 50.8 mm
- Degrees are kept as-is (not length units)

Missing units: if no unit is provided and `allow_unit_assumption` is False,
the parameter is not created (unit required).

---

## Context-Aware Extraction

Follow-up queries update existing parameters:

```python
# First query
result1 = extract("Create a cylinder diameter 40 height 80", session_id="s1")
# result: diameter=40, height=80

# Follow-up
result2 = extract("Change its height to 100", session_id="s1")
# result: diameter=40 (preserved), height=100 (updated)
```

Context is isolated between sessions.

---

## Engineering Validation

Separate from structural (Pydantic) validation:

- All dimensions must be positive
- `inner_diameter < outer_diameter` (hollow cylinder)
- `hole_diameter <= min(length, width)` (plate with holes)
- Wall thickness warnings

Engineering failures adjust status to `conflict` and are listed in `ambiguities`.

---

## Error Handling

Safe fallback on all failure modes:

| Error | Behavior |
|---|---|
| Empty input | Structured error, recoverable |
| Invalid JSON | Structured error, recoverable |
| Missing fields | Structured error, recoverable |
| Unsupported component | status=unsupported, not an error |
| Inference failure | Structured error, recoverable |
| Malformed output | Structured error, recoverable |

Never silently invents dimensions or converts failures into CAD requests.

---

## Integration with CAD Filter

The extraction module runs only after the CAD Domain Filter returns ACCEPT:

```python
from cad_filter import CadFilterService
from parameter_extraction import ParameterExtractor

cad_filter = CadFilterService(model_manager=model_manager)
extractor = ParameterExtractor(model_manager=model_manager)

filter_result = cad_filter.classify(user_input, session_id="s1")
if filter_result.should_forward:
    extraction_result = extractor.extract(user_input, session_id="s1")
    if extraction_result.success:
        # Forward to CAD operation planning
        pass
    else:
        # Return extraction error to user
        pass
else:
    # Return filter rejection message
    pass
```

---

## Testing

```powershell
cd "Chat Model"
python -m pytest parameter_extraction/tests/ -v
```

30 unit tests covering: schemas, component registry, unit conversion,
response parsing, engineering checks, context handling.

---

## LLM Integration

- Reuses existing `llm_manager.ModelManager` (no duplicate infrastructure)
- Temperature 0.1 (deterministic)
- max_tokens 1024
- Stop sequences for clean JSON output
- Strict JSON schema with few-shot examples
- System prompt stored separately in `prompts.py`

---

## Future Fine-Tuning Compatibility

- Consistent JSON output schema
- Reusable system prompts
- Versioned extraction schemas
- Extraction error logging
- Dataset-ready input/output format
