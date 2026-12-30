"""
Stage A: JSON Structural Validation.

Validates the structural conformance of the StandardComponentJSON using
Pydantic models. Checks required top-level fields, component type, schema
version, parameter structure, numerical data types, unit definitions,
feature structures, component status, and missing parameter lists.

Pure deterministic validation — no LLM calls.
"""

from __future__ import annotations

import math
from typing import Optional, List, Any

from pydantic import BaseModel

from structured_json.schemas import StandardComponentJSON
from .schemas import (
    ValidationError,
    ValidationWarning,
    ErrorCode,
    Severity,
)
from .error_handler import (
    malformed_json_error,
    missing_required_field_error,
    invalid_data_type_error,
    unsupported_schema_version_error,
    boolean_as_dimension_error,
    invalid_numerical_value_error,
    unknown_unit_error,
)


class StructuralValidator:
    """Validates the structural integrity of a StandardComponentJSON."""

    # Known length units that the unit normaliser recognises
    KNOWN_LENGTH_UNITS = {"mm", "cm", "m", "inch", "inches", "in"}
    KNOWN_ANGLE_UNITS = {"degree", "deg", "°"}

    def __init__(self, strict_mode: bool = True):
        self.strict_mode = strict_mode

    def validate(
        self,
        json_obj: StandardComponentJSON,
    ) -> tuple[List[ValidationError], List[ValidationWarning]]:
        """Run structural validation on a StandardComponentJSON.

        Returns (errors, warnings).
        """
        errors: List[ValidationError] = []
        warnings: List[ValidationWarning] = []

        # 1. Schema version check
        if json_obj.schema_version != "1.0":
            errors.append(
                unsupported_schema_version_error(str(json_obj.schema_version))
            )

        # 2. Component ID check
        if not json_obj.component_id or not json_obj.component_id.strip():
            errors.append(
                missing_required_field_error("component_id")
            )

        # 3. Component type check
        if not json_obj.component_type or not json_obj.component_type.strip():
            errors.append(
                missing_required_field_error("component_type")
            )

        # 4. Units check
        if not json_obj.units:
            errors.append(
                missing_required_field_error("units")
            )
        else:
            length_unit = json_obj.units.get("length", "")
            angle_unit = json_obj.units.get("angle", "")
            if length_unit and length_unit.lower() not in self.KNOWN_LENGTH_UNITS:
                errors.append(
                    unknown_unit_error(length_unit)
                )
            if angle_unit and angle_unit.lower() not in self.KNOWN_ANGLE_UNITS:
                errors.append(
                    unknown_unit_error(angle_unit)
                )

        # 5. Parameters check — each must be a valid StructuredParameter
        for pname, pval in (json_obj.parameters or {}).items():
            param_errors = self._validate_parameter(pname, pval)
            errors.extend(param_errors)

        # 6. Features check
        for feature in (json_obj.features or []):
            feature_errors = self._validate_feature(feature)
            errors.extend(feature_errors)

        # 7. Missing parameters list check
        if json_obj.missing_parameters is None:
            errors.append(
                missing_required_field_error("missing_parameters")
            )

        # 8. Ambiguities list check
        if json_obj.ambiguities is None:
            errors.append(
                missing_required_field_error("ambiguities")
            )

        # 9. Status check — if there are ambiguities, status should reflect it
        if json_obj.ambiguities and json_obj.status not in ("ambiguous", "conflict"):
            warnings.append(
                ValidationWarning(
                    warning_code="STATUS_AMBIGUITY_MISMATCH",
                    parameter=None,
                    message=(
                        f"Status is '{json_obj.status.value}' but ambiguities are present. "
                        "Consider updating status to 'ambiguous' or 'conflict'."
                    ),
                    severity=Severity.INFO,
                    suggested_action="Review and update the component status.",
                )
            )

        return errors, warnings

    # ------------------------------------------------------------------
    # Internal parameter validation
    # ------------------------------------------------------------------
    def _validate_parameter(
        self,
        name: str,
        value: Any,
    ) -> List[ValidationError]:
        """Validate a single parameter value."""
        errors: List[ValidationError] = []

        # Convert Pydantic model to dict if needed
        if isinstance(value, BaseModel):
            value = value.model_dump()

        # Must be a dict
        if not isinstance(value, dict):
            errors.append(
                invalid_data_type_error(
                    parameter=name,
                    provided_value=value,
                    expected_type="object with 'value' and 'unit' fields",
                )
            )
            return errors

        # Check for boolean values used as dimensions
        val = value.get("value")
        if isinstance(val, bool):
            errors.append(
                boolean_as_dimension_error(parameter=name, value=val)
            )
            return errors

        # Check numerical value
        if val is None:
            errors.append(
                missing_required_field_error(f"parameters.{name}.value")
            )
        elif not isinstance(val, (int, float)):
            errors.append(
                invalid_data_type_error(
                    parameter=name,
                    provided_value=val,
                    expected_type="number",
                )
            )
        else:
            # Check for NaN and infinite
            if isinstance(val, float):
                if math.isnan(val):
                    errors.append(
                        invalid_numerical_value_error(
                            parameter=name,
                            value=val,
                            reason="NaN (not a number)",
                        )
                    )
                if math.isinf(val):
                    errors.append(
                        invalid_numerical_value_error(
                            parameter=name,
                            value=val,
                            reason="infinite value",
                        )
                    )

        # Check unit
        unit = value.get("unit", "")
        if unit and unit.lower() not in self.KNOWN_LENGTH_UNITS:
            errors.append(
                unknown_unit_error(unit)
            )

        return errors

    def _validate_feature(
        self,
        feature: Any,
    ) -> List[ValidationError]:
        """Validate a single feature."""
        errors: List[ValidationError] = []

        # Convert Pydantic model to dict if needed
        if isinstance(feature, BaseModel):
            feature = feature.model_dump()

        if not isinstance(feature, dict):
            errors.append(
                invalid_data_type_error(
                    parameter="features",
                    provided_value=feature,
                    expected_type="object with 'feature_type' field",
                )
            )
            return errors

        feature_type = feature.get("feature_type", "")
        if not feature_type:
            errors.append(
                missing_required_field_error("features[].feature_type")
            )

        # Validate feature parameters
        feat_params = feature.get("parameters", {})
        if not isinstance(feat_params, dict):
            errors.append(
                invalid_data_type_error(
                    parameter="features[].parameters",
                    provided_value=feat_params,
                    expected_type="object",
                )
            )
        else:
            for pname, pval in feat_params.items():
                param_errors = self._validate_parameter(f"features[].parameters.{pname}", pval)
                errors.extend(param_errors)

        return errors
