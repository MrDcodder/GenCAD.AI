"""
CAD Command Protocol
Validates JSON commands against the command schema and dispatches
to the FreeCADController for execution.
"""

import json
from typing import Dict, Any, List, Optional

import sys
import os

# Use absolute imports for the package modules
from cad.controller.command_schema import validate_command, validate_commands, get_schema
from cad.controller.freecad_controller import FreeCADController


# Global controller instance
_controller: Optional[FreeCADController] = None


def init_controller(document_name: str = "AI_Document") -> FreeCADController:
    """
    Initialize the FreeCADController instance.
    
    Args:
        document_name: Name for the new document
        
    Returns:
        Configured FreeCADController instance
    """
    global _controller
    _controller = FreeCADController(document_name)
    return _controller


def get_controller() -> Optional[FreeCADController]:
    """
    Get the current FreeCADController instance.
    
    Returns:
        Current FreeCADController or None if not initialized
    """
    return _controller


def validate_and_execute(command: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validate a CAD command against the schema and execute it.
    
    Args:
        command: Command dictionary with 'operation' and 'parameters' fields
        
    Returns:
        Dict with validation/execution result
    """
    # Step 1: Validate the command
    validation_result = validate_command(command)
    
    if not validation_result.get("valid", False):
        return {
            "status": "validation_error",
            "message": validation_result.get("message", "Command validation failed"),
            "valid": False
        }
    
    # Step 2: Get the controller
    controller = get_controller()
    if controller is None:
        return {
            "status": "error",
            "message": "FreeCADController not initialized. Call init_controller() first.",
            "valid": False
        }
    
    # Step 3: Execute the command
    result = controller.execute_command(command)
    result["valid"] = True
    result["message"] = "Command executed successfully"
    
    return result


def validate_and_execute_commands(commands: List[Dict[str, Any]]) -> Dict[str, Any]:
    """
    Validate and execute multiple CAD commands.
    
    Args:
        commands: List of command dictionaries
        
    Returns:
        Dict with validation/execution results for all commands
    """
    # Step 1: Validate all commands
    validation_result = validate_commands(commands)
    
    if not validation_result.get("valid", True):
        # Return first validation error
        first_error = validation_result.get("results", [{}])[0]
        return {
            "status": "validation_error",
            "message": first_error.get("message", "Command validation failed"),
            "valid": False,
            "results": validation_result.get("results", [])
        }
    
    # Step 2: Get the controller
    controller = get_controller()
    if controller is None:
        return {
            "status": "error",
            "message": "FreeCADController not initialized. Call init_controller() first.",
            "valid": False
        }
    
    # Step 3: Execute all commands
    result = controller.execute_commands(commands)
    result["valid"] = True
    result["message"] = "All commands executed successfully"
    
    return result


def execute_from_json(json_str: str) -> Dict[str, Any]:
    """
    Execute commands from a JSON string.
    
    Args:
        json_str: JSON string with commands
        
    Returns:
        Dict with status and results
    """
    try:
        data = json.loads(json_str)
    except json.JSONDecodeError as e:
        return {
            "status": "error",
            "message": f"Invalid JSON: {str(e)}",
            "valid": False
        }
    
    # Check format
    if "commands" in data:
        return validate_and_execute_commands(data["commands"])
    elif "operation" in data:
        return validate_and_execute(data)
    else:
        return {
            "status": "error",
            "message": "Invalid JSON format. Expected 'commands' array or single command object with 'operation' field",
            "valid": False
        }


def get_supported_operations() -> List[str]:
    """
    Get list of all supported CAD operations.
    
    Returns:
        List of operation names
    """
    from cad.controller.command_schema import COMMAND_SCHEMAS
    return list(COMMAND_SCHEMAS.keys())


def get_operation_details(operation: str) -> Optional[Dict[str, Any]]:
    """
    Get schema details for a specific operation.
    
    Args:
        operation: Operation name
        
    Returns:
        Dict with operation schema or None if not found
    """
    from .command_schema import COMMAND_SCHEMAS
    return COMMAND_SCHEMAS.get(operation)


# Example usage
if __name__ == "__main__":
    # Initialize controller
    controller = init_controller("MyDocument")
    
    # Example command
    example_command = {
        "operation": "create_document",
        "parameters": {
            "name": "MyDocument"
        }
    }
    
    # Validate and execute
    result = validate_and_execute(example_command)
    print(json.dumps(result, indent=2))