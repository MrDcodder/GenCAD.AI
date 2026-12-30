"""
CAD Operation Planning Module

Deterministic module that converts validated engineering JSON into ordered
sequences of CAD construction operations.

Major components:
- component_registry: Maps component types to construction strategies
- operation_registry: Library of supported CAD operations
- planner: Main planning logic that generates operation plans
- dependency_manager: DAG-based dependency management and topological sorting
- plan_validator: Validation of generated operation plans
- templates: Component-specific operation templates (partial - placeholders)

The module produces reproducible construction plans for identical input JSON
using deterministic Python logic - no LLM calls in the planning pipeline.
"""

from .component_registry import COMPONENT_REGISTRY, get_component_strategy, list_supported_components
from .operation_registry import OPERATION_REGISTRY, get_operation, list_supported_operations
from .planner import CADOperationPlanner, CADOperationPlan, PlanningStatus
from .dependency_manager import DependencyManager, CircularDependencyError
from .plan_validator import PlanValidator, ValidationResult

__all__ = [
    "CADOperationPlanner",
    "CADOperationPlan",
    "PlanningStatus",
    "COMPONENT_REGISTRY",
    "get_component_strategy",
    "list_supported_components",
    "OPERATION_REGISTRY",
    "get_operation",
    "list_supported_operations",
    "DependencyManager",
    "CircularDependencyError",
    "PlanValidator",
    "ValidationResult",
]