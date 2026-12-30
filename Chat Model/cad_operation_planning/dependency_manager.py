"""
Dependency Manager

Manages operation dependencies using a directed acyclic graph (DAG).

Responsibilities:
- Track operation dependencies.
- Detect circular dependencies.
- Provide topological sorting for execution ordering.
- Validate that all dependencies reference existing operations.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Set
from collections import defaultdict


class CircularDependencyError(Exception):
    """Raised when a circular dependency is detected."""
    pass


class DependencyManager:
    """Manages operation dependencies using a DAG."""

    def __init__(self, operations: Optional[List[Dict[str, Any]]] = None):
        """Initialize the dependency manager.

        Args:
            operations: List of operation dicts with 'operation_id' and 'dependencies'.
        """
        # Adjacency list: operation_id -> set of dependency operation_ids
        self.graph: Dict[str, Set[str]] = defaultdict(set)
        # Reverse adjacency: operation_id -> set of operation_ids that depend on it
        self.reverse_graph: Dict[str, Set[str]] = defaultdict(set)
        self.operation_ids: Set[str] = set()

        if operations:
            self._build_from_operations(operations)

    def _build_from_operations(self, operations: List[Dict[str, Any]]) -> None:
        """Build the dependency graph from a list of operations.

        Args:
            operations: List of operation dicts with 'operation_id' and 'dependencies'.
        """
        for op in operations:
            op_id = op.get("operation_id")
            deps = op.get("dependencies", [])

            if op_id:
                self.operation_ids.add(op_id)
                for dep in deps:
                    self.graph[op_id].add(dep)
                    self.reverse_graph[dep].add(op_id)

    def add_operation(self, operation_id: str, dependencies: List[str] = []) -> None:
        """Add an operation with its dependencies.

        Args:
            operation_id: The operation identifier.
            dependencies: List of operation IDs that must complete first.
        """
        self.operation_ids.add(operation_id)
        for dep in dependencies:
            self.graph[operation_id].add(dep)
            self.reverse_graph[dep].add(operation_id)

    def has_circular_dependencies(self) -> bool:
        """Check if the dependency graph contains circular dependencies.

        Returns:
            True if circular dependencies exist, False otherwise.
        """
        # Use DFS-based cycle detection
        visited: Set[str] = set()
        rec_stack: Set[str] = set()

        def dfs(node: str) -> bool:
            visited.add(node)
            rec_stack.add(node)

            for neighbor in self.graph.get(node, set()):
                if neighbor not in visited:
                    if dfs(neighbor):
                        return True
                elif neighbor in rec_stack:
                    return True

            rec_stack.remove(node)
            return False

        for node in self.operation_ids:
            if node not in visited:
                if dfs(node):
                    return True

        return False

    def topological_sort(self) -> Optional[List[str]]:
        """Perform topological sort to determine execution order.

        Returns:
            List of operation IDs in topological order, or None if circular
            dependencies exist.
        """
        if self.has_circular_dependencies():
            return None

        # Kahn's algorithm
        in_degree: Dict[str, int] = defaultdict(int)
        for op_id in self.operation_ids:
            for dep in self.graph.get(op_id, set()):
                in_degree[dep] += 1  # dep is depended ON by op_id

        # Start with nodes that have no dependencies (in_degree = 0)
        queue: List[str] = [
            op_id for op_id in self.operation_ids if in_degree.get(op_id, 0) == 0
        ]
        # Ensure deterministic order by sorting
        queue.sort()

        result: List[str] = []

        while queue:
            # Pop the first (smallest) element for deterministic ordering
            current = queue.pop(0)
            result.append(current)

            # Reduce in_degree for all operations that depend on current
            for dependent in self.reverse_graph.get(current, set()):
                in_degree[dependent] -= 1
                if in_degree[dependent] == 0:
                    queue.append(dependent)

        # Sort the result for deterministic ordering
        result.sort()
        return result

    def validate_dependencies(
        self,
        operation_plan: Dict[str, Any],
    ) -> Tuple[bool, Optional[str]]:
        """Validate that all operation dependencies are valid.

        Args:
            operation_plan: The operation plan dict containing operations.

        Returns:
            Tuple of (is_valid, error_message).
        """
        operation_ids = {op.get("operation_id") for op in operation_plan.get("operations", []) if op.get("operation_id")}

        # Check that all dependencies reference existing operations
        for op in operation_plan.get("operations", []):
            op_id = op.get("operation_id")
            deps = op.get("dependencies", [])

            for dep in deps:
                if dep not in operation_ids:
                    return False, f"Operation '{op_id}' references unknown dependency: '{dep}'"

                # Check for circular dependencies after adding
                # (simple check - full check uses has_circular_dependencies)
                if dep == op_id:
                    return False, f"Operation '{op_id}' depends on itself"

        # Check for circular dependencies
        if self.has_circular_dependencies():
            return False, "Circular dependencies detected in operation plan"

        return True, None

    def get_execution_order(self) -> Optional[List[str]]:
        """Get the topological execution order.

        Returns:
            List of operation IDs in execution order, or None if circular
            dependencies exist.
        """
        order = self.topological_sort()
        return order