"""Macro Validation Schemas

Pydantic models for validation results, error codes, and check schemas.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Literal
from enum import Enum
from pydantic import BaseModel, Field


class ValidationStatus(str, Enum):
    """Status of a single validation check."""
    PASS = "pass"
    FAIL = "fail"
    ERROR = "error"


class ErrorCode(str, Enum):
    """Structured error codes for validation failures."""
    SYNTAX_ERROR = "syntax_error"
    INVALID_IMPORT = "invalid_import"
    UNSUPPORTED_API = "unsupported_api"
    UNDEFINED_VARIABLE = "undefined_variable"
    DUPLICATE_REFERENCE = "duplicate_reference"
    INVALID_DEPENDENCY = "invalid_dependency"
    MISSING_OPERATION = "missing_operation"
    UNEXPECTED_OPERATION = "unexpected_operation"
    PARAMETER_MISMATCH = "parameter_mismatch"
    UNSAFE_FUNCTION = "unsafe_function"
    UNAUTHORIZED_FILE_ACCESS = "unauthorized_file_access"
    INVALID_OUTPUT_PATH = "invalid_output_path"
    MISSING_SHAPE_CHECK = "missing_shape_check"
    MISSING_EXPORT = "missing_export"
    VALID = "valid"
    ERROR = "error"


class ValidationCheck(BaseModel):
    """A single validation check result."""
    check_name: str = Field(..., description="Name of the validation check")
    status: ValidationStatus = Field(..., description="Result status (pass/fail/error)")
    error_code: Optional[ErrorCode] = Field(None, description="Error code if check failed")
    message: str = Field(..., description="Human-readable error message")
    line: Optional[int] = Field(None, description="Source line number, where available")
    column: Optional[int] = Field(None, description="Source column number, where available")
    operation_id: Optional[str] = Field(None, description="Affected operation ID, where applicable")


class ValidationResult(BaseModel):
    """Complete validation result for a generated macro."""
    validation_status: ValidationStatus = Field(
        ..., description="Overall validation status"
    )
    execution_allowed: bool = Field(
        ..., description="Whether the macro can proceed to execution"
    )
    component_id: str = Field(
        ..., description="Component identifier"
    )
    macro_path: Optional[str] = Field(
        None, description="Path to the generated .FCMacro file"
    )
    checks: List[ValidationCheck] = Field(
        default_factory=list, description="List of individual validation checks"
    )
    errors: List[str] = Field(
        default_factory=list, description="Flat list of error messages"
    )
    warnings: List[str] = Field(
        default_factory=list, description="List of warnings"
    )
    summary: str = Field(
        ..., description="Human-readable summary of validation result"
    )


class ImportAllowlist(BaseModel):
    """Configurable import allowlist for macro validation."""
    allowed: List[str] = Field(
        default_factory=lambda: [
            "FreeCAD",
            "Part",
            "Mesh",
            "json",
            "os",
            "traceback",
        ],
        description="List of fully-qualified module names allowed in macros",
    )
    # Short names that are allowed when imported as `import X`
    short_allowed: List[str] = Field(
        default_factory=lambda: ["FreeCAD", "Part", "Mesh", "json", "os", "traceback"],
        description="Short module names allowed without prefix",
    )
    prohibited: List[str] = Field(
        default_factory=lambda: [
            "subprocess",
            "socket",
            "requests",
            "urllib",
            "ctypes",
            "importlib",
        ],
        description="List of fully-qualified module names prohibited in macros",
    )


class ApiAllowlist(BaseModel):
    """Configurable API allowlist for FreeCAD operations."""
    approved_apis: List[str] = Field(
        default_factory=lambda: [
            "App.newDocument",
            "Part.makeBox",
            "Part.makeCylinder",
            "Part.makeSphere",
            "Part.makeCone",
            "Part.makeFillet",
            "Part.makeChamfer",
            "Shape.cut",
            "Shape.fuse",
            "Shape.common",
            "doc.addObject",
            "doc.recompute",
            "doc.saveAs",
            "Mesh.export",
            "Part.show",
            "o",  # object alias
        ],
        description="List of approved FreeCAD Python API calls",
    )
    approved_operation_types: List[str] = Field(
        default_factory=lambda: [
            "CREATE_BOX",
            "CREATE_CYLINDER",
            "CREATE_SPHERE",
            "CREATE_CONE",
            "BOOLEAN_CUT",
            "BOOLEAN_FUSE",
            "FILLET",
            "CHAMFER",
        ],
        description="List of approved operation types from the operation registry",
    )

