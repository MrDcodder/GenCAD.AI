"""
Plan Validator

Validates the generated CAD Operation Plan JSON against the supported operation
library, parameter schemas, and dependency constraints.

Use Pydantic for schema validation and deterministic Python logic for
dependency and operation validation.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass, field

from .operation_registry import OperationDefinition, OPERATION_REGISTRY
from .dependency_manager import DependencyManager, CircularDependencyError


@dataclass
class ValidationResult:
    """Result of operation plan validation."""
    is_valid: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    planning_status: str = "INVALID"  # READY, INVALID, UNSUPPORTED, INCOMPLETE


class PlanValidator:
    """Validates CAD Operation Plan JSON."""

    @staticmethod
    def validate(operation_plan: Dict[str, Any]) -> ValidationResult:
        """Validate a CAD operation plan.

        Args:
            operation_plan: The operation plan dictionary to validate.

        Returns:
            ValidationResult with validity status and details.
        """
        errors: List[str] = []
        warnings: List[str] = []

        # 1. Check plan has required top-level fields
        if "plan_version" not in operation_plan:
            errors.append("Missing 'plan_version' field")
        if "component_id" not in operation_plan:
            errors.append("Missing 'component_id' field")
        if "component_type" not in operation_plan:
            errors.append("Missing 'component_type' field")
        if "operations" not in operation_plan:
            errors.append("Missing 'operations' field")
        if "final_output" not in operation_plan:
            errors.append("Missing 'final_output' field")

        if errors:
            return ValidationResult(
                is_valid=False,
                errors=errors,
                planning_status="INVALID",
            )

        # 2. Check that all operations belong to supported operation library
        operation_ids = {op.get("operation_id") for op in operation_plan.get("operations", []) if op.get("operation_id")}
        for op_id in operation_ids:
            if op_id not in OPERATION_REGISTRY:
                errors.append(f"Operation '{op_id}' is not in the supported operation library")

        # 3. Validate all operation parameters match their schemas
        for op in operation_plan.get("operations", []):
            op_id = op.get("operation_id")
            if not op_id:
                errors.append("Operation missing 'operation_id'")
                continue

            op_def = OPERATION_REGISTRY.get(op_id)
            if op_def is None:
                errors.append(f"Operation '{op_id}' definition not found in registry")
                continue

            params = op.get("parameters", {})
            param_schema = op_def.parameter_schema

            # Check required parameters
            for param_name, param_spec in param_schema.items():
                if "required" in param_spec and param_name not in params:
                    errors.append(f"Operation '{op_id}': Missing required parameter '{param_name}'")

                # Check parameter type
                if param_name in params:
                    param_value = params[param_name]
                    # Basic type check
                    if "type" in param_spec:
                        expected_type = param_spec["type"]
                        if expected_type == "float" and not isinstance(param_value, (int, float)):
                            errors.append(f"Operation '{op_id}': Parameter '{param_name}' should be a float, got {type(param_value).__name__}")
                        elif expected_type == "int" and not isinstance(param_value, int):
                            errors.append(f"Operation '{op_id}': Parameter '{param_name}' should be an int, got {type(param_value).__name__}")
                        elif expected_type == "list" and not isinstance(param_value, list):
                            errors.append(f"Operation '{op_id}': Parameter '{param_name}' should be a list, got {type(param_value).__name__}")

        # 4. Validate dependencies reference existing operations
        operation_ids_set = {op.get("operation_id") for op in operation_plan.get("operations", []) if op.get("operation_id")}
        for op in operation_plan.get("operations", []):
            op_id = op.get("operation_id")
            deps = op.get("dependencies", [])
            for dep in deps:
                if dep not in operation_ids_set and dep != "none":
                    errors.append(f"Operation '{op_id}' references undefined dependency: '{dep}'")

        # 5. Check for circular dependencies using dependency manager
        dep_manager = DependencyManager(operation_plan.get("operations", []))
        if dep_manager.has_circular_dependencies():
            errors.append("Circular dependencies detected in operation plan")

        # 6. Validate final_output reference exists
        final_output = operation_plan.get("final_output", "")
        op_ids = {op.get("operation_id") for op in operation_plan.get("operations", []) if op.get("operation_id")}
        if final_output and final_output not in op_ids:
            # Check if final_output references an output_reference instead
            found = False
            for op in operation_plan.get("operations", []):
                if op.get("output_reference") == final_output:
                    found = True
                    break
            if not found:
                errors.append(f"Final output reference '{final_output}' does not reference any operation's output")

        # 7. Check that all operations have unique operation_ids
        op_ids_list = [op.get("operation_id") for op in operation_plan.get("operations", []) if op.get("operation_id")]
        if len(op_ids_list) != len(set(op_ids_list)):
            errors.append("Duplicate operation_ids found in operation plan")

        # Determine planning status
        if errors:
            planning_status = "INVALID"
        elif dep_manager.has_circular_dependencies():
            planning_status = "INVALID"
        elif not operation_ids:
            planning_status = "INCOMPLETE"
        else:
            planning_status = "READY"

        return ValidationResult(
            is_valid=len(errors) == 0,
            errors=errors,
            warnings=warnings,
            planning_status=planning_status,
        )