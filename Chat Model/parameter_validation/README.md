# Parameter Validation and Engineering Constraint Checking Module

Deterministic validation module for the GenCAD.AI Parametric CAD Assistant.
Validates structured engineering JSON before it is passed to CAD operation
planning and Python macro generation stages. Acts as a reliability gate
between the AI-based interpretation layer and the deterministic CAD generation
pipeline.

Pipeline position:

```
User Input
  ↓
CAD Domain Filter  (ACCEPT required)
  ↓
Parameter Extraction  (LLM-based)
  ↓
Structured JSON Generation  (deterministic Python)
  ↓
Parameter Validation  (this module — deterministic Python, zero LLM calls)
  ↓
CAD Operation Planning → Python Macro Generation → FreeCAD Execution → STL Export
```

---

## Package Structure

```
parameter_validation/
├── __init__.py          # Public exports
├── config.py            # ValidationConfig re-export
├── validator.py         # Main ParameterValidator orchestration
├── schemas.py           # Pydantic models (ValidationResult, ValidationError, ...)
├── structural_validator.py   # Stage A: JSON structural validation
├── parameter_validator.py    # Stage B: Parameter-level validation
├── engineering_rules.py      # Stage C: Engineering constraint validation
├── feature_validator.py      # Stage D: Feature-level validation
├── readiness_checker.py      # Stage E: CAD readiness decision
├── error_handler.py          # Structured error/warning creation
├── tests/                # 37 unit tests (all passing)
└── README.md             # This file
```

---

## Public API

```python
from parameter_validation import ParameterValidator, validate_component_json
from parameter_validation.schemas import ValidationConfig

# Option 1: service instance
validator = ParameterValidator()
result = validator.validate(
    component_json=generated_json,
)

# Option 2: convenience function
result = validate_component_json(
    component_json=generated_json,
)

# Check CAD readiness
if result.cad_readiness == "READY":
    # Forward to CAD operation planning
    pass
else:
    # Return errors/warnings to user
    print(result.validation_summary)
    for err in result.errors:
        print(f"  {err.error_code}: {err.message}")
```

`ValidationResult` fields:
- `validation_status` — VALID / INVALID / INCOMPLETE / REQUIRES_CLARIFICATION / UNSUPPORTED
- `cad_readiness` — READY / NOT_READY
- `component_type` — the component type being validated
- `errors` — list of `ValidationError`
- `warnings` — list of `ValidationWarning`
- `missing_parameters` — required parameters not provided
- `failed_constraints` — list of failed engineering constraint descriptions
- `validation_summary` — human-readable summary
- `component_id` — component identifier
- `stage_reached` — last validation stage completed

---

## Validation Stages

| Stage | Purpose | Key Checks |
|---|---|---|
| A | Structural | Schema version, required fields, data types, units, parameter/feature structure |
| B | Parameter-level | Negative/zero dimensions, NaN/infinite, booleans as dimensions, invalid units |
| C | Engineering constraints | Component-specific geometric relations (inner<outer, hole≤plate, etc.) |
| D | Feature-level | Feature dimensions, count, positions, boundary clearance, feature-specific properties |
| E | Readiness | Final VALID/INVALID/INCOMPLETE decision for CAD generation |

---

## Supported Components (15 types)

| Component | Key Constraints |
|---|---|
| box | length>0, width>0, height>0 |
| cylinder | diameter>0, height>0 |
| hollow_cylinder | outer>0, inner>0, inner<outer, wall thickness |
| cone | base_diameter>0, height>0 |
| sphere | diameter>0 |
| rectangular_plate | length>0, width>0, thickness>0 |
| shaft | diameter>0, length>0 |
| disc | diameter>0, thickness>0 |
| prism | base_dimension>0, height>0 |
| plate_with_holes | base dims>0, hole_diameter>0, hole_diameter≤min(length,width), hole positions |
| cylinder_with_holes | cylinder dims>0, hole_diameter≤cylinder diameter |
| shaft_with_steps | section diameters>0, section lengths>0 |
| block_with_pockets | block dims>0, pocket depth≤thickness |
| mounting_plate | plate dims>0, hole_diameter≤min(length,width) |
| simple_mounting_bracket | base dims>0, leg_width>0, hole_diameter>0 |

---

## Error Codes

| Category | Codes |
|---|---|
| Structural | MALFORMED_JSON, MISSING_REQUIRED_FIELD, INVALID_DATA_TYPE, UNSUPPORTED_SCHEMA_VERSION |
| Parameter | NEGATIVE_DIMENSION, ZERO_DIMENSION, INVALID_NUMERICAL_VALUE, UNKNOWN_UNIT, BOOLEAN_AS_DIMENSION, NAN_VALUE, INFINITE_VALUE |
| Engineering | INVALID_GEOMETRIC_RELATION, HOLE_LARGER_THAN_COMPONENT, POCKET_DEPTH_INCOMPATIBLE, INVALID_FEATURE_POSITION, INCONSISTENT_SECTION_DIMENSIONS |
| Completeness | MISSING_DIMENSION, MISSING_FEATURE_POSITION, MISSING_REQUIRED_FEATURE_PROPERTY |
| Unsupported | UNSUPPORTED_COMPONENT_TYPE, UNSUPPORTED_FEATURE_TYPE, UNSUPPORTED_OPERATION_COMBINATION |

---

## Warning System

Warnings do not block CAD generation by default. Configurable thresholds:

- `min_wall_thickness_mm` (default 0.5)
- `min_feature_size_mm` (default 0.1)
- `max_dimension_mm` (default 10000)
- `boundary_clearance_mm` (default 1.0)

Warnings include: thin wall, small feature, feature near boundary, large dimension.

---

## Validation and Correction Separation

The module detects and reports issues but NEVER silently corrects them. If a conflict is detected (e.g., inner_diameter > outer_diameter), the error is returned with a suggested action for user correction.

---

## Integration with JSON Generator

The validation module runs after the Structured JSON Generator:

```python
from structured_json import generate_standard_json
from parameter_validation import validate_component_json

# 1. Generate structured JSON
json_result = generate_standard_json(extraction_result.parameters, session_id="s1")
if not json_result.success:
    return json_result.error.message

# 2. Validate
validation_result = validate_component_json(json_result.json)
if validation_result.cad_readiness == "READY":
    # Forward to CAD operation planning
    pass
else:
    # Return validation errors to user
    return validation_result.validation_summary
```

Integrated into `llm_server.py` at both `/cad/generate` and `/cad/task` endpoints.

---

## No LLM Calls

This module uses pure deterministic Python transformations:
- Pydantic structural validation
- Numerical range checks
- Component-specific geometric relation checks
- Feature position boundary checks

No additional LLM inference is invoked.

---

## Testing

```powershell
cd "Chat Model"
python -m pytest parameter_validation/tests/ -v
```

37 unit tests covering: schemas, error handling, structural validation, parameter validation, engineering rules, feature validation, readiness checking, and end-to-end validation.
