"""
Error handling module for the parameter validation module.

Provides structured error creation and safe fallback behaviour.
All errors follow the ValidationError schema with configurable error codes.
"""

from __future__ import annotations

from typing import Optional, Dict, Any

from .schemas import (
    ValidationError,
    ValidationWarning,
    ErrorCode,
    Severity,
)


# ---------------------------------------------------------------------------
# Error factory functions
# ---------------------------------------------------------------------------

def make_error(
    error_code: ErrorCode,
    message: str,
    parameter: Optional[str] = None,
    severity: Severity = Severity.ERROR,
    suggested_action: Optional[str] = None,
    provided_value: Optional[Any] = None,
    expected_value: Optional[Any] = None,
) -> ValidationError:
    """Create a ValidationError."""
    return ValidationError(
        error_code=error_code,
        parameter=parameter,
        message=message,
        severity=severity,
        suggested_action=suggested_action,
        provided_value=provided_value,
        expected_value=expected_value,
    )


def make_warning(
    warning_code: str,
    message: str,
    parameter: Optional[str] = None,
    severity: Severity = Severity.WARNING,
    suggested_action: Optional[str] = None,
) -> ValidationWarning:
    """Create a ValidationWarning."""
    return ValidationWarning(
        warning_code=warning_code,
        parameter=parameter,
        message=message,
        severity=severity,
        suggested_action=suggested_action,
    )


# ---------------------------------------------------------------------------
# Specific error constructors
# ---------------------------------------------------------------------------

def malformed_json_error(message: str = "Malformed JSON structure.") -> ValidationError:
    """Error for malformed JSON."""
    return make_error(
        error_code=ErrorCode.MALFORMED_JSON,
        message=message,
        suggested_action="Provide valid JSON matching the standard schema.",
    )


def missing_required_field_error(field_name: str) -> ValidationError:
    """Error for a missing required field."""
    return make_error(
        error_code=ErrorCode.MISSING_REQUIRED_FIELD,
        parameter=field_name,
        message=f"Required field '{field_name}' is missing.",
        suggested_action=f"Provide a value for '{field_name}'.",
    )


def invalid_data_type_error(
    parameter: str,
    provided_value: Any,
    expected_type: str,
) -> ValidationError:
    """Error for an invalid data type."""
    return make_error(
        error_code=ErrorCode.INVALID_DATA_TYPE,
        parameter=parameter,
        message=(
            f"Parameter '{parameter}' has invalid data type. "
            f"Expected {expected_type}, got {type(provided_value).__name__}."
        ),
        provided_value=provided_value,
        expected_value=expected_type,
        suggested_action=f"Provide a {expected_type} value for '{parameter}'.",
    )


def unsupported_schema_version_error(version: str) -> ValidationError:
    """Error for an unsupported schema version."""
    return make_error(
        error_code=ErrorCode.UNSUPPORTED_SCHEMA_VERSION,
        message=f"Schema version '{version}' is not supported.",
        suggested_action="Use schema version '1.0'.",
    )


def negative_dimension_error(parameter: str, value: float) -> ValidationError:
    """Error for a negative dimension."""
    return make_error(
        error_code=ErrorCode.NEGATIVE_DIMENSION,
        parameter=parameter,
        message=f"Parameter '{parameter}' must be positive, got {value}.",
        provided_value=value,
        expected_value="> 0",
        suggested_action=f"Provide a positive value for '{parameter}'.",
    )


def zero_dimension_error(parameter: str, value: float) -> ValidationError:
    """Error for a zero dimension."""
    return make_error(
        error_code=ErrorCode.ZERO_DIMENSION,
        parameter=parameter,
        message=f"Parameter '{parameter}' must be non-zero, got {value}.",
        provided_value=value,
        expected_value="!= 0",
        suggested_action=f"Provide a non-zero value for '{parameter}'.",
    )


def invalid_numerical_value_error(
    parameter: str,
    value: Any,
    reason: str,
) -> ValidationError:
    """Error for an invalid numerical value (NaN, infinite, etc.)."""
    return make_error(
        error_code=ErrorCode.INVALID_NUMERICAL_VALUE,
        parameter=parameter,
        message=f"Parameter '{parameter}' has an invalid numerical value: {reason}.",
        provided_value=value,
        suggested_action=f"Provide a valid finite number for '{parameter}'.",
    )


def boolean_as_dimension_error(parameter: str, value: Any) -> ValidationError:
    """Error for a boolean value used as a dimension."""
    return make_error(
        error_code=ErrorCode.BOOLEAN_AS_DIMENSION,
        parameter=parameter,
        message=f"Parameter '{parameter}' cannot be a boolean value ({value}).",
        provided_value=value,
        expected_value="number",
        suggested_action=f"Provide a numerical value for '{parameter}', not a boolean.",
    )


def unknown_unit_error(unit_str: str) -> ValidationError:
    """Error for an unknown unit."""
    return make_error(
        error_code=ErrorCode.UNKNOWN_UNIT,
        message=f"Unknown unit: '{unit_str}'.",
        suggested_action="Use a supported unit: mm, cm, m, inch, or degree.",
    )


def invalid_geometric_relation_error(
    parameter: str,
    message: str,
    provided_value: Optional[Any] = None,
    expected_value: Optional[Any] = None,
) -> ValidationError:
    """Error for an invalid geometric relationship between parameters."""
    return make_error(
        error_code=ErrorCode.INVALID_GEOMETRIC_RELATION,
        parameter=parameter,
        message=message,
        provided_value=provided_value,
        expected_value=expected_value,
        suggested_action="Correct the parameter values to satisfy the geometric constraint.",
    )


def hole_larger_than_component_error(
    parameter: str,
    hole_value: float,
    component_limit: float,
) -> ValidationError:
    """Error for a hole larger than the component boundary."""
    return make_error(
        error_code=ErrorCode.HOLE_LARGER_THAN_COMPONENT,
        parameter=parameter,
        message=(
            f"Hole diameter {hole_value} mm exceeds component limit "
            f"{component_limit} mm."
        ),
        provided_value=hole_value,
        expected_value=f"<= {component_limit}",
        suggested_action="Reduce the hole diameter or increase the component size.",
    )


def pocket_depth_incompatible_error(
    parameter: str,
    depth: float,
    thickness: float,
) -> ValidationError:
    """Error for a pocket depth incompatible with component thickness."""
    return make_error(
        error_code=ErrorCode.POCKET_DEPTH_INCOMPATIBLE,
        parameter=parameter,
        message=(
            f"Pocket depth {depth} mm exceeds component thickness {thickness} mm."
        ),
        provided_value=depth,
        expected_value=f"<= {thickness}",
        suggested_action="Reduce the pocket depth or increase the component thickness.",
    )


def invalid_feature_position_error(
    parameter: str,
    message: str,
    provided_value: Optional[Any] = None,
) -> ValidationError:
    """Error for an invalid feature position."""
    return make_error(
        error_code=ErrorCode.INVALID_FEATURE_POSITION,
        parameter=parameter,
        message=message,
        provided_value=provided_value,
        suggested_action="Provide valid feature positions within component boundaries.",
    )


def inconsistent_section_dimensions_error(
    parameter: str,
    message: str,
) -> ValidationError:
    """Error for inconsistent stepped shaft section dimensions."""
    return make_error(
        error_code=ErrorCode.INCONSISTENT_SECTION_DIMENSIONS,
        parameter=parameter,
        message=message,
        suggested_action="Ensure all shaft sections have valid, consistent dimensions.",
    )


def missing_dimension_error(parameter: str) -> ValidationError:
    """Error for a missing required dimension."""
    return make_error(
        error_code=ErrorCode.MISSING_DIMENSION,
        parameter=parameter,
        message=f"Required dimension '{parameter}' is missing.",
        suggested_action=f"Provide a value for '{parameter}'.",
    )


def missing_feature_position_error(parameter: str) -> ValidationError:
    """Error for a missing feature position."""
    return make_error(
        error_code=ErrorCode.MISSING_FEATURE_POSITION,
        parameter=parameter,
        message=f"Feature position for '{parameter}' is missing.",
        suggested_action=f"Provide position coordinates for the '{parameter}' feature.",
    )


def missing_required_feature_property_error(
    parameter: str,
    property_name: str,
) -> ValidationError:
    """Error for a missing required feature property."""
    return make_error(
        error_code=ErrorCode.MISSING_REQUIRED_FEATURE_PROPERTY,
        parameter=parameter,
        message=f"Required feature property '{property_name}' is missing for '{parameter}'.",
        suggested_action=f"Provide '{property_name}' for the '{parameter}' feature.",
    )


def unsupported_component_type_error(component_type: str) -> ValidationError:
    """Error for an unsupported component type."""
    return make_error(
        error_code=ErrorCode.UNSUPPORTED_COMPONENT_TYPE,
        parameter="component_type",
        message=f"Component type '{component_type}' is not supported.",
        provided_value=component_type,
        suggested_action="Use a supported component type.",
    )


def unsupported_feature_type_error(feature_type: str) -> ValidationError:
    """Error for an unsupported feature type."""
    return make_error(
        error_code=ErrorCode.UNSUPPORTED_FEATURE_TYPE,
        parameter="feature_type",
        message=f"Feature type '{feature_type}' is not supported.",
        provided_value=feature_type,
        suggested_action="Use a supported feature type.",
    )


def unsupported_operation_combination_error(
    message: str,
) -> ValidationError:
    """Error for an unsupported combination of operations."""
    return make_error(
        error_code=ErrorCode.UNSUPPORTED_OPERATION_COMBINATION,
        message=message,
        suggested_action="Modify the component definition to use supported operations.",
    )


# ---------------------------------------------------------------------------
# Warning constructors
# ---------------------------------------------------------------------------

def thin_wall_warning(parameter: str, thickness: float, min_thickness: float) -> ValidationWarning:
    """Warning for a very thin wall."""
    return make_warning(
        warning_code="THIN_WALL",
        parameter=parameter,
        message=(
            f"Wall thickness {thickness} mm is below recommended minimum "
            f"{min_thickness} mm."
        ),
        suggested_action="Consider increasing the wall thickness.",
    )


def small_feature_warning(parameter: str, size: float, min_size: float) -> ValidationWarning:
    """Warning for a very small feature dimension."""
    return make_warning(
        warning_code="SMALL_FEATURE",
        parameter=parameter,
        message=(
            f"Feature dimension {size} mm is below recommended minimum "
            f"{min_size} mm."
        ),
        suggested_action="Consider increasing the feature dimension.",
    )


def feature_near_boundary_warning(parameter: str, distance: float, clearance: float) -> ValidationWarning:
    """Warning for a feature close to a component boundary."""
    return make_warning(
        warning_code="FEATURE_NEAR_BOUNDARY",
        parameter=parameter,
        message=(
            f"Feature is {distance} mm from boundary, below recommended "
            f"clearance of {clearance} mm."
        ),
        suggested_action="Move the feature away from the boundary or increase clearance.",
    )


def large_dimension_warning(parameter: str, value: float, max_dim: float) -> ValidationWarning:
    """Warning for an extremely large dimension."""
    return make_warning(
        warning_code="LARGE_DIMENSION",
        parameter=parameter,
        message=(
            f"Dimension {value} mm is unusually large (max typical: {max_dim} mm)."
        ),
        suggested_action="Verify the dimension is correct.",
    )
