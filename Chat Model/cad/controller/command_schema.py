"""
CAD Command Schema
Defines the JSON schema for CAD operations.
"""

import json
from typing import Dict, Any, List, Optional


# Define the schema for each operation
COMMAND_SCHEMAS = {
    "create_document": {
        "description": "Create a new FreeCAD document",
        "parameters": {
            "name": {"type": "string", "description": "Name for the document"}
        },
        "required": ["name"]
    },
    
    "create_body": {
        "description": "Create a new body in the document",
        "parameters": {
            "body_name": {"type": "string", "description": "Name for the body"}
        },
        "required": []
    },
    
    "create_sketch": {
        "description": "Create a new sketch",
        "parameters": {
            "id": {"type": "string", "description": "Name for the sketch"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": []
    },
    
    "add_line": {
        "description": "Add a line to a sketch",
        "parameters": {
            "start_point": {"type": "array", "items": "number", "description": "Starting point [x, y, z]"},
            "end_point": {"type": "array", "items": "number", "description": "Ending point [x, y, z]"},
            "sketch_name": {"type": "string", "description": "Name of the sketch"}
        },
        "required": ["start_point", "end_point"]
    },
    
    "add_rectangle": {
        "description": "Add a rectangle to a sketch",
        "parameters": {
            "center": {"type": "array", "items": "number", "description": "Center point [x, y, z]"},
            "width": {"type": "number", "description": "Rectangle width"},
            "height": {"type": "number", "description": "Rectangle height"},
            "sketch_name": {"type": "string", "description": "Name of the sketch"}
        },
        "required": ["center", "width", "height"]
    },
    
    "add_circle": {
        "description": "Add a circle to a sketch",
        "parameters": {
            "center": {"type": "array", "items": "number", "description": "Center point [x, y, z]"},
            "radius": {"type": "number", "description": "Circle radius"},
            "sketch_name": {"type": "string", "description": "Name of the sketch"}
        },
        "required": ["center", "radius"]
    },
    
    "add_arc": {
        "description": "Add an arc to a sketch",
        "parameters": {
            "center": {"type": "array", "items": "number", "description": "Center point [x, y, z]"},
            "radius": {"type": "number", "description": "Arc radius"},
            "start_angle": {"type": "number", "description": "Start angle in degrees"},
            "end_angle": {"type": "number", "description": "End angle in degrees"},
            "sketch_name": {"type": "string", "description": "Name of the sketch"}
        },
        "required": ["center", "radius", "start_angle", "end_angle"]
    },
    
    "add_constraint": {
        "description": "Add a constraint to a sketch",
        "parameters": {
            "constraint_type": {"type": "string", "description": "Type of constraint"},
            "geometry_index": {"type": "integer", "description": "Index of geometry to constrain"},
            "value": {"type": "number", "description": "Constraint value (optional)"},
            "sketch_name": {"type": "string", "description": "Name of the sketch"}
        },
        "required": ["constraint_type", "geometry_index"]
    },
    
    "pad": {
        "description": "Create a pad (extrude) feature",
        "parameters": {
            "sketch": {"type": "string", "description": "Name of the sketch to pad"},
            "length": {"type": "number", "description": "Extrusion length"},
            "direction": {"type": "array", "items": "number", "description": "Direction vector [x, y, z]"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["sketch", "length"]
    },
    
    "pocket": {
        "description": "Create a pocket (cut) feature",
        "parameters": {
            "sketch": {"type": "string", "description": "Name of the sketch to pocket"},
            "length": {"type": "number", "description": "Pocket depth"},
            "direction": {"type": "array", "items": "number", "description": "Direction vector [x, y, z]"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["sketch", "length"]
    },
    
    "hole": {
        "description": "Create holes",
        "parameters": {
            "diameter": {"type": "number", "description": "Hole diameter"},
            "positions": {"type": "array", "items": "array", "description": "List of [x, y, z] positions"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["diameter"]
    },
    
    "revolve": {
        "description": "Create a revolve feature",
        "parameters": {
            "sketch": {"type": "string", "description": "Name of the sketch to revolve"},
            "angle": {"type": "number", "description": "Revolution angle in degrees"},
            "axis": {"type": "array", "items": "number", "description": "Axis vector [x, y, z]"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["sketch"]
    },
    
    "fillet": {
        "description": "Apply fillet to edges",
        "parameters": {
            "edge_indices": {"type": "array", "items": "integer", "description": "List of edge indices"},
            "radius": {"type": "number", "description": "Fillet radius"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["edge_indices", "radius"]
    },
    
    "chamfer": {
        "description": "Apply chamfer to edges",
        "parameters": {
            "edge_indices": {"type": "array", "items": "integer", "description": "List of edge indices"},
            "distance": {"type": "number", "description": "Chamfer distance"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["edge_indices", "distance"]
    },
    
    "boolean_union": {
        "description": "Perform boolean union operation",
        "parameters": {
            "objects": {"type": "array", "items": "string", "description": "List of object names to union"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["objects"]
    },
    
    "boolean_cut": {
        "description": "Perform boolean cut operation",
        "parameters": {
            "tool_object": {"type": "string", "description": "Name of the object to cut with"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["tool_object"]
    },
    
    "linear_pattern": {
        "description": "Create a linear pattern of features",
        "parameters": {
            "feature": {"type": "string", "description": "Name of the feature to pattern"},
            "count": {"type": "integer", "description": "Number of instances"},
            "direction": {"type": "array", "items": "number", "description": "Direction vector [x, y, z]"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["feature", "count", "direction"]
    },
    
    "circular_pattern": {
        "description": "Create a circular pattern of features",
        "parameters": {
            "feature": {"type": "string", "description": "Name of the feature to pattern"},
            "count": {"type": "integer", "description": "Number of instances"},
            "angle": {"type": "number", "description": "Total angle for pattern"},
            "axis": {"type": "array", "items": "number", "description": "Axis vector [x, y, z]"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["feature", "count", "angle", "axis"]
    },
    
    "mirror": {
        "description": "Create a mirror of a feature",
        "parameters": {
            "feature": {"type": "string", "description": "Name of the feature to mirror"},
            "plane": {"type": "string", "description": "Mirror plane (XY, YZ, XZ)"},
            "body_name": {"type": "string", "description": "Name of the body"}
        },
        "required": ["feature"]
    },
    
    "measure_bounding_box": {
        "description": "Calculate bounding box of an object",
        "parameters": {
            "object_name": {"type": "string", "description": "Name of the object"}
        },
        "required": ["object_name"]
    },
    
    "measure_volume": {
        "description": "Calculate volume of an object",
        "parameters": {
            "object_name": {"type": "string", "description": "Name of the object"}
        },
        "required": ["object_name"]
    },
    
    "measure_surface_area": {
        "description": "Calculate surface area of an object",
        "parameters": {
            "object_name": {"type": "string", "description": "Name of the object"}
        },
        "required": ["object_name"]
    },
    
    "validate_topology": {
        "description": "Validate topology of an object",
        "parameters": {
            "object_name": {"type": "string", "description": "Name of the object"}
        },
        "required": ["object_name"]
    },
    
    "check_collision": {
        "description": "Check for collision between two objects",
        "parameters": {
            "object1": {"type": "string", "description": "Name of first object"},
            "object2": {"type": "string", "description": "Name of second object"}
        },
        "required": ["object1", "object2"]
    },
    
    "check_clearance": {
        "description": "Check minimum clearance between two objects",
        "parameters": {
            "object1": {"type": "string", "description": "Name of first object"},
            "object2": {"type": "string", "description": "Name of second object"},
            "min_clearance": {"type": "number", "description": "Minimum required clearance"}
        },
        "required": ["object1", "object2", "min_clearance"]
    },
    
    "validate_dimensions": {
        "description": "Validate object dimensions against requirements",
        "parameters": {
            "object_name": {"type": "string", "description": "Name of the object"},
            "requirements": {"type": "object", "description": "Dict with dimension requirements"}
        },
        "required": ["object_name", "requirements"]
    },
    
    "export_step": {
        "description": "Export object to STEP format",
        "parameters": {
            "object_name": {"type": "string", "description": "Name of object to export"},
            "file_path": {"type": "string", "description": "Path for the exported file"}
        },
        "required": []
    },
    
    "export_iges": {
        "description": "Export object to IGES format",
        "parameters": {
            "object_name": {"type": "string", "description": "Name of object to export"},
            "file_path": {"type": "string", "description": "Path for the exported file"}
        },
        "required": []
    },
    
    "export_stl": {
        "description": "Export object to STL format",
        "parameters": {
            "object_name": {"type": "string", "description": "Name of object to export"},
            "file_path": {"type": "string", "description": "Path for the exported file"},
            "linear_deflection": {"type": "number", "description": "Linear deflection for mesh"},
            "angular_deflection": {"type": "number", "description": "Angular deflection for mesh"}
        },
        "required": []
    },
    
    "export_fcstd": {
        "description": "Save document as FCStd format",
        "parameters": {
            "file_path": {"type": "string", "description": "Path for the exported file"}
        },
        "required": []
    },
    
    "export_dxf": {
        "description": "Export 2D sketch to DXF format",
        "parameters": {
            "object_name": {"type": "string", "description": "Name of sketch to export"},
            "file_path": {"type": "string", "description": "Path for the exported file"}
        },
        "required": []
    },
    
    "analyze_cad_file": {
        "description": "Auto-detect format and analyze any CAD file",
        "parameters": {
            "file_path": {"type": "string", "description": "Path to the CAD file to analyze"}
        },
        "required": ["file_path"]
    },
    
    "analyze_step": {
        "description": "Analyze STEP/IGES file",
        "parameters": {
            "file_path": {"type": "string", "description": "Path to the STEP/IGES file"}
        },
        "required": ["file_path"]
    },
    
    "analyze_stl": {
        "description": "Analyze STL file",
        "parameters": {
            "file_path": {"type": "string", "description": "Path to the STL file"}
        },
        "required": ["file_path"]
    },
    
    "analyze_fcstd": {
        "description": "Analyze FCStd file (feature tree + geometry)",
        "parameters": {
            "file_path": {"type": "string", "description": "Path to the FCStd file"}
        },
        "required": ["file_path"]
    },
    
    "analyze_sketch_image": {
        "description": "Analyze sketch image and extract geometry",
        "parameters": {
            "file_path": {"type": "string", "description": "Path to the sketch image file"},
            "backend": {"type": "string", "description": "internal or sketch-to-cad"},
            "auto_crop": {"type": "boolean", "description": "Detect and rectify the paper sheet"},
            "reference_points": {"type": "array", "description": "Two working-image [x, y] reference points"},
            "reference_length_mm": {"type": "number", "description": "Known physical distance between reference points"},
            "width_mm": {"type": "number", "description": "Known physical width of the drawing"},
            "ortho_snap": {"type": "number", "description": "Snap near-horizontal/vertical strokes within this many degrees"}
        },
        "required": ["file_path"]
    },
    
    "sketch_to_freecad": {
        "description": "Analyze sketch and generate FreeCAD commands",
        "parameters": {
            "file_path": {"type": "string", "description": "Path to the sketch image file"},
            "scale": {"type": "number", "description": "Additional scale multiplier"},
            "backend": {"type": "string", "description": "internal or sketch-to-cad"},
            "auto_crop": {"type": "boolean", "description": "Detect and rectify the paper sheet"},
            "reference_points": {"type": "array", "description": "Two working-image [x, y] reference points"},
            "reference_length_mm": {"type": "number", "description": "Known physical distance between reference points"},
            "width_mm": {"type": "number", "description": "Known physical width of the drawing"},
            "ortho_snap": {"type": "number", "description": "Snap near-horizontal/vertical strokes within this many degrees"}
        },
        "required": ["file_path"]
    }
}


def validate_command(command: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate a CAD command against the schema.
    
    Args:
        command: Command dictionary to validate
        
    Returns:
        Dict with validation result
    """
    if not isinstance(command, dict):
        return {
            "valid": False,
            "message": "Command must be a dictionary"
        }
    
    operation = command.get("operation")
    if not operation:
        return {
            "valid": False,
            "message": "Command must have an 'operation' field"
        }
    
    if operation not in COMMAND_SCHEMAS:
        return {
            "valid": False,
            "message": f"Unknown operation: {operation}"
        }
    
    schema = COMMAND_SCHEMAS[operation]
    params = command.get("parameters", {})
    
    # Check required parameters
    missing = []
    for param in schema.get("required", []):
        if param not in params:
            missing.append(param)
    
    if missing:
        return {
            "valid": False,
            "message": f"Missing required parameters: {', '.join(missing)}"
        }
    
    # Validate parameter types
    errors = []
    for param, value in params.items():
        if param not in schema.get("parameters", {}):
            errors.append(f"Unknown parameter: {param}")
            continue
        
        param_schema = schema["parameters"][param]
        expected_type = param_schema.get("type")
        
        if expected_type == "boolean" and not isinstance(value, bool):
            errors.append(f"Parameter '{param}' must be a boolean")
        elif expected_type == "string" and not isinstance(value, str):
            errors.append(f"Parameter '{param}' must be a string")
        elif expected_type == "number" and not isinstance(value, (int, float)):
            errors.append(f"Parameter '{param}' must be a number")
        elif expected_type == "integer" and not isinstance(value, int):
            errors.append(f"Parameter '{param}' must be an integer")
        elif expected_type == "array":
            if not isinstance(value, list):
                errors.append(f"Parameter '{param}' must be an array")
    
    if errors:
        return {
            "valid": False,
            "message": "; ".join(errors)
        }
    
    return {
        "valid": True,
        "message": "Command is valid"
    }


def validate_commands(commands: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Validate a list of CAD commands.
    
    Args:
        commands: List of command dictionaries
        
    Returns:
        Dict with validation results
    """
    results = []
    all_valid = True
    
    for i, command in enumerate(commands):
        result = validate_command(command)
        result["index"] = i
        results.append(result)
        if not result.get("valid"):
            all_valid = False
    
    return {
        "valid": all_valid,
        "results": results
    }


def get_schema() -> Dict[str, Any]:
    """
    Get the complete command schema.
    
    Returns:
        Dict with the full schema
    """
    return {
        "schema": COMMAND_SCHEMAS,
        "description": "CAD Command Schema for FreeCAD operations"
    }


def get_operation_schema(operation: str) -> Optional[Dict[str, Any]]:
    """
    Get schema for a specific operation.
    
    Args:
        operation: Operation name
        
    Returns:
        Dict with operation schema or None
    """
    return COMMAND_SCHEMAS.get(operation)


# Example usage
if __name__ == "__main__":
    # Example command
    example_command = {
        "operation": "create_sketch",
        "parameters": {
            "id": "Sketch001"
        }
    }
    
    result = validate_command(example_command)
    print(json.dumps(result, indent=2))