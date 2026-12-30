"""
Missing Parameter Detection module for the GenCAD.AI Parametric CAD Assistant.

Deterministic detection of missing engineering parameters from LLM extraction output.
Identifies component requirements, compares against extracted parameters, detects
incomplete feature definitions, determines CAD readiness, and generates clarification
questions — all without additional LLM calls.

Pipeline position:
    LLM Parameter Extraction ↓ Missing Parameter Detection ↓
    COMPLETE → Structured JSON Generation
    INCOMPLETE → Ask clarification question
    REQUIRES_CLARIFICATION → Ask user to resolve ambiguity
    UNSUPPORTED → Return unsupported response

Usage:
    from missing_parameter_detection import detect_missing_parameters, validate_component_json
    from missing_parameter_detection.schemas import DetectionInput

    # Basic detection
    result = detect_missing_parameters(DetectionInput(
        component_type=ComponentType.HOLLOW_CYLINDER,
        extracted_parameters={
            "outer_diameter": 50.0,
            "height": 100.0,
        },
    ))

    if result.cad_ready:
        # Proceed to JSON generation
        pass
    else:
        # Ask clarification questions
        for question in result.clarification_questions:
            print(question)
"""

from __future__ import annotations

from .detector import detect_missing_parameters, update_with_clarification
from .schemas import DetectionInput, DetectionResult, DetectionStatus, ComponentType, ErrorCode, Severity
from .parameter_registry import (
    COMPONENT_REGISTRY,
    get_component_definition,
    get_required_parameters,
    get_optional_parameters,
    is_supported_component,
    resolve_component_type,
    list_supported_components,
)
from .feature_requirements import (
    check_feature_parameter_presence,
    get_feature_parameter_requirements,
    is_feature_parameter_required,
    is_feature_parameter_optional,
    check_feature_parameter_presence,
)
from .clarification import generate_clarification_questions

__all__ = [
    "detect_missing_parameters",
    "update_with_clarification",
    "DetectionInput",
    "DetectionResult",
    "DetectionStatus",
    "ComponentType",
    "ErrorCode",
    "Severity",
    "COMPONENT_REGISTRY",
    "get_component_definition",
    "get_required_parameters",
    "get_optional_parameters",
    "is_supported_component",
    "resolve_component_type",
    "list_supported_components",
    "check_feature_parameter_presence",
    "get_feature_parameter_requirements",
    "is_feature_parameter_required",
    "is_feature_parameter_optional",
    "generate_clarification_questions",
]