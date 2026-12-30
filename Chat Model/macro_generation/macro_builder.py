"""Macro Builder

Assembles the complete FreeCAD Python macro from generated code components.

Responsible for:
- Combining import statements, operation code, and cleanup code.
- Managing the variable registry across operations.
- Producing a complete, executable FreeCAD macro.
- Supporting headless FreeCAD execution.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Tuple

from .schemas import (
    MacroStatus,
    MacroGenerationResult,
    MacroGenerationError,
    OPERATION_MAP,
)
from .template_engine import generate_macro_from_plan


class MacroBuilder:
    """Builds a complete FreeCAD Python macro from operation plans."""

    def build(
        self,
        operation_plan: Dict[str, Any],
        component_type: str,
    ) -> Tuple[str, dict]:
        """Build a complete FreeCAD Python macro.

        Args:
            operation_plan: The validated operation plan JSON.
            component_type: The component type string.

        Returns:
            Tuple of (generated_macro_code, generation_metadata).
        """
        # Use the template engine to generate the macro
        macro_code, result = generate_macro_from_plan(
            operation_plan, component_type
        )

        # The result from generate_macro_from_plan already contains
        # the macro_code and a MacroGenerationResult
        # We just need to extract the metadata from the result

        metadata = self._generate_metadata(operation_plan, result)

        return macro_code, metadata

    def _generate_metadata(
        self,
        operation_plan: Dict[str, Any],
        result: MacroGenerationResult,
    ) -> dict:
        """Generate metadata about the macro generation.

        Args:
            operation_plan: The operation plan dictionary.
            result: The MacroGenerationResult from generation.

        Returns:
            Dictionary with generation metadata.
        """
        return {
            "operations_count": len(operation_plan.get("operations", [])),
            "component_type": operation_plan.get("component_type", ""),
            "component_id": operation_plan.get("component_id", ""),
            "final_output": operation_plan.get("final_output", ""),
            "validation_status": result.validation_status,
            "execution_ready": result.execution_ready,
            "generation_status": result.generation_status,
            "unsupported_operations": result.unsupported_operations,
        }

    def validate_plan(self, operation_plan: Dict[str, Any]) -> bool:
        """Validate the operation plan before building the macro.

        Args:
            operation_plan: The operation plan dictionary.

        Returns:
            True if the plan is valid and ready for macro generation.
        """
        # Check that the plan has operations
        operations = operation_plan.get("operations", [])
        if not operations:
            return False

        # Check that the plan has a final_output
        if not operation_plan.get("final_output"):
            return False

        # Check that all operation types are supported
        for op in operations:
            op_type = op.get("operation_type", "")
            if op_type not in OPERATION_MAP:
                return False

        return True


# Provide a convenience instance
macro_builder = None  # Will be initialized on import


def init_macro_builder() -> None:
    """Initialize the global macro builder instance."""
    global macro_builder  # noqa: E0602
    macro_builder = MacroBuilder()
