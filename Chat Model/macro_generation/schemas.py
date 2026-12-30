"""
Pydantic schemas for the Python Macro Generation module.

Defines input/output models for macro generation, operation mapping,
and execution results.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Literal
from enum import Enum
from pydantic import BaseModel, Field


class MacroStatus(str, Enum):
    """Status of the macro generation result."""
    SUCCESS = "success"
    FAILED = "failed"
    INVALID_PLAN = "invalid_plan"
    UNSUPPORTED_OPERATION = "unsupported_operation"


class MacroGenerationResult(BaseModel):
    """Result of macro generation."""
    generation_status: MacroStatus = Field(
        ..., description="Status of the macro generation."
    )
    component_id: str = Field(
        ..., description="Component identifier."
    )
    macro_file: Optional[str] = Field(
        None, description="Path to the generated .FCMacro file."
    )
    operations_generated: int = Field(
        ..., ge=0, description="Number of operations generated."
    )
    unsupported_operations: List[str] = Field(
        default_factory=list,
        description="List of operation types that could not be generated.",
    )
    validation_status: Literal["VALID", "INVALID"] = Field(
        ..., description="Whether the operation plan was valid."
    )
    execution_ready: bool = Field(
        ..., description="Whether the macro is ready for FreeCAD execution."
    )


class MacroGenerationError(BaseModel):
    """Error information for macro generation failures."""
    error_type: str = Field(..., description="Type of generation error.")
    message: str = Field(..., description="Human-readable error message.")
    operation_type: Optional[str] = Field(
        None, description="Operation type involved, if applicable."
    )
    recovery: str = Field(
        ..., description="Suggested recovery action."
    )


class OperationMap(BaseModel):
    """Mapping between operation types and FreeCAD implementations."""
    operation_type: str = Field(..., description="CAD operation type.")
    free_cad_api: str = Field(..., description="FreeCAD Python API call.")
    description: str = Field(
        ..., description="Human-readable description."
    )
    requires_references: bool = Field(
        False, description="Whether the operation requires input references."
    )


# Predefined operation mappings - the single source of truth for supported operations
OPERATION_MAP: Dict[str, OperationMap] = {
    "CREATE_BOX": OperationMap(
        operation_type="CREATE_BOX",
        free_cad_api="Part.makeBox(length, width, height)",
        description="Create a rectangular box",
        requires_references=False,
    ),
    "CREATE_CYLINDER": OperationMap(
        operation_type="CREATE_CYLINDER",
        free_cad_api="Part.makeCylinder(radius, height, App.Vector(x, y, z))",
        description="Create a cylinder",
        requires_references=False,
    ),
    "CREATE_SPHERE": OperationMap(
        operation_type="CREATE_SPHERE",
        free_cad_api="Part.makeSphere(radius, App.Vector(x, y, z))",
        description="Create a sphere",
        requires_references=False,
    ),
    "CREATE_CONE": OperationMap(
        operation_type="CREATE_CONE",
        free_cad_api="Part.makeCone(base_radius, top_radius, height, App.Vector(x, y, z))",
        description="Create a cone",
        requires_references=False,
    ),
    "BOOLEAN_CUT": OperationMap(
        operation_type="BOOLEAN_CUT",
        free_cad_api="shape1.cut(shape2)",
        description="Remove material using Boolean cut",
        requires_references=True,
    ),
    "BOOLEAN_FUSE": OperationMap(
        operation_type="BOOLEAN_FUSE",
        free_cad_api="shape1.fuse(shape2)",
        description="Combine solids using Boolean fuse",
        requires_references=True,
    ),
    "FILLET": OperationMap(
        operation_type="FILLET",
        free_cad_api="Part.makeFillet(shape, edges, radius)",
        description="Apply fillet to edges",
        requires_references=True,
    ),
    "CHAMFER": OperationMap(
        operation_type="CHAMFER",
        free_cad_api="Part.makeChamfer(shape, edges, distance)",
        description="Apply chamfer to edges",
        requires_references=True,
    ),
}


def get_operation_map(operation_type: str) -> Optional[OperationMap]:
    """Get the FreeCAD API mapping for an operation type.

    Args:
        operation_type: The CAD operation type.

    Returns:
        OperationMap if found, None otherwise.
    """
    return OPERATION_MAP.get(operation_type)


def list_supported_operations() -> List[str]:
    """List all supported operation types.

    Returns:
        List of operation type strings.
    """
    return list(OPERATION_MAP.keys())