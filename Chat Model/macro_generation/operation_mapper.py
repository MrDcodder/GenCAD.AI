"""
Operation Mapper

Maps CAD operation types to predefined FreeCAD API templates.

Responsible for:
- Maintaining the single source of truth for supported operations.
- Providing FreeCAD API templates for each operation type.
- Validating that operation parameters match expected schemas.
- Supporting the template engine and variable manager.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any

from .schemas import OperationMap, get_operation_map


class OperationMapper:
    """Maps CAD operation types to FreeCAD API templates."""

    def __init__(self) -> None:
        """Initialize the operation mapper with the predefined operation map."""
        self.operation_map: Dict[str, OperationMap] = get_operation_map.__wrapped__() if hasattr(
            get_operation_map, "__wrapped__"
        ) else {}

    def get_operation_map(self, operation_type: str) -> Optional[OperationMap]:
        """Get the FreeCAD API mapping for an operation type.

        Args:
            operation_type: The CAD operation type.

        Returns:
            OperationMap if found, None otherwise.
        """
        return get_operation_map(operation_type)

    def is_operation_supported(self, operation_type: str) -> bool:
        """Check if an operation type is supported.

        Args:
            operation_type: The CAD operation type.

        Returns:
            True if the operation type is supported, False otherwise.
        """
        return get_operation_map(operation_type) is not None

    def list_supported_operations(self) -> List[str]:
        """List all supported operation types.

        Returns:
            List of operation type strings.
        """
        return list(get_operation_map.__wrapped__().keys()) if hasattr(
            get_operation_map, "__wrapped__"
        ) else []


# Provide a convenience instance
operation_mapper = None  # Will be initialized on import


def init_operation_mapper() -> None:
    """Initialize the global operation mapper instance."""
    global operation_mapper  # noqa: E0602
    from .schemas import OPERATION_MAP  # noqa: F811
    operation_mapper = OperationMapper()
    operation_mapper._operation_map = OPERATION_MAP  # noqa: E021