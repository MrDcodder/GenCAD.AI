"""
Main missing parameter detection algorithm.

The detector orchestrates the full pipeline:
1. Component type identification
2. Required/optional parameter resolution from registry
3. Comparison of extracted vs required parameters
4. Feature-level parameter detection
5. CAD readiness determination
6. Clarification question generation
7. Conversational context support

All logic is deterministic Python — no LLM calls.
"""

from __future__ import annotations

from typing import Dict, List, Any, Optional

from .schemas import (
    DetectionResult,
    DetectionStatus,
    DetectionInput,
    ValidationError,
    ValidationWarning,
    ComponentType,
    Severity,
    ErrorCode,
)
from .parameter_registry import (
    COMPONENT_REGISTRY,
    get_component_definition,
    get_required_parameters,
    get_optional_parameters,
    get_feature_parameters,
    is_supported_component,
    resolve_component_type,
    list_supported_components,
)
from .feature_requirements import (
    check_feature_parameter_presence,
    get_feature_parameter_requirements,
    is_feature_parameter_required,
    is_feature_parameter_optional,
)
from .clarification import (
    generate_clarification_questions,
    _generate_required_parameter_question,
    _generate_feature_parameter_question,
    _generate_optional_parameter_question,
)


def detect_missing_parameters(
    input_data: DetectionInput,
) -> DetectionResult:
    """Run the complete missing parameter detection pipeline.

    Args:
        input_data: DetectionInput containing component type and extracted parameters.

    Returns:
        DetectionResult with complete information about parameter status.
    """
    component_type = input_data.component_type
    extracted_params = input_data.extracted_parameters
    existing_json = input_data.existing_json
    existing_features = input_data.existing_features or []
    component_id = input_data.component_id

    # ------------------------------------------------------------------
    # Step 1: Identify component and retrieve requirements
    # ------------------------------------------------------------------
    comp_def = get_component_definition(component_type)

    if comp_def is None:
        # Unknown component type
        return DetectionResult(
            component_type=component_type,
            detection_status=DetectionStatus.UNSUPPORTED,
            cad_ready=False,
            present_parameters=[],
            missing_parameters=[],
            optional_parameters=[],
            clarification_questions=[
                "Please specify a supported mechanical component type "
                f"(e.g., {', '.join(_list_supported_names())})."
            ],
            errors=[
                ValidationError(
                    error_code=ErrorCode.UNSUPPORTED_COMPONENT_TYPE,
                    parameter="component_type",
                    message=f"Component type '{component_type.value}' is not supported.",
                    suggested_action="Provide a request for a supported mechanical component.",
                )
            ],
            warnings=[],
            summary=f"Component type '{component_type.value}' is not supported by the current registry.",
            component_id=component_id,
            stage_reached="component_identification",
        )

    # ------------------------------------------------------------------
    # Step 2: Separate present and missing required parameters
    # ------------------------------------------------------------------
    required_params = get_required_parameters(component_type)
    optional_params = get_optional_parameters(component_type)

    present_parameters: List[str] = []
    missing_parameters: List[str] = []
    optional_parameters: List[str] = []

    # Check each required parameter
    for param in required_params:
        if _is_parameter_provided(extracted_params, param):
            present_parameters.append(param)
        else:
            missing_parameters.append(param)

    # Check each optional parameter
    for param in optional_params:
        if _is_parameter_provided(extracted_params, param):
            optional_parameters.append(param)

    # ------------------------------------------------------------------
    # Step 3: Detect incomplete feature definitions
    # ------------------------------------------------------------------
    feature_gaps = _detect_feature_gaps(
        component_type, extracted_params, existing_features
    )

    # Add feature-related missing parameters to the main missing list
    for gap in feature_gaps:
        for missing_param in gap.get("missing", []):
            if missing_param not in missing_parameters:
                missing_parameters.append(missing_param)

    # ------------------------------------------------------------------
    # Step 4: Determine CAD readiness
    # ------------------------------------------------------------------
    cad_ready, detection_status = _determine_cad_readiness(
        component_type,
        present_parameters,
        missing_parameters,
        optional_parameters,
        comp_def,
    )

    # ------------------------------------------------------------------
    # Step 5: Generate clarification questions
    # ------------------------------------------------------------------
    clarification_questions = generate_clarification_questions(
        component_type,
        {p: _get_param_value(extracted_params, p) for p in present_parameters},
        missing_parameters,
        existing_features,
        component_id,
    )

    # ------------------------------------------------------------------
    # Step 6: Build errors and warnings
    # ------------------------------------------------------------------
    errors, warnings = _build_errors_and_warnings(
        component_type,
        present_parameters,
        missing_parameters,
        optional_parameters,
        comp_def,
        feature_gaps,
    )

    # ------------------------------------------------------------------
    # Step 7: Build summary
    # ------------------------------------------------------------------
    summary = _build_summary(
        component_type,
        detection_status,
        missing_parameters,
        present_parameters,
        len(errors),
        len(warnings),
    )

    return DetectionResult(
        component_type=component_type,
        detection_status=detection_status,
        cad_ready=cad_ready,
        present_parameters=present_parameters,
        missing_parameters=missing_parameters,
        optional_parameters=optional_parameters,
        clarification_questions=clarification_questions,
        feature_gaps=feature_gaps,
        errors=errors,
        warnings=warnings,
        summary=summary,
        component_id=component_id,
        stage_reached="full_detection",
    )


def _is_parameter_provided(extracted_params: Dict[str, object], param_name: str) -> bool:
    """Check if a parameter is provided with a usable value.

    A parameter is considered provided if:
    - It exists in the extracted params dict
    - Its value is not None
    - Its value is not an empty string
    - Its value is not NaN
    - Its value is not a boolean used as a dimension
    """
    if param_name not in extracted_params:
        return False

    value = extracted_params[param_name]

    if value is None:
        return False

    if isinstance(value, bool):
        # Booleans should not be treated as dimensions
        return False

    if isinstance(value, str):
        if value.strip() == "":
            return False
        # A string value is considered provided (even if it needs unit conversion)
        return True

    if isinstance(value, (int, float)):
        # Check for NaN
        if value != value:  # NaN check
            return False
        # Zero is technically provided (will be caught by validation later)
        return True

    # Any other type - consider provided if truthy
    return bool(value)


def _get_param_value(extracted_params: Dict[str, object], param_name: str) -> Any:
    """Get the raw value of a parameter from extracted params."""
    if param_name not in extracted_params:
        return None
    return extracted_params[param_name]


def _detect_feature_gaps(
    component_type: ComponentType,
    extracted_params: Dict[str, object],
    existing_features: List[Dict[str, Any]],
) -> List[Dict[str, object]]:
    """Detect incomplete feature definitions in the extracted parameters.

    Returns a list of feature gap dicts, each containing:
    - feature_type: type of feature
    - present: list of present parameter names
    - missing: list of missing parameter names
    - optional: list of optional parameter names that were provided
    """
    feature_gaps: List[Dict[str, object]] = []

    # If no existing features, check if there are features in extracted params
    if not existing_features:
        # Look for feature-related parameters
        # e.g., parameters with "hole_", "slot_", "fillet_", "chamfer_" prefixes
        for param_name in extracted_params:
            lower = param_name.lower()
            if lower.startswith("hole_"):
                # This is a hole feature parameter
                feature_gaps.append({
                    "feature_type": "hole",
                    "present": _get_feature_present_params(param_name, extracted_params),
                    "missing": _get_feature_missing_hole_params(param_name, extracted_params),
                    "optional": [],
                })
            elif lower.startswith("slot_"):
                feature_gaps.append({
                    "feature_type": "slot",
                    "present": _get_feature_present_params(param_name, extracted_params),
                    "missing": _get_feature_missing_slot_params(param_name, extracted_params),
                    "optional": [],
                })
            elif lower.startswith("fillet_"):
                feature_gaps.append({
                    "feature_type": "fillet",
                    "present": _get_feature_present_params(param_name, extracted_params),
                    "missing": _get_feature_missing_fillet_params(param_name, extracted_params),
                    "optional": [],
                })
            elif lower.startswith("chamfer_"):
                feature_gaps.append({
                    "feature_type": "chamfer",
                    "present": _get_feature_present_params(param_name, extracted_params),
                    "missing": _get_feature_missing_chamfer_params(param_name, extracted_params),
                    "optional": [],
                })

    # If we have existing features, check each one for completeness
    if existing_features:
        for feature in existing_features:
            feature_type = feature.get("feature_type", "")
            feature_params = feature.get("parameters", {})

            if feature_type == "hole":
                gap = _check_hole_feature_completeness(feature_params, extracted_params)
                if gap["missing"]:
                    feature_gaps.append(gap)
            elif feature_type == "slot":
                gap = _check_slot_feature_completeness(feature_params, extracted_params)
                if gap["missing"]:
                    feature_gaps.append(gap)
            elif feature_type == "fillet":
                gap = _check_fillet_feature_completeness(feature_params, extracted_params)
                if gap["missing"]:
                    feature_gaps.append(gap)
            elif feature_type == "chamfer":
                gap = _check_chamfer_feature_completeness(feature_params, extracted_params)
                if gap["missing"]:
                    feature_gaps.append(gap)
            elif feature_type == "pattern":
                gap = _check_pattern_feature_completeness(feature_params, extracted_params)
                if gap["missing"]:
                    feature_gaps.append(gap)

    return feature_gaps


def _get_feature_present_params(feature_key: str, extracted_params: Dict[str, object]) -> List[str]:
    """Get the present feature-related parameter names."""
    # Find all params that start with the feature key prefix
    prefix = feature_key + "_"
    present = []
    for param_name in extracted_params:
        if param_name.lower().startswith(prefix.lower()):
            if _is_parameter_provided(extracted_params, param_name):
                present.append(param_name)
    return present


def _get_missing_feature_params(
    feature_type: str,
    extracted_params: Dict[str, object],
    required_list: List[str],
) -> List[str]:
    """Get missing required feature parameters."""
    missing = []
    for param in required_list:
        if not _is_parameter_provided(extracted_params, param):
            missing.append(param)
    return missing


# --- Specific feature check helpers ---

def _check_hole_feature_completeness(
    feature_params: Dict[str, object],
    extracted_params: Dict[str, object],
) -> Dict[str, object]:
    """Check completeness of a hole feature definition."""
    required = ["hole_diameter", "hole_position"]
    optional = ["hole_depth"]

    present: List[str] = []
    missing: List[str] = []

    for param in required:
        if param in feature_params and feature_params[param] is not None:
            val = feature_params[param]
            if isinstance(val, bool):
                missing.append(param)
            elif isinstance(val, str) and val.strip() == "":
                missing.append(param)
            else:
                present.append(param)
        elif param in extracted_params and extracted_params[param] is not None:
            val = extracted_params[param]
            if isinstance(val, bool):
                missing.append(param)
            elif isinstance(val, str) and val.strip() == "":
                missing.append(param)
            else:
                present.append(param)
        else:
            missing.append(param)

    for param in optional:
        if param in feature_params and feature_params[param] is not None:
            val = feature_params[param]
            if not isinstance(val, bool) and not (isinstance(val, str) and val.strip() == ""):
                pass  # optional param present, don't add to missing
        elif param in extracted_params and extracted_params[param] is not None:
            val = extracted_params[param]
            if not isinstance(val, bool) and not (isinstance(val, str) and val.strip() == ""):
                pass  # optional param present in extracted, don't add to missing

    return {
        "feature_type": "hole",
        "present": present,
        "missing": missing,
        "optional": [p for p in optional if p not in missing],
    }


def _check_slot_feature_completeness(
    feature_params: Dict[str, object],
    extracted_params: Dict[str, object],
) -> Dict[str, object]:
    """Check completeness of a slot feature definition."""
    required = ["slot_length", "slot_width", "slot_position"]
    optional = ["slot_depth"]

    present: List[str] = []
    missing: List[str] = []

    for param in required:
        if _is_in_feature_params(param, feature_params) or _is_in_extracted_params(param, extracted_params):
            present.append(param)
        else:
            missing.append(param)

    for param in optional:
        if _is_in_feature_params(param, feature_params) or _is_in_extracted_params(param, extracted_params):
            present.append(param)

    return {
        "feature_type": "slot",
        "present": present,
        "missing": missing,
        "optional": [p for p in optional if p not in present],
    }


def _check_fillet_feature_completeness(
    feature_params: Dict[str, object],
    extracted_params: Dict[str, object],
) -> Dict[str, object]:
    """Check completeness of a fillet feature definition."""
    required = ["fillet_radius"]

    present: List[str] = []
    missing: List[str] = []

    param = required[0]
    if _is_in_feature_params(param, feature_params) or _is_in_extracted_params(param, extracted_params):
        present.append(param)
    else:
        missing.append(param)

    return {
        "feature_type": "fillet",
        "present": present,
        "missing": missing,
        "optional": [],
    }


def _check_chamfer_feature_completeness(
    feature_params: Dict[str, object],
    extracted_params: Dict[str, object],
) -> Dict[str, object]:
    """Check completeness of a chamfer feature definition."""
    required = ["chamfer_size"]

    present: List[str] = []
    missing: List[str] = []

    param = required[0]
    if _is_in_feature_params(param, feature_params) or _is_in_extracted_params(param, extracted_params):
        present.append(param)
    else:
        missing.append(param)

    return {
        "feature_type": "chamfer",
        "present": present,
        "missing": missing,
        "optional": [],
    }


def _check_pattern_feature_completeness(
    feature_params: Dict[str, object],
    extracted_params: Dict[str, object],
) -> Dict[str, object]:
    """Check completeness of a hole pattern feature definition."""
    required = [
        "hole_diameter",
        "hole_count",
        "pattern_arrangement",
        "pattern_spacing_or_radius",
        "pattern_position_or_reference",
    ]

    present: List[str] = []
    missing: List[str] = []

    for param in required:
        if _is_in_feature_params(param, feature_params) or _is_in_extracted_params(param, extracted_params):
            present.append(param)
        else:
            missing.append(param)

    return {
        "feature_type": "pattern",
        "present": present,
        "missing": missing,
        "optional": [],
    }


def _is_in_feature_params(param_name: str, feature_params: Dict[str, object]) -> bool:
    """Check if a parameter is in the feature params dict with a usable value."""
    if param_name not in feature_params:
        return False
    val = feature_params[param_name]
    if val is None:
        return False
    if isinstance(val, bool):
        return False
    if isinstance(val, str) and val.strip() == "":
        return False
    return True


def _is_in_extracted_params(param_name: str, extracted_params: Dict[str, object]) -> bool:
    """Check if a parameter is in extracted params with a usable value."""
    if param_name not in extracted_params:
        return False
    return _is_parameter_provided(extracted_params, param_name)


def _determine_cad_readiness(
    component_type: ComponentType,
    present_parameters: List[str],
    missing_parameters: List[str],
    optional_parameters: List[str],
    comp_def: Any,
) -> tuple:
    """Determine CAD readiness status and detection status.

    Returns (cad_ready: bool, detection_status: DetectionStatus).
    """
    # If component is unsupported, not ready
    if comp_def is None:
        return False, DetectionStatus.UNSUPPORTED

    # If required parameters are missing, incomplete
    if missing_parameters:
        # Check if we need clarification vs just missing params
        # REQUIRE_CLARIFICATION if there are ambiguities or conflicting info
        # For now: INCOMPLETE if required params missing
        if len(missing_parameters) == 1 and not _has_ambiguous_context(
            component_type, present_parameters, missing_parameters
        ):
            # Single missing param - could be clarification, but default to INCOMPLETE
            # and let the system ask a clarification question
            return False, DetectionStatus.INCOMPLETE
        else:
            return False, DetectionStatus.INCOMPLETE

    # All required parameters present
    return True, DetectionStatus.COMPLETE


def _has_ambiguous_context(
    component_type: ComponentType,
    present_parameters: List[str],
    missing_parameters: List[str],
) -> bool:
    """Check if there's ambiguous or conflicting context that requires clarification.

    Returns True if the situation needs user clarification rather than just
    filling in a missing parameter.
    """
    # Check for common ambiguity patterns
    # e.g., both diameter and radius provided, or contradictory values

    # Check if parameter names suggest ambiguity (both base and top diameters, etc.)
    all_present = set(present_parameters)

    # If both outer and inner diameter are present for non-hollow components, that's fine
    # If only one of required pair is present, that's incomplete not ambiguous

    # Check for known ambiguous patterns
    # Both base_diameter and top_diameter provided for cone (could be frustum - that's OK)
    # But if neither is provided, that's incomplete

    # If we have exactly one required param missing and all others present,
    # it's a simple clarification case
    if len(missing_parameters) == 1:
        missing = missing_parameters[0]
        # If the missing param is commonly ambiguous (e.g., hole depth vs through-all),
        # return True
        ambiguous_patterns = ["depth", "position", "radius", "diameter"]
        for pattern in ambiguous_patterns:
            if pattern in missing.lower():
                # But only if it's the only missing param
                return True

    return False


def _build_errors_and_warnings(
    component_type: ComponentType,
    present_parameters: List[str],
    missing_parameters: List[str],
    optional_parameters: List[str],
    comp_def: Any,
    feature_gaps: List[Dict[str, object]],
) -> tuple:
    """Build validation errors and warnings from the detection results."""
    from .schemas import ErrorCode, ValidationError, ValidationWarning

    errors: List[ValidationError] = []
    warnings: List[ValidationWarning] = []

    # Error: missing required parameters
    for param in missing_parameters:
        errors.append(
            ValidationError(
                error_code=ErrorCode.MISSING_REQUIRED_PARAMETER,
                parameter=param,
                message=f"Required parameter '{param}' is missing.",
                suggested_action=f"Provide the {param} value.",
            )
        )

    # Error: unsupported component already handled above

    # Warnings for optional parameters that might be needed
    for param in optional_parameters:
        warnings.append(
            ValidationWarning(
                warning_code="OPTIONAL_PARAMETER_PROVIDED",
                parameter=param,
                message=f"Optional parameter '{param}' was provided.",
                suggested_action=None,
            )
        )

    # Warnings from feature gaps
    for gap in feature_gaps:
        feature_type = gap.get("feature_type", "")
        missing = gap.get("missing", [])
        for missing_param in missing:
            warnings.append(
                ValidationWarning(
                    warning_code="MISSING_FEATURE_PARAMETER",
                    parameter=missing_param,
                    message=f"Missing feature parameter '{missing_param}' for {feature_type}.",
                    suggested_action=f"Provide the {missing_param} for the {feature_type} feature.",
                )
            )

    return errors, warnings


def _build_summary(
    component_type: Any,
    detection_status: DetectionStatus,
    missing_parameters: List[str],
    present_parameters: List[str],
    error_count: int,
    warning_count: int,
) -> str:
    """Build a human-readable summary of the detection result."""
    # component_type may be a string (Pydantic v2 with use_enum_values=True)
    # or a ComponentType enum - handle both cases
    if isinstance(component_type, str):
        comp_name = component_type
    else:
        comp_name = component_type.value if hasattr(component_type, "value") else str(component_type)

    if detection_status == DetectionStatus.COMPLETE:
        return f"All required parameters are available for the {comp_name}."
    elif detection_status == DetectionStatus.INCOMPLETE:
        missing_str = ", ".join(missing_parameters) if missing_parameters else "required parameters"
        present_str = ", ".join(present_parameters) if present_parameters else "no parameters"
        return f"The {comp_name} definition is missing required parameters: {missing_str}. " f"Present parameters: {present_str}."
    elif detection_status == DetectionStatus.UNSUPPORTED:
        return f"Component type '{comp_name}' is not supported by the current registry."
    else:  # REQUIRES_CLARIFICATION
        return f"The {comp_name} definition has ambiguous or conflicting information that requires clarification."


def _list_supported_names() -> List[str]:
    """List supported component type names for user guidance."""
    from .parameter_registry import list_supported_components
    comps = list_supported_components()
    return [c.value for c in comps]


def update_with_clarification(
    current_result: DetectionResult,
    clarified_parameter: str,
    clarified_value: object,
) -> DetectionResult:
    """Update a detection result with a clarified parameter value.

    This supports conversational parameter completion by associating a user
    response with the previously identified missing parameter.

    Args:
        current_result: The previous DetectionResult (INCOMPLETE status).
        clarified_parameter: The parameter name that was clarified.
        clarified_value: The value provided by the user.

    Returns:
        Updated DetectionResult with the clarified parameter included.
    """
    # Start from the present_parameters and add the clarified one
    updated_present = list(current_result.present_parameters)

    # Add the clarified parameter if it's not already present
    if clarified_parameter not in updated_present:
        if _is_parameter_provided({"clarified": clarified_value}, "clarified"):
            updated_present.append(clarified_parameter)

    # Re-run detection with updated parameters
    # We need to construct a new input from the current result
    from .schemas import DetectionInput
    from .parameter_registry import resolve_component_type

    # Build updated parameters dict: preserve present params, add the clarified one
    # For the simplified update, we just track which parameters are present
    updated_params: Dict[str, object] = {}
    for p in current_result.present_parameters:
        updated_params[p] = None  # Value will be filled in later if needed
    if clarified_parameter not in updated_params:
        updated_params[clarified_parameter] = clarified_value

    # For now, return an updated result with the clarified parameter added
    # In a full implementation, we'd merge with the existing extraction output
    updated_missing = [
        p for p in current_result.missing_parameters
        if p != clarified_parameter
    ]

    # Generate new clarification questions
    # (simplified - in full implementation would re-run the full detector)
    new_questions = _generate_clarification_questions_from_missing(
        current_result.component_type,
        updated_present,
        updated_missing,
        current_result.feature_gaps,
    )


    # Handle component_type being a string (Pydantic v2) or enum
    comp_name = current_result.component_type
    if not isinstance(comp_name, str) and hasattr(comp_name, "value"):
        comp_name = comp_name.value

    summary=(
        f"All required parameters are available for the {comp_name}."
        if not updated_missing
        else f"The {comp_name} definition is missing required parameters: {', '.join(updated_missing)}."
    )

    return DetectionResult(
        component_type=current_result.component_type,
        detection_status=(
            DetectionStatus.COMPLETE
            if not updated_missing
            else DetectionStatus.INCOMPLETE
        ),
        cad_ready=not bool(updated_missing),
        present_parameters=updated_present,
        missing_parameters=updated_missing,
        optional_parameters=current_result.optional_parameters,
        clarification_questions=new_questions,
        feature_gaps=current_result.feature_gaps,
        errors=current_result.errors,
        warnings=current_result.warnings,
        summary=summary,
        component_id=current_result.component_id,
        stage_reached="clarification_follow-up",
    )


def _generate_clarification_questions_from_missing(
    component_type: ComponentType,
    present: List[str],
    missing: List[str],
    feature_gaps: List[Dict[str, object]],
) -> List[str]:
    """Generate clarification questions from missing parameter lists."""
    from .clarification import generate_clarification_questions

    # Create a minimal input for the clarification generator
    from .schemas import DetectionInput
    from .parameter_registry import get_component_definition

    comp_def = get_component_definition(component_type)
    optional_params = comp_def.optional_parameters if comp_def else []

    # Build present_params dict from present list (simplified)
    present_params = {p: None for p in present}  # values would come from extraction

    input_data = DetectionInput(
        component_type=component_type,
        extracted_parameters=present_params,
        existing_features=feature_gaps,
        component_id=None,
    )

    questions = generate_clarification_questions(
        component_type=component_type,
        present_parameters=present_params,
        missing_parameters=missing,
        existing_features=feature_gaps,
    )

    return questions