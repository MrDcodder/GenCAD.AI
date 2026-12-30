"""Template Engine

Generates Python code from predefined FreeCAD API templates.

Responsible for:
- Mapping operation types to FreeCAD API templates.
- Populating templates with parameters from the operation plan.
- Managing intermediate geometry variable references.
- Producing deterministic, reproducible code.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Tuple

from .schemas import OperationMap, MacroGenerationResult, MacroGenerationError


def generate_macro_from_plan(
    operation_plan: Dict[str, Any],
    component_type: str,
) -> Tuple[str, MacroGenerationResult]:
    """Generate a FreeCAD Python macro from an operation plan.

    Args:
        operation_plan: The validated operation plan JSON.
        component_type: The component type string.

    Returns:
        Tuple of (generated_macro_code, generation_result).
    """
    from .schemas import MacroStatus, MacroGenerationResult as MGR

    # Validate the operation plan
    operations = operation_plan.get("operations", [])
    final_output = operation_plan.get("final_output", "")

    # Check that the plan has operations
    if not operations:
        error_result = MGR(
            generation_status=MacroStatus.INVALID_PLAN,
            component_id=operation_plan.get("component_id", ""),
            operations_generated=0,
            unsupported_operations=[],
            validation_status="INVALID",
            execution_ready=False,
        )
        return "", error_result

    # Check that the plan has a final_output
    if not final_output:
        error_result = MGR(
            generation_status=MacroStatus.INVALID_PLAN,
            component_id=operation_plan.get("component_id", ""),
            operations_generated=0,
            unsupported_operations=[],
            validation_status="INVALID",
            execution_ready=False,
        )
        return "", error_result

    # Check that all operation types are supported
    supported_ops = set(OPERATION_MAP.keys())
    for op in operations:
        op_type = op.get("operation_type", "")
        if op_type not in supported_ops:
            error_result = MGR(
                generation_status=MacroStatus.UNSUPPORTED_OPERATION,
                component_id=operation_plan.get("component_id", ""),
                operations_generated=0,
                unsupported_operations=[op_type],
                validation_status="INVALID",
                execution_ready=False,
            )
            return "", error_result

    # Generate variable names for all references
    variable_registry: Dict[str, str] = {}

    def get_variable_name(reference: str) -> str:
        """Get or create a Python variable name for a geometry reference."""
        if reference not in variable_registry:
            variable_registry[reference] = reference
        return variable_registry[reference]

    # Generate variable names for all input references
    for op in operations:
        for ref in op.get("input_references", []):
            get_variable_name(ref)
        # Also register the operation output variable
        var_name = op.get("operation_id", f"op_{operations.index(op)}")
        variable_registry[var_name] = var_name

    # Determine the final shape variable name
    final_var = get_variable_name(final_output)

    # Generate operation code
    code_lines = []

    for i, op in enumerate(operations):
        op_id = op.get("operation_id", f"op_{i}")
        op_type = op.get("operation_type", "")
        parameters = op.get("parameters", {})
        dependencies = op.get("dependencies", [])
        input_references = op.get("input_references", [])

        # Get the operation map
        op_map = get_operation_map(op_type)
        if op_map is None:
            code_lines.append(f"# SKIPPED: {op_type} - not in operation map")
            continue

        # Get variable names for input references
        input_vars = [get_variable_name(ref) for ref in input_references]

        if op_map["requires_references"] and input_vars:
            # Operations that need input references (Boolean operations, etc.)
            # Build the FreeCAD API call with input variables
            api_template = op_map["free_cad_api"]
            code = api_template
            # Replace shape1, shape2 placeholders with input variables in order
            for i, var_name in enumerate(input_vars):
                placeholder = f"shape{i+1}"
                code = code.replace(placeholder, var_name, 1)
            code = f"{op_id} = {code}"
        else:
            # Operations that don't need input references (primitive creation)
            # Populate parameters from the parameters dict
            param_parts = []
            for key, val in parameters.items():
                if isinstance(val, (int, float)):
                    param_parts.append(f"{key}={val}.0")
                else:
                    param_parts.append(f"{key}={val}")

            param_str = ", ".join(param_parts)
            api_template = op_map["free_cad_api"]
            # Build the complete API call
            # Split the template at the first parenthesis and insert parameters
            if "(" in api_template:
                prefix = api_template.split("(")[0]
                code = f"{op_id} = {prefix}({param_str})"
            else:
                code = f"{op_id} = {api_template}"

        code_lines.append(code)

    operation_code = "\n        ".join(code_lines)

    # Build the macro code using a list of lines for precise control
    lines: List[str] = []

    # Header
    lines.append("import FreeCAD as App")
    lines.append("import Part")
    lines.append("import Mesh")
    lines.append("import json")
    lines.append("import os")
    lines.append("import traceback")
    lines.append("")
    lines.append("def generate_model():")
    lines.append("")
    lines.append("    try:")
    lines.append("        # 1. Create FreeCAD document")
    lines.append('        doc = App.newDocument("GeneratedCADModel")')
    lines.append("")
    lines.append("        # 2. Execute CAD operations")
    lines.append(f"        {operation_code}")
    lines.append("")
    lines.append("        # 3. Validate final shape")
    lines.append(f"        final_shape = {final_var}")
    lines.append("        if final_shape.isNull():")
    lines.append("            raise RuntimeError(\"Generated shape is null\")")
    lines.append("")
    lines.append("        if not final_shape.isValid():")
    lines.append("            raise RuntimeError(\"Generated shape is invalid\")")
    lines.append("")
    lines.append("        if len(final_shape.Solids) == 0:")
    lines.append("            raise RuntimeError(\"No valid solid generated\")")
    lines.append("")
    lines.append('        # 4. Add final shape to document')
    lines.append('        final_object = doc.addObject(')
    lines.append('            "PartDesign::Feature",')
    lines.append('            "GeneratedComponent")')
    lines.append("")
    lines.append('        final_object.Shape = final_shape')
    lines.append("")
    lines.append("        # 5. Recompute document")
    lines.append("        doc.recompute()")
    lines.append("")
    lines.append("        # 6. Export STL")
    lines.append('        import Mesh')
    lines.append('        Mesh.export(')
    lines.append('            [final_object],')
    lines.append('            "/output/model.stl")')
    lines.append("")
    lines.append("        # 7. Save FreeCAD document")
    lines.append('        doc.saveAs("/output/model.FCStd")')
    lines.append("")
    lines.append("        # 8. Write execution result")
    lines.append('        result = {')
    lines.append('            "status": "SUCCESS",')
    lines.append(f'            "component": "{component_type}",')
    lines.append('            "stl_path": "/output/model.stl",')
    lines.append('            "fcstd_path": "/output/model.FCStd"')
    lines.append("        }")
    lines.append("")
    lines.append('        with open("/output/execution_result.json", "w") as f:')
    lines.append('            json.dump(result, f, indent=4)')
    lines.append("")
    lines.append("    except Exception as e:")
    lines.append("")
    lines.append("        result = {")
    lines.append('            "status": "FAILED",')
    lines.append('            "error": str(e),')
    lines.append('            "traceback": traceback.format_exc()')
    lines.append("        }")
    lines.append("")
    lines.append('        with open("/output/execution_result.json", "w") as f:')
    lines.append('            json.dump(result, f, indent=4)')
    lines.append("")
    lines.append("    generate_model()")

    macro_code = "\n".join(lines)

    # Create the generation result
    result = MGR(
        generation_status=MacroStatus.SUCCESS,
        component_id=operation_plan.get("component_id", ""),
        macro_file=None,  # Will be set by the caller
        operations_generated=len(operations),
        unsupported_operations=[],
        validation_status="VALID",
        execution_ready=True,
    )

    return macro_code, result


# Predefined operation mappings - the single source of truth for supported operations
OPERATION_MAP: Dict[str, Any] = {
    "CREATE_BOX": {
        "free_cad_api": "Part.makeBox(length, width, height)",
        "description": "Create a rectangular box",
        "requires_references": False,
    },
    "CREATE_CYLINDER": {
        "free_cad_api": "Part.makeCylinder(radius, height, App.Vector(x, y, z))",
        "description": "Create a cylinder",
        "requires_references": False,
    },
    "CREATE_SPHERE": {
        "free_cad_api": "Part.makeSphere(radius, App.Vector(x, y, z))",
        "description": "Create a sphere",
        "requires_references": False,
    },
    "CREATE_CONE": {
        "free_cad_api": "Part.makeCone(base_radius, top_radius, height, App.Vector(x, y, z))",
        "description": "Create a cone",
        "requires_references": False,
    },
    "BOOLEAN_CUT": {
        "free_cad_api": "shape1.cut(shape2)",
        "description": "Remove material using Boolean cut",
        "requires_references": True,
    },
    "BOOLEAN_FUSE": {
        "free_cad_api": "shape1.fuse(shape2)",
        "description": "Combine solids using Boolean fuse",
        "requires_references": True,
    },
    "FILLET": {
        "free_cad_api": "Part.makeFillet(shape, edges, radius)",
        "description": "Apply fillet to edges",
        "requires_references": True,
    },
    "CHAMFER": {
        "free_cad_api": "Part.makeChamfer(shape, edges, distance)",
        "description": "Apply chamfer to edges",
        "requires_references": True,
    },
}


def get_operation_map(operation_type: str) -> Optional[Dict[str, Any]]:
    """Get the FreeCAD API mapping for an operation type.

    Args:
        operation_type: The CAD operation type.

    Returns:
        OperationMap dict if found, None otherwise.
    """
    return OPERATION_MAP.get(operation_type)


def list_supported_operations() -> List[str]:
    """List all supported operation types.

    Returns:
        List of operation type strings.
    """
    return list(OPERATION_MAP.keys())
