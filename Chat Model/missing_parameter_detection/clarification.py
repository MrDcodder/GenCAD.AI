"""
Clarification question generation for the missing parameter detection module.

Generates concise, component-specific questions for missing parameters.
All questions are deterministic Python — no LLM calls.

Questions follow these guidelines:
- Mention the missing parameter explicitly.
- Include the appropriate unit (mm by default).
- Avoid asking for parameters that are already available.
- Avoid asking for optional parameters unless necessary for a requested feature.
- Ask only for information needed to complete the design.
"""

from __future__ import annotations

from typing import List, Dict, Any, Optional

from .schemas import ComponentType
from .parameter_registry import get_component_definition, is_supported_component, resolve_component_type
from .feature_requirements import get_feature_parameter_requirements, check_feature_parameter_presence


def _ensure_component_type(ct: Any) -> ComponentType:
    """Ensure component_type is a ComponentType enum, not a string.

    Pydantic v2 with use_enum_values=True stores enums as strings,
    so this helper converts string values back to ComponentType enums.
    """
    if isinstance(ct, str):
        return resolve_component_type(ct) or ComponentType.BOX
    return ct


def generate_clarification_questions(
    component_type: ComponentType,
    present_parameters: Dict[str, Any],
    missing_parameters: List[str],
    existing_features: List[Dict[str, Any]] = None,
    component_id: Optional[str] = None,
) -> List[str]:
    """Generate component-specific clarification questions for missing parameters.

    Args:
        component_type: The identified component type.
        present_parameters: Dict of parameter_name -> value for parameters already provided.
        missing_parameters: List of missing parameter names.
        existing_features: List of feature dicts already defined (for feature-level questions).

    Returns:
        List of clarification questions as strings.
    """
    questions: List[str] = []

    # Get component definition
    comp_def = get_component_definition(component_type)

    # Separate required vs optional missing
    required_missing = [
        p for p in missing_parameters
        if comp_def is not None and comp_def.is_required(p)
        or (comp_def is None and p in _get_required_for_type(component_type))
    ]
    optional_missing = [
        p for p in missing_parameters
        if comp_def is not None and not comp_def.is_required(p)
        or (comp_def is None and p not in _get_required_for_type(component_type))
    ]

    # Generate questions for required missing parameters
    for param in required_missing:
        question = _generate_required_parameter_question(component_type, param, present_parameters)
        if question:
            questions.append(question)

    # Generate questions for optional missing parameters only if features need them
    if existing_features:
        for param in optional_missing:
            for feature in existing_features:
                feature_type = feature.get("feature_type", "")
                req_params = get_feature_parameter_requirements(feature_type)
                if param in req_params["required"]:
                    question = _generate_feature_parameter_question(
                        feature_type, param, present_parameters
                    )
                    if question and question not in questions:
                        questions.append(question)

    # If no features and optional params missing, add general optional questions
    if not existing_features and optional_missing:
        for param in optional_missing[:2]:  # Limit to first 2 optional params
            question = _generate_optional_parameter_question(component_type, param)
            if question and question not in questions:
                questions.append(question)

    return questions


def _get_required_for_type(component_type: ComponentType) -> List[str]:
    """Get required parameters for a component type from the registry."""
    comp_def = get_component_definition(component_type)
    if comp_def:
        return comp_def.required_parameters
    return []


def _generate_required_parameter_question(
    component_type: ComponentType, param: str, present_params: Dict[str, Any]
) -> str:
    """Generate a question for a required missing parameter."""
    component_type = _ensure_component_type(component_type)
    unit = _get_parameter_unit(component_type, param)

    # Component-specific question templates
    templates = {
        ComponentType.BOX: {
            "length": "What should the length be? ({unit})",
            "width": "What should the width be? ({unit})",
            "height": "What should the height be? ({unit})",
        },
        ComponentType.CYLINDER: {
            "diameter": "What should the diameter be? ({unit})",
            "height": "What should the height be? ({unit})",
        },
        ComponentType.HOLLOW_CYLINDER: {
            "outer_diameter": "What should the outer diameter be? ({unit})",
            "inner_diameter": "What should the inner diameter be? ({unit})",
            "height": "What should the height be? ({unit})",
        },
        ComponentType.CONE: {
            "base_diameter": "What should the base diameter be? ({unit})",
            "height": "What should the height be? ({unit})",
            "top_diameter": "What should the top diameter be? ({unit})",
        },
        ComponentType.SPHERE: {
            "diameter": "What should the diameter be? ({unit})",
        },
        ComponentType.RECTANGULAR_PLATE: {
            "length": "What should the length be? ({unit})",
            "width": "What should the width be? ({unit})",
            "thickness": "What should the thickness be? ({unit})",
        },
        ComponentType.SHAFT: {
            "diameter": "What should the diameter be? ({unit})",
            "length": "What should the length be? ({unit})",
        },
        ComponentType.DISC: {
            "diameter": "What should the diameter be? ({unit})",
            "thickness": "What should the thickness be? ({unit})",
        },
    }

    # Use parameter name with spaces for the question (replace underscores with spaces)
    param_display = param.replace("_", " ")
    comp_type_str = component_type.value
    # Templates already use ComponentType enum keys, so just look up directly
    param_templates = templates.get(component_type, {})
    # Also try direct lookup by value string
    direct_templates = templates.get(comp_type_str, {}) if hasattr(component_type, 'value') else {}
    template = direct_templates.get(param, templates.get(component_type, {}).get(param, "What should the {param} be? ({unit})"))

    return template.format(param=param_display, unit=unit)


def _generate_feature_parameter_question(
    feature_type: str, param: str, present_params: Dict[str, Any]
) -> str:
    """Generate a question for a missing feature parameter."""
    unit = "mm"

    templates = {
        "hole": {
            "hole_diameter": "What should the hole diameter be? ({unit})",
            "hole_position": "What is the hole position? ({unit})",
            "hole_depth": "What should the hole depth be? ({unit})",
        },
        "slot": {
            "slot_length": "What should the slot length be? ({unit})",
            "slot_width": "What should the slot width be? ({unit})",
            "slot_position": "What is the slot position? ({unit})",
            "slot_depth": "What should the slot depth be? ({unit})",
        },
        "fillet": {
            "fillet_radius": "What should the fillet radius be? ({unit})",
        },
        "chamfer": {
            "chamfer_size": "What should the chamfer size be? ({unit})",
        },
        "pattern": {
            "hole_diameter": "What should the hole diameter be? ({unit})",
            "hole_count": "How many holes should there be?",
            "pattern_arrangement": "What is the hole pattern arrangement?",
            "pattern_spacing_or_radius": "What should the pattern spacing or radius be? ({unit})",
            "pattern_position_or_reference": "What is the pattern position or reference?",
        },
    }

    feature_templates = templates.get(feature_type, {})
    template = feature_templates.get(param, "What should the {param} be? ({unit})")

    return template.format(param=param.title(), unit=unit)


def _generate_optional_parameter_question(
    component_type: ComponentType, param: str
) -> str:
    """Generate a general optional parameter question."""
    component_type = _ensure_component_type(component_type)
    unit = "mm"
    return "Would you like to add a {param}? ({unit}).".format(param=param.title(), unit=unit)


def _get_parameter_unit(component_type: ComponentType, param: str) -> str:
    """Get the unit for a parameter of a component type.

    Defaults to mm for all engineering parameters.
    """
    # Normalize component_type in case it's a string (Pydantic v2 behavior)
    component_type = _ensure_component_type(component_type)
    # All parameters in this system use mm as the standard unit
    return "mm"