"""
Variable Manager

Manages a mapping between operation output references and Python variables.

Responsibilities:
- Track intermediate geometry variables.
- Resolve dependencies between operations.
- Ensure all references are available when needed.
- Provide deterministic variable name generation.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any


class VariableManager:
    """Manages a mapping between operation output references and Python variables."""

    def __init__(self) -> None:
        """Initialize the variable manager."""
        self.variable_registry: Dict[str, str] = {}  # reference -> Python variable name
        self.dependency_graph: Dict[str, List[str]] = {}  # reference -> list of dependency references

    def register(
        self,
        reference: str,
        variable_name: str,
        depends_on: Optional[List[str]] = None,
    ) -> None:
        """Register a new variable reference.

        Args:
            reference: The operation output reference (e.g., "outer_cylinder").
            variable_name: The Python variable name.
            depends_on: List of reference names that this variable depends on.
        """
        self.variable_registry[reference] = variable_name
        if depends_on:
            self.dependency_graph[reference] = depends_on
        else:
            self.dependency_graph[reference] = []

    def get_variable(self, reference: str) -> Optional[str]:
        """Get the Python variable name for a reference.

        Args:
            reference: The operation output reference.

        Returns:
            Python variable name, or None if not found.
        """
        return self.variable_registry.get(reference)

    def get_dependencies(self, reference: str) -> List[str]:
        """Get the dependency references for a given reference.

        Args:
            reference: The operation output reference.

        Returns:
            List of reference names that this reference depends on.
        """
        return self.dependency_graph.get(reference, [])

    def resolve_all(self, references: List[str]) -> Dict[str, Optional[str]]:
        """Resolve a list of references to their Python variable names.

        Args:
            references: List of reference names to resolve.

        Returns:
            Dictionary mapping reference names to Python variable names.
            None values indicate references that could not be resolved.
        """
        results: Dict[str, Optional[str]] = {}
        for ref in references:
            var_name = self.get_variable(ref)
            results[ref] = var_name
        return results

    def validate_dependencies(self, operation_references: List[str]) -> bool:
        """Validate that all operation dependencies are resolvable.

        Args:
            operation_references: List of reference names for consecutive operations.

        Returns:
            True if all dependencies are resolvable, False otherwise.
        """
        for i, ref in enumerate(operation_references):
            deps = self.get_dependencies(ref)
            for dep in deps:
                if dep not in self.variable_registry:
                    return False
        return True

    def get_all_variables(self) -> Dict[str, str]:
        """Get all registered variable names.

        Returns:
            Dictionary mapping reference names to Python variable names.
        """
        return self.variable_registry.copy()