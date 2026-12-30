"""Macro Validation Module

Deterministic module that validates generated FreeCAD Python macros
before execution.

Major components:
- schemas: Pydantic models for validation results and error codes
- syntax_validator: Python AST syntax validation
- import_validator: Import allowlist verification
- api_validator: FreeCAD API and operation validation
- variable_validator: Variable and geometry reference checks
- security_validator: Unauthorized code detection
- plan_consistency: Compares macro implementation with operation plan
- output_validator: Checks required output and export operations
- validator: Main validation coordinator

The module is deterministic - no LLM calls are made in the validation pipeline.
All checks are based on Python AST inspection, regex pattern matching,
and configurable allowlists.

Typical usage:

    from macro_validation import validate_macro

    macro_code = """
    import FreeCAD as App
    import Part
    outer_cylinder = Part.makeCylinder(25, 100, App.Vector(0, 0, 0))
    inner_cylinder = Part.makeCylinder(15, 100, App.Vector(0, 0, 0))
    final_shape = outer_cylinder.cut(inner_cylinder)
    if final_shape.isNull():
        raise RuntimeError("Generated shape is null")
    if not final_shape.isValid():
        raise RuntimeError("Generated shape is invalid")
    doc = App.newDocument("GeneratedCADModel")
    final_object = doc.addObject("PartDesign::Feature", "GeneratedComponent")
    final_object.Shape = final_shape
    doc.recompute()
    import Mesh
    Mesh.export([final_object], "/output/model.stl")
    doc.saveAs("/output/model.FCStd")
    result = {"status": "SUCCESS", "component": "hollow_cylinder",
              "stl_path": "/output/model.stl", "fcstd_path": "/output/model.FCStd"}
    with open("/output/execution_result.json", "w") as f:
        json.dump(result, f, indent=4)
    """

    result = validate_macro(macro_code, operation_plan)
    print(f"Validation status: {result.validation_status}")
    print(f"Execution allowed: {result.execution_allowed}")
    print(f"Summary: {result.summary}")

"""

from .schemas import (
    ValidationResult,
    ValidationCheck,
    ErrorCode,
    ValidationStatus,
)
from .validator import validate_macro
from .schemas import ImportAllowlist, ApiAllowlist

__all__ = [
    "ValidationResult",
    "ValidationCheck",
    "ErrorCode",
    "ValidationStatus",
    "ImportAllowlist",
    "ApiAllowlist",
    "validate_macro",
]
