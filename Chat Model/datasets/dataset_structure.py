"""
Dataset Structure Definitions for Phase 12

This file defines the data structures for the various datasets used in training
the CAD agent. Each dataset type corresponds to a specific learning objective.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime


@dataclass
class RequirementUnderstandingExample:
    """Dataset 1: Natural language to structured engineering requirements."""
    input: str  # Natural language description
    output: Dict[str, Any]  # Structured requirements (width, height, thickness, etc.)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class RequirementToCADPlanExample:
    """Dataset 2: Engineering specification to FreeCAD operation sequence."""
    input: Dict[str, Any]  # Structured requirements
    output: List[Dict[str, Any]]  # FreeCAD operation sequence
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CADPlanToFreeCADAPIExample:
    """Dataset 3: Operation sequence to FreeCAD commands."""
    input: List[Dict[str, Any]]  # FreeCAD operation sequence
    output: List[Dict[str, Any]]  # FreeCAD commands
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FreeCADAPIDescriptionExample:
    """Dataset 4: FreeCAD commands to engineering description."""
    input: List[Dict[str, Any]]  # FreeCAD commands
    output: str  # Engineering description
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CADErrorCorrectionExample:
    """Dataset 5: CAD error correction patterns."""
    input: Dict[str, Any]  # Failed command + error context
    output: Dict[str, Any]  # Corrected command
    error_type: str  # Type of error (invalid_sketch, invalid_geometry, etc.)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class CADModificationExample:
    """Dataset 6: CAD modification examples."""
    input: str  # Modification request (e.g., "Make it 20 mm wider")
    output: List[Dict[str, Any]]  # Modified FreeCAD command sequence
    original_commands: List[Dict[str, Any]]  # Original command sequence
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class GeometryReasoningExample:
    """Dataset 7: Geometry reasoning examples."""
    input: Dict[str, Any]  # Geometric parameters
    output: Dict[str, Any]  # Calculated geometric properties
    geometry_type: str  # Type of reasoning (volume, area, distance, angle, etc.)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class MechanicalEngineeringKnowledgeExample:
    """Dataset 8: Mechanical engineering knowledge."""
    input: str  # Knowledge query or context
    output: str  # Engineering knowledge answer
    knowledge_type: str  # Type of knowledge (materials, fasteners, tolerances, etc.)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SketchUnderstandingExample:
    """Dataset 9: Sketch to CAD understanding."""
    input: str  # Path to sketch image or image data
    output: Dict[str, Any]  # Extracted geometry, dimensions, constraints
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class DesignExperienceExample:
    """Dataset 10: Design experience examples."""
    problem: str  # Problem statement
    design_process: List[str]  # Steps taken
    failures: List[Dict[str, Any]]  # Failed attempts
    corrections: List[Dict[str, Any]]  # Applied corrections
    final_solution: Dict[str, Any]  # Successful solution
    timestamp: datetime = field(default_factory=datetime.now)
    metadata: Dict[str, Any] = field(default_factory=dict)


# Dataset registry for easy access
DATASET_TYPES = {
    "requirement_understanding": RequirementUnderstandingExample,
    "requirement_to_cad_plan": RequirementToCADPlanExample,
    "cad_plan_to_freecad_api": CADPlanToFreeCADAPIExample,
    "freecad_api_to_description": FreeCADAPIDescriptionExample,
    "cad_error_correction": CADErrorCorrectionExample,
    "cad_modification": CADModificationExample,
    "geometry_reasoning": GeometryReasoningExample,
    "mechanical_engineering_knowledge": MechanicalEngineeringKnowledgeExample,
    "sketch_understanding": SketchUnderstandingExample,
    "design_experience": DesignExperienceExample,
}


def get_dataset_schema(dataset_type: str) -> type:
    """Get the schema class for a dataset type."""
    return DATASET_TYPES.get(dataset_type)


def list_dataset_types() -> List[str]:
    """List all available dataset types."""
    return list(DATASET_TYPES.keys())


if __name__ == "__main__":
    # Example usage
    print("Dataset Structure Definitions")
    print("=" * 40)
    for dataset_type in list_dataset_types():
        schema = get_dataset_schema(dataset_type)
        print(f"- {dataset_type}: {schema.__name__}")