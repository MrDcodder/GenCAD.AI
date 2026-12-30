"""
Stage B: Parameter-Level Validation.

Checks individual parameter values for:
- Negative dimensions
- Zero dimensions
- NaN and infinite values
- Boolean values used as dimensions
- Invalid numerical types
- Unsupported units

Pure deterministic validation — no LLM calls.
"""

from __future__ import annotations

import math
from typing import List, Any

from pydantic import BaseModel

from structured_json.schemas import StandardComponentJSON
from .schemas import ValidationError, ValidationWarning, Severity
from .error_handler import (
    negative_dimension_error,
    zero_dimension_error,
    invalid_numerical_value_error,
    boolean_as_dimension_error,
    unknown_unit_error,
    large_dimension_warning,
    thin_wall_warning,
    small_feature_warning,
)


class ParameterValidator:
    """Validates individual parameter values."""

    # Length units recognised by the unit normaliser
    KNOWN_LENGTH_UNITS = {"mm", "cm", "m", "inch", "inches", "in"}
    KNOWN_ANGLE_UNITS = {"degree", "deg", "°"}

    # Parameters that represent dimensions (must be positive)
    DIMENSION_PARAMETERS = {
        "length", "width", "height", "thickness", "diameter",
        "inner_diameter", "outer_diameter", "radius", "depth",
        "hole_diameter", "leg_width", "base_dimension",
    }

    def __init__(
        self,
        min_dimension_mm: float = 0.0,
        max_dimension_mm: float = 10000.0,
        min_wall_thickness_mm: float = 0.5,
        min_feature_size_mm: float = 0.1,
    ):
        self.min_dimension_mm = min_dimension_mm
        self.max_dimension_mm = max_dimension_mm
        self.min_wall_thickness_mm = min_wall_thickness_mm
        self.min_feature_size_mm = min_feature_size_mm

    def validate(
        self,
        json_obj: StandardComponentJSON,
    ) -> tuple[List[ValidationError], List[ValidationWarning]]:
        """Run parameter-level validation.

        Returns (errors, warnings).
        """
        errors: List[ValidationError] = []
        warnings: List[ValidationWarning] = []

        for pname, pval in (json_obj.parameters or {}).items():
            param_errors, param_warnings = self._validate_single_parameter(pname, pval)
            errors.extend(param_errors)
            warnings.extend(param_warnings)

        return errors, warnings

    # ------------------------------------------------------------------
    # Internal single parameter validation
    # ------------------------------------------------------------------
    def _validate_single_parameter(
        self,
        name: str,
        value: Any,
    ) -> tuple[List[ValidationError], List[ValidationWarning]]:
        """Validate a single parameter value."""
        errors: List[ValidationError] = []
        warnings: List[ValidationWarning] = []

        # Convert Pydantic model to dict if needed
        if isinstance(value, BaseModel):
            value = value.model_dump()

        if not isinstance(value, dict):
            return errors, warnings

        val = value.get("value")
        unit = value.get("unit", "")

        # Boolean check
        if isinstance(val, bool):
            errors.append(
                boolean_as_dimension_error(parameter=name, value=val)
            )
            return errors, warnings

        # None check
        if val is None:
            return errors, warnings

        # Type check
        if not isinstance(val, (int, float)):
            return errors, warnings

        # NaN / infinite check
        if isinstance(val, float):
            if math.isnan(val):
                errors.append(
                    invalid_numerical_value_error(
                        parameter=name,
                        value=val,
                        reason="NaN (not a number)",
                    )
                )
                return errors, warnings
            if math.isinf(val):
                errors.append(
                    invalid_numerical_value_error(
                        parameter=name,
                        value=val,
                        reason="infinite value",
                    )
                )
                return errors, warnings

        # Unit check
        if unit and unit.lower() not in self.KNOWN_LENGTH_UNITS and unit.lower() not in self.KNOWN_ANGLE_UNITS:
            errors.append(
                unknown_unit_error(unit)
            )
            return errors, warnings

        # Dimension checks for known dimension parameters
        if name.lower() in self.DIMENSION_PARAMETERS:
            if val <= 0:
                if val == 0:
                    errors.append(
                        zero_dimension_error(parameter=name, value=val)
                    )
                else:
                    errors.append(
                        negative_dimension_error(parameter=name, value=val)
                    )
            elif val > self.max_dimension_mm:
                warnings.append(
                    large_dimension_warning(
                        parameter=name,
                        value=val,
                        max_dim=self.max_dimension_mm,
                    )
                )

            # Wall thickness warning
            if name.lower() in ("thickness", "wall_thickness") and val < self.min_wall_thickness_mm:
                warnings.append(
                    thin_wall_warning(
                        parameter=name,
                        thickness=val,
                        min_thickness=self.min_wall_thickness_mm,
                    )
                )

            # Small feature warning
            if val < self.min_feature_size_mm:
                warnings.append(
                    small_feature_warning(
                        parameter=name,
                        size=val,
                        min_size=self.min_feature_size_mm,
                    )
                )

        return errors, warnings
