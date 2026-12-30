"""
CAD Operation Planning Module

Deterministic module that converts validated engineering JSON into an ordered
sequence of CAD construction operations.

The planner:
1. Reads validated component parameters.
2. Identifies the component type.
3. Identifies requested geometric features.
4. Selects the appropriate CAD construction strategy from the component registry.
5. Determines the required geometric operations.
6. Establishes the correct operation sequence and dependencies using a DAG.
7. Generates a structured CAD Operation Plan in JSON.
8. Verifies that all required operations are supported.
9. Passes the operation plan to the Python Macro Generator.

The module produces reproducible construction plans for identical input JSON.
"""

from __future__ import annotations

import json
from typing import Dict, List, Optional, Any, Tuple
from enum import Enum

from .component_registry import (
    COMPONENT_REGISTRY,
    get_component_strategy,
    list_supported_components,
    validate_parameters_against_schema,
)
from .operation_registry import OPERATION_REGISTRY, get_operation, list_supported_operations
from .dependency_manager import DependencyManager, CircularDependencyError
from .plan_validator import PlanValidator, ValidationResult

from structured_json.schemas import StandardComponentJSON, GenerationStatus


class PlanningStatus(str, Enum):
    """Status of the CAD operation planning result."""
    READY = "ready"
    INVALID = "invalid"
    UNSUPPORTED = "unsupported"
    INCOMPLETE = "incomplete"


class CADOperationPlan:
    """Represents a generated CAD operation plan."""

    def __init__(
        self,
        plan_version: str = "1.0",
        component_id: str = "",
        component_type: str = "",
        planning_status: PlanningStatus = PlanningStatus.INVALID,
        operations: Optional[List[Dict[str, Any]]] = None,
        final_output: str = "",
        validation_requirements: Optional[List[str]] = None,
        errors: Optional[List[str]] = None,
    ):
        self.plan_version = plan_version
        self.component_id = component_id
        self.component_type = component_type
        self.planning_status = planning_status
        self.operations = operations or []
        self.final_output = final_output
        self.validation_requirements = validation_requirements or []
        self.errors = errors or []

    def to_dict(self) -> Dict[str, Any]:
        """Convert the plan to a dictionary."""
        return {
            "plan_version": self.plan_version,
            "component_id": self.component_id,
            "component_type": self.component_type,
            "planning_status": self.planning_status.value,
            "operations": self.operations,
            "final_output": self.final_output,
            "validation_requirements": self.validation_requirements,
            "errors": self.errors,
        }

    def to_json(self) -> str:
        """Convert the plan to JSON string."""
        return json.dumps(self.to_dict(), indent=2)


class CADOperationPlanner:
    """Main planner that converts validated engineering JSON into an operation plan."""

    def __init__(self):
        """Initialize the CAD operation planner."""
        self.dependency_manager = DependencyManager()

    def plan(self, validated_json: StandardComponentJSON) -> CADOperationPlan:
        """Generate a CAD operation plan from validated engineering JSON.

        Args:
            validated_json: The validated StandardComponentJSON input.

        Returns:
            CADOperationPlan with the generated plan or validation errors.
        """
        component_type = validated_json.component_type
        component_id = validated_json.component_id
        parameters = validated_json.parameters
        features = validated_json.features
        status = validated_json.status

        # Step 1: Check if component type is supported
        strategy = get_component_strategy(component_type)
        if strategy is None:
            return CADOperationPlan(
                component_id=component_id,
                component_type=component_type,
                planning_status=PlanningStatus.UNSUPPORTED,
                errors=[f"Component type '{component_type}' is not supported"],
            )

        # Step 2: Check required parameters are present
        missing = [p for p in strategy.required_parameters if p not in parameters]
        if missing:
            return CADOperationPlan(
                component_id=component_id,
                component_type=component_type,
                planning_status=PlanningStatus.INCOMPLETE,
                errors=[f"Missing required parameters: {', '.join(missing)}"],
            )

        # Step 3: Generate operation templates from the component strategy
        operation_templates = strategy.operation_templates

        # Step 4: Build operation plan with parameters filled in
        operations = self._fill_operation_parameters(
            operation_templates, parameters, features
        )

        # Step 5: Set up dependency manager and validate
        self.dependency_manager = DependencyManager(operations)

        # Step 6: Validate dependencies
        dep_valid, dep_error = self.dependency_manager.validate_dependencies({
            "operations": operations,
        })
        if not dep_valid:
            return CADOperationPlan(
                component_id=component_id,
                component_type=component_type,
                planning_status=PlanningStatus.INVALID,
                errors=[dep_error],
                operations=operations,
            )

        # Step 7: Validate the full plan using PlanValidator
        plan_dict = {
            "plan_version": "1.0",
            "component_id": component_id,
            "component_type": component_type,
            "operations": operations,
            "final_output": self._determine_final_output(operations),
        }
        validator_result = PlanValidator.validate(plan_dict)

        # Step 8: Build the final CADOperationPlan
        plan = CADOperationPlan(
            plan_version="1.0",
            component_id=component_id,
            component_type=component_type,
            planning_status=PlanningStatus[validator_result.planning_status.upper()],
            operations=operations,
            final_output=self._determine_final_output(operations),
            validation_requirements=strategy.geometry_validation,
            errors=validator_result.errors,
        )

        # If plan is not READY, clear operations
        if plan.planning_status != PlanningStatus.READY:
            plan.operations = []

        return plan

    def _fill_operation_parameters(
        self,
        templates: List[Any],
        parameters: Dict[str, StructuredParameter],
        features: List[Any],
    ) -> List[Dict[str, Any]]:
        """Fill in operation parameters from the provided component parameters.

        Args:
            templates: List of operation templates from the component strategy.
            parameters: The component's parameter dictionary.
            features: The component's feature list.

        Returns:
            List of operation dicts with filled-in parameters.
        """
        operations = []

        # Build a lookup of parameter values
        param_values = {}
        for param_name, param_obj in parameters.items():
            if hasattr(param_obj, 'value'):
                param_values[param_name] = param_obj.value
            elif isinstance(param_obj, (int, float)):
                param_values[param_name] = param_obj

        for i, template in enumerate(templates):
            op_id = template.operation_id
            op_type = template.operation_type

            # Fill parameters from the component parameters
            filled_params = {}
            param_schema = template.parameter_schema

            for param_name, param_spec in param_schema.items():
                # Try to get the value from component parameters
                if param_name in param_values:
                    filled_params[param_name] = param_values[param_name]
                elif param_name in parameters:
                    # Handle StructuredParameter objects
                    param_obj = parameters[param_name]
                    if hasattr(param_obj, 'value'):
                        filled_params[param_name] = param_obj.value
                    elif isinstance(param_obj, (int, float)):
                        filled_params[param_name] = param_obj
                    else:
                        filled_params[param_name] = param_obj
                else:
                    # Check if there's a default or if it's optional
                    # For required parameters, we'll leave them out and
                    # the validator will flag it
                    filled_params[param_name] = None

            # Build the operation dict
            op_dict = {
                "operation_id": op_id,
                "operation_type": op_type,
                "parameters": filled_params,
                "dependencies": template.dependencies,
                "output_reference": template.output_reference,
                "input_references": template.input_references,
            }

            operations.append(op_dict)

        return operations

    def _determine_final_output(self, operations: List[Dict[str, Any]]) -> str:
        """Determine the final output reference from the operation plan.

        Args:
            operations: List of operation dictionaries.

        Returns:
            The final output reference string.
        """
        # Find the last operation that has an output_reference
        # and return that reference. If no operation has one, use "final_shape".
        for op in reversed(operations):
            if op.get("output_reference"):
                return op["output_reference"]
        return "final_shape"

    def generate_plan(self, validated_json: StandardComponentJSON) -> CADOperationPlan:
        """Public method to generate a CAD operation plan.

        Args:
            validated_json: The validated StandardComponentJSON input.

        Returns:
            CADOperationPlan ready for consumption by the Python Macro Generator.
        """
        return self.plan(validated_json)