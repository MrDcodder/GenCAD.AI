"""
Operation Registry

Defines the library of supported CAD operations and their FreeCAD API mappings.

This is a controlled library of operations that the planner can use.
Only operations with implemented execution templates should be included.

Each operation has:
- Operation ID
- Operation type (matching FreeCAD Part API)
- Parameter schema
- Dependencies on other operations
- Input shape references
- Output shape reference
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any
from dataclasses import dataclass, field


@dataclass
class OperationDefinition:
    """Definition of a supported CAD operation."""
    operation_id: str
    operation_type: str
    description: str
    parameter_schema: Dict[str, Any]
    dependencies: List[str] = field(default_factory=list)
    input_references: List[str] = field(default_factory=list)
    output_reference: str = ""
    freecad_api: str = ""  # e.g., "Part.makeCylinder()", "Shape.cut()"


# Supported operation library
OPERATION_REGISTRY: Dict[str, OperationDefinition] = {}


def register_operation(
    operation_id: str,
    operation_type: str,
    description: str,
    parameter_schema: Dict[str, Any],
    dependencies: List[str] = None,
    input_references: List[str] = None,
    output_reference: str = "",
    freecad_api: str = "",
) -> None:
    """Register a supported CAD operation.

    Args:
        operation_id: Unique operation identifier.
        operation_type: Type of CAD operation (CREATE_BOX, BOOLEAN_CUT, etc.).
        description: Human-readable description.
        parameter_schema: Expected parameter names and types.
        dependencies: Operation IDs that must complete first.
        input_references: Output references from dependent operations.
        output_reference: Output shape reference for dependent operations.
        freecad_api: FreeCAD Python API code template.
    """
    if dependencies is None:
        dependencies = []
    if input_references is None:
        input_references = []

    OPERATION_REGISTRY[operation_id] = OperationDefinition(
        operation_id=operation_id,
        operation_type=operation_type,
        description=description,
        parameter_schema=parameter_schema,
        dependencies=dependencies,
        input_references=input_references,
        output_reference=output_reference,
        freecad_api=freecad_api,
    )


def get_operation(operation_id: str) -> Optional[OperationDefinition]:
    """Get an operation definition by ID.

    Args:
        operation_id: The operation identifier.

    Returns:
        OperationDefinition if found, None otherwise.
    """
    return OPERATION_REGISTRY.get(operation_id)


def list_supported_operations() -> List[str]:
    """List all supported operation IDs.

    Returns:
        List of operation IDs.
    """
    return list(OPERATION_REGISTRY.keys())


# Initialize operation registry with supported FreeCAD operations
# Primitive creation operations
register_operation(
    operation_id="CREATE_BOX",
    operation_type="CREATE_BOX",
    description="Create a rectangular box using Part.makeBox()",
    parameter_schema={
        "length": {"type": "float", "unit": "mm"},
        "width": {"type": "float", "unit": "mm"},
        "height": {"type": "float", "unit": "mm"},
    },
    freecad_api="Part.makeBox(length, width, height)",
)

register_operation(
    operation_id="CREATE_CYLINDER",
    operation_type="CREATE_CYLINDER",
    description="Create a cylinder using Part.makeCylinder()",
    parameter_schema={
        "radius": {"type": "float", "unit": "mm"},
        "height": {"type": "float", "unit": "mm"},
        "position": {"type": "list", "unit": "mm", "description": "[x, y, z]"},
    },
    freecad_api="Part.makeCylinder(radius, height)",
)

register_operation(
    operation_id="CREATE_SPHERE",
    operation_type="CREATE_SPHERE",
    description="Create a sphere using Part.makeSphere()",
    parameter_schema={
        "radius": {"type": "float", "unit": "mm"},
        "position": {"type": "list", "unit": "mm", "description": "[x, y, z]"},
    },
    freecad_api="Part.makeSphere(radius)",
)

register_operation(
    operation_id="CREATE_CONE",
    operation_type="CREATE_CONE",
    description="Create a cone using Part.makeCone()",
    parameter_schema={
        "base_radius": {"type": "float", "unit": "mm"},
        "top_radius": {"type": "float", "unit": "mm"},
        "height": {"type": "float", "unit": "mm"},
        "position": {"type": "list", "unit": "mm", "description": "[x, y, z]"},
    },
    freecad_api="Part.makeCone(base_radius, top_radius, height)",
)

# Boolean operations
register_operation(
    operation_id="BOOLEAN_CUT",
    operation_type="BOOLEAN_CUT",
    description="Remove material using Shape.cut()",
    parameter_schema={},
    dependencies=[],
    input_references=[],
    output_reference="cut_shape",
    freecad_api="cut_shape = shape1.cut(shape2)",
)

register_operation(
    operation_id="BOOLEAN_FUSE",
    operation_type="BOOLEAN_FUSE",
    description="Combine solids using Shape.fuse()",
    parameter_schema={},
    dependencies=[],
    input_references=[],
    output_reference="fused_shape",
    freecad_api="fused_shape = shape1.fuse(shape2)",
)

# Feature operations (placeholders - would need edge selection logic)
register_operation(
    operation_id="FILLET",
    operation_type="FILLET",
    description="Apply fillet to edges",
    parameter_schema={
        "radius": {"type": "float", "unit": "mm"},
        "edge_references": {"type": "list", "description": "Edge identifiers"},
    },
    dependencies=[],
    input_references=[],
    output_reference="filleted_shape",
)

register_operation(
    operation_id="CHAMFER",
    operation_type="CHAMFER",
    description="Apply chamfer to edges",
    parameter_schema={
        "distance": {"type": "float", "unit": "mm"},
        "edge_references": {"type": "list", "description": "Edge identifiers"},
    },
    dependencies=[],
    input_references=[],
    output_reference="chamfered_shape",
)

register_operation(
    operation_id="LINEAR_PATTERN",
    operation_type="LINEAR_PATTERN",
    description="Replicate features linearly",
    parameter_schema={
        "pattern_length": {"type": "float", "unit": "mm"},
        "pattern_spacing": {"type": "float", "unit": "mm"},
        "pattern_count": {"type": "int", "description": "Number of patterns"},
    },
    dependencies=[],
    input_references=[],
    output_reference="patterned_shape",
)

register_operation(
    operation_id="CIRCULAR_PATTERN",
    operation_type="CIRCULAR_PATTERN",
    description="Replicate features around an axis",
    parameter_schema={
        "pattern_angle": {"type": "float", "unit": "degree"},
        "pattern_count": {"type": "int", "description": "Number of patterns"},
        "pattern_axis": {"type": "list", "unit": "mm", "description": "[x, y, z]"},
    },
    dependencies=[],
    input_references=[],
    output_reference="patterned_shape",
)