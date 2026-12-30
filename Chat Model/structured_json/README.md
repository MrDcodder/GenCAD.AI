# Structured Engineering JSON Generation Module

Transforms extracted engineering parameters (from the Parameter Extraction module)
into a consistent, standardised, versioned JSON representation consumable by
downstream validation and CAD generation modules.

Pipeline position:

```
User Input
  ↓
CAD Domain Filter  (ACCEPT required)
  ↓
Parameter Extraction  (LLM-based)
  ↓
Structured JSON Generation  (this module — deterministic Python, zero LLM calls)
  ↓
Pydantic Validation → Engineering Validation → CAD Operation Planning
```

---

## Package Structure

```
structured_json/
├── __init__.py          # Public exports
├── schemas.py           # Pydantic models (StandardComponentJSON, ...)
├── json_schema.py       # Versioned JSON Schema (draft-07)
├── component_registry.py # Component definitions + aliases
├── parameter_mapper.py   # Parameter name normalisation
├── unit_normalizer.py    # Unit conversion to mm / degree
├── feature_mapper.py     # Geometric feature representation
├── modification_handler.py # Component modification (partial updates)
├── error_handler.py      # Structured error creation
├── generator.py          # Main JSONGenerator orchestration
├── serializer.py         # JSON serialisation utilities
├── tests/                # 30 unit tests (all passing)
└── README.md             # This file
```

---

## Public API

```python
from structured_json import JSONGenerator, generate_standard_json
from structured_json.schemas import StandardComponentJSON, GeneratorConfig

# Option 1: service instance
generator = JSONGenerator()
result = generator.generate(
    extracted_parameters=extraction_result.parameters,
    session_id="user_123",
)

# Option 2: convenience function
result = generate_standard_json(
    extracted_parameters=extraction_result.parameters,
    session_id="default",
)

if result.success:
    standard_json = result.json
    print(standard_json.component_type)  # e.g. "hollow_cylinder"
    print(standard_json.status)          # success / incomplete / unsupported / ...
    print(standard_json.parameters)      # dict of StructuredParameter
    print(standard_json.missing_parameters)
else:
    print(result.error.message)
```

`StandardComponentJSON` fields:
- `schema_version` — "1.0"
- `component_id` — unique identifier
- `component_type` — canonical component type name
- `status` — success / incomplete / unsupported / ambiguous / conflict / error
- `units` — {"length": "mm", "angle": "degree"}
- `parameters` — dict of `StructuredParameter` (value in mm + original value/unit)
- `features` — list of `StructuredFeature`
- `missing_parameters` — required params not provided
- `ambiguities` — list of `AmbiguityDetail`
- `assumptions` — explicit assumptions
- `modification_metadata` — records of modifications
- `metadata` — traceability (source, model, timestamp, session_id)

---

## Supported Components

15 component types with configurable required/optional parameters:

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

Component aliases recognised (tube/sleeve/spacer → hollow_cylinder, etc.).

---

## Parameter Normalisation

Input terminology → canonical parameter name:

| Input | Standard |
|---|---|
| OD, Outside diameter | outer_diameter |
| ID, Inside diameter | inner_diameter |
| Wall thickness | thickness |
| Hole dia | hole_diameter |
| Number of holes | hole_count |

Parameters with different geometric meanings (length, height, thickness) remain separate.

---

## Unit Normalisation

All lengths converted to millimetres; angles to degrees:

| Input | Standard |
|---|---|
| 5 cm | 50 mm |
| 0.1 m | 100 mm |
| 2 inches | 50.8 mm |
| 90 degree | 90 degree |

Original values and units preserved for traceability.

---

## Feature Representation

Geometric features (hole, slot, pocket, fillet, chamfer, groove, step, pattern, cutout) with:
- feature_type, parameters, count, positions, orientation, description

Positions/orientations not assumed unless specified.

---

## Modification Handling

Partial updates preserve unchanged parameters:

```python
modified = apply_modification(
    existing_json=existing,
    updated_parameters={"height": 100.0},
)
# diameter=40 preserved, height=100 updated
```

---

## Error Handling

Safe fallback on all failure modes:

| Error | Behavior |
|---|---|
| Unknown component | structured error, may be recoverable |
| Unknown parameter | structured error, recoverable |
| Missing required field | structured error, recoverable |
| Invalid value | structured error, recoverable |
| Unknown unit | structured error, recoverable |
| Conflicting mapping | structured error, not recoverable |
| Validation failure | structured error, recoverable |
| Serialisation failure | structured error, not recoverable |

Never silently invents dimensions or converts failures into CAD models.

---

## JSON Schema

Versioned JSON Schema (draft-07) at `structured_json/json_schema.py`.
Pydantic models enforce structural correctness; engineering checks validate
dimensional relationships (e.g. inner_diameter < outer_diameter).

---

## Testing

```powershell
cd "Chat Model"
python -m pytest structured_json/tests/ -v
```

30 unit tests covering: schemas, component registry, parameter mapping,
unit conversion, feature mapping, modification handling, error handling,
generator, serialization.

---

## Integration with CAD Filter + Parameter Extraction

The JSON generator runs only after both the CAD Domain Filter returns ACCEPT
and the Parameter Extraction succeeds:

```python
from cad_filter import CadFilterService
from parameter_extraction import ParameterExtractor
from structured_json import generate_standard_json

# 1. CAD filter
filter_result = cad_filter.classify(user_input, session_id="s1")
if not filter_result.should_forward:
    return filter_result.response_message

# 2. Parameter extraction
extraction_result = extractor.extract(user_input, session_id="s1")
if not extraction_result.success:
    return extraction_result.error.message

# 3. Structured JSON generation
json_result = generate_standard_json(
    extraction_result.parameters, session_id="s1"
)
if not json_result.success:
    return json_result.error.message

# 4. Forward json_result.json to CAD operation planning
```

Integrated into `llm_server.py` at both `/cad/generate` and `/cad/task` endpoints.

---

## No LLM Calls

This module uses pure deterministic Python transformations:
- Parameter name normalisation (dictionary lookup)
- Unit normalisation (conversion factors)
- Feature structuring (direct mapping)
- Missing parameter mapping (set difference)
- JSON construction (Pydantic models)

No additional LLM inference is invoked.
