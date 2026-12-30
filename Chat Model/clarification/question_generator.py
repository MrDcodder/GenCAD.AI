"""
Clarification Question Generator

Generates component-specific clarification questions based on:
- Component type from the parameter registry
- Missing parameters identified by the detection module
- Priority ordering (component-defining dims first, then features)
- Existing design context and already-provided parameters
"""

from __future__ import annotations

from typing import List, Dict, Any, Optional

from .schemas import (
    ClarificationQuestion,
    ClarificationStatus,
    ComponentType,
    DetectionResult,
    ResolvedParameter,
    ErrorCode,
)


# Priority mapping: component-defining dimensions first, then features
QUESTION_PRIORITY = {
    # Component-defining dimensions (priority 1)
    "length": 1,
    "width": 1,
    "height": 1,
    "diameter": 1,
    "thickness": 1,

    # Feature-defining dimensions (priority 2)
    "hole_diameter": 2,
    "slot_width": 2,
    "slot_length": 2,
    "fillet_radius": 2,
    "chamfer_size": 2,
    "inner_diameter": 2,
    "outer_diameter": 2,
    "base_diameter": 2,
    "top_diameter": 2,

    # Feature positioning (priority 3)
    "hole_position": 3,
    "slot_position": 3,
    "pattern_position_or_reference": 3,
    "pattern_spacing_or_radius": 3,

    # Optional design details (priority 4)
    "fillet_radius": 4,
    "chamfer_distance": 4,
    "hole_count": 4,
    "pattern_arrangement": 4,
}


def get_question_priority(param: str) -> int:
    """Get the priority for a parameter question."""
    return QUESTION_PRIORITY.get(param, 5)


def generate_questions_from_detection(
    component_type: ComponentType,
    detected_result: DetectionResult,
    existing_features: List[Dict[str, Any]] = None,
    resolved_params: List[ResolvedParameter] = None,
) -> List[ClarificationQuestion]:
    """Generate clarification questions based on detection result.

    Args:
        component_type: The mechanical component type.
        detected_result: Result from missing parameter detection.
        existing_features: Existing feature definitions (for feature-level questions).
        resolved_params: Parameters already resolved in conversation.

    Returns:
        List of ClarificationQuestion objects, ordered by priority.
    """
    if resolved_params is None:
        resolved_params = []

    resolved_names = {rp.parameter for rp in resolved_params}

    # Get component definition for required parameters
    from missing_parameter_detection.parameter_registry import (
        get_component_definition,
    )
    comp_def = get_component_definition(component_type)

    # Separate required vs optional missing parameters
    missing = detected_result.missing_parameters

    required_missing = []
    optional_missing = []

    if comp_def:
        for p in missing:
            if comp_def.is_required(p):
                required_missing.append(p)
            else:
                optional_missing.append(p)
    else:
        # Fallback: treat all as required
        required_missing = missing
        optional_missing = []

    questions: List[ClarificationQuestion] = []

    # 1. Generate questions for required missing parameters (priority 1-2)
    for param in required_missing:
        if param in resolved_names:
            continue  # Already provided

        priority = get_question_priority(param)
        question_text = _generate_question_text(
            component_type, param, detected_result, existing_features
        )

        if question_text:
            question = ClarificationQuestion(
                parameter=param,
                question=question_text,
                unit=_get_expected_unit(component_type, param),
                priority=priority,
                depends_on=_get_dependencies(param, comp_def),
            )
            questions.append(question)

    # 2. Generate questions for optional parameters if features need them
    if existing_features:
        for param in optional_missing:
            if param in resolved_names:
                continue

            priority = get_question_priority(param)
            # Check if this param is required for any existing feature
            feature_needs_param = False
            for feature in existing_features:
                feature_type = feature.get("feature_type", "")
                from .feature_requirements import (
                    get_feature_parameter_requirements
                )
                req_params = get_feature_parameter_requirements(feature_type)
                if param in req_params["required"]:
                    feature_needs_param = True
                    break

            if feature_needs_param or _should_ask_optional(param, detected_result):
                question_text = _generate_question_text(
                    component_type, param, detected_result, existing_features
                )

                if question_text:
                    question = ClarificationQuestion(
                        parameter=param,
                        question=question_text,
                        unit=_get_expected_unit(component_type, param),
                        priority=priority,
                        depends_on=_get_dependencies(param, comp_def),
                    )
                    # Only add if not already in questions
                    if question not in questions:
                        questions.append(question)

    # 3. If no features and optional params missing, add general optional questions
    if not existing_features and optional_missing:
        # Limit to first 2 optional params to avoid unnecessary questions
        for param in optional_missing[:2]:
            if param in resolved_names:
                continue

            priority = get_question_priority(param)
            question_text = _generate_optional_question(
                component_type, param, detected_result
            )

            if question_text:
                question = ClarificationQuestion(
                    parameter=param,
                    question=question_text,
                    unit=_get_expected_unit(component_type, param),
                    priority=priority,
                    depends_on=_get_dependencies(param, comp_def),
                )
                questions.append(question)

    # Sort by priority (lower number = asked first)
    questions.sort(key=lambda q: q.priority)

    return questions


def _generate_question_text(
    component_type: ComponentType,
    param: str,
    detected_result: DetectionResult,
    existing_features: List[Dict[str, Any]] = None,
) -> str:
    """Generate the natural-language question text for a parameter."""

    # Use the existing clarification question generator from missing_parameter_detection
    from missing_parameter_detection.clarification import generate_clarification_questions

    present_params = _get_present_parameters(
        detected_result, existing_features
    )

    questions = generate_clarification_questions(
        component_type=component_type,
        present_parameters=present_params,
        missing_parameters=[param],
        existing_features=existing_features,
    )

    if questions:
        return questions[0]  # Return the first (most relevant) question

    # Fallback template generation
    param_display = param.replace("_", " ")
    return f"What should the {param_display} be? (mm)"


def _get_present_parameters(
    detected_result: DetectionResult,
    existing_features: List[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Get dict of present parameters from detection result."""
    present: Dict[str, Any] = {}

    # Add parameters from detection result
    # Note: In a full implementation, we'd have the values, not just names
    # For now, use empty dict - the clarification module tracks presence separately
    for name in detected_result.present_parameters:
        present[name] = None  # Placeholder - value tracked separately

    return present


def _get_expected_unit(component_type: ComponentType, param: str) -> str:
    """Get the expected unit for a parameter."""
    # All engineering parameters default to mm
    # Could be enhanced with per-parameter unit knowledge
    return "mm"


def _get_dependencies(
    param: str, comp_def: Any = None
) -> Optional[List[str]]:
    """Get parameter dependencies (what must be resolved first)."""
    # Define known dependencies
    dep_map = {
        "hole_depth": ["hole_diameter", "hole_position"],
        "slot_depth": ["slot_width", "slot_position"],
        "pattern_position_or_reference": [
            "hole_diameter",
            "hole_count",
        ],
        "top_diameter": ["base_diameter"],
    }

    dependencies = dep_map.get(param, [])
    if dependencies:
        return dependencies
    return None


def _should_ask_optional(
    param: str,
    detected_result: DetectionResult,
) -> bool:
    """Determine if an optional parameter should be asked about."""
    # Ask about optional params if they're needed for features
    # that are already partially defined
    if detected_result.feature_gaps:
        for gap in detected_result.feature_gaps:
            feature_type = gap.get("feature_type", "")
            from .feature_requirements import (
                get_feature_parameter_requirements
            )
            req_params = get_feature_parameter_requirements(feature_type)
            if param in req_params.get("optional", []):
                return True
    return False


def _generate_optional_question(
    component_type: ComponentType,
    param: str,
    detected_result: DetectionResult,
) -> str:
    """Generate a question for an optional parameter."""
    param_display = param.replace("_", " ")
    return f"Would you like to add a {param_display}? (mm)"