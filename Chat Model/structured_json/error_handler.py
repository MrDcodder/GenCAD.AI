"""
Error handling module for the structured JSON generator.

Provides structured error creation and safe fallback behaviour.
"""

from __future__ import annotations

from typing import Optional, Dict, Any

from .schemas import StructuredJSONError


def make_error(
    error_type: str,
    message: str,
    recoverable: bool = True,
    details: Optional[Dict[str, Any]] = None,
) -> StructuredJSONError:
    """Create a StructuredJSONError."""
    return StructuredJSONError(
        error_type=error_type,
        message=message,
        recoverable=recoverable,
        details=details or {},
    )


def unknown_component_error(
    component_type: str,
    recoverable: bool = False,
) -> StructuredJSONError:
    """Error for an unknown/unsupported component type."""
    return make_error(
        error_type="unknown_component",
        message=f"Component type '{component_type}' is not supported.",
        recoverable=recoverable,
        details={"component_type": component_type},
    )


def unknown_parameter_error(
    parameter_name: str,
    component_type: str,
    recoverable: bool = True,
) -> StructuredJSONError:
    """Error for an unknown parameter name for a component."""
    return make_error(
        error_type="unknown_parameter",
        message=f"Parameter '{parameter_name}' is not recognised for component '{component_type}'.",
        recoverable=recoverable,
        details={"parameter": parameter_name, "component_type": component_type},
    )


def missing_required_field_error(
    field_name: str,
    recoverable: bool = True,
) -> StructuredJSONError:
    """Error for a missing required field."""
    return make_error(
        error_type="missing_required_field",
        message=f"Required field '{field_name}' is missing.",
        recoverable=recoverable,
        details={"field": field_name},
    )


def invalid_value_error(
    field_name: str,
    value: Any,
    reason: str,
    recoverable: bool = True,
) -> StructuredJSONError:
    """Error for an invalid numerical value."""
    return make_error(
        error_type="invalid_value",
        message=f"Invalid value for '{field_name}': {value}. {reason}",
        recoverable=recoverable,
        details={"field": field_name, "value": str(value), "reason": reason},
    )


def unknown_unit_error(
    unit_str: str,
    recoverable: bool = True,
) -> StructuredJSONError:
    """Error for an unknown unit."""
    return make_error(
        error_type="unknown_unit",
        message=f"Unknown unit: '{unit_str}'.",
        recoverable=recoverable,
        details={"unit": unit_str},
    )


def conflicting_mapping_error(
    field_name: str,
    value1: Any,
    value2: Any,
    recoverable: bool = False,
) -> StructuredJSONError:
    """Error for conflicting parameter mappings."""
    return make_error(
        error_type="conflicting_mapping",
        message=f"Conflicting values for '{field_name}': {value1} vs {value2}.",
        recoverable=recoverable,
        details={"field": field_name, "value1": str(value1), "value2": str(value2)},
    )


def validation_error(
    message: str,
    details: Optional[Dict[str, Any]] = None,
    recoverable: bool = True,
) -> StructuredJSONError:
    """Error for Pydantic validation failures."""
    return make_error(
        error_type="validation_error",
        message=message,
        recoverable=recoverable,
        details=details or {},
    )


def serialisation_error(
    message: str,
    recoverable: bool = False,
) -> StructuredJSONError:
    """Error for JSON serialisation failures."""
    return make_error(
        error_type="serialisation_error",
        message=message,
        recoverable=recoverable,
    )


def unsupported_schema_version_error(
    version: str,
    recoverable: bool = False,
) -> StructuredJSONError:
    """Error for an unsupported schema version."""
    return make_error(
        error_type="unsupported_schema_version",
        message=f"Schema version '{version}' is not supported.",
        recoverable=recoverable,
        details={"schema_version": version},
    )
