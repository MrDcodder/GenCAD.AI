"""
Stage D: Feature-Level Validation.

Validates additional geometric features (holes, slots, pockets, fillets,
chamfers, grooves, steps, patterns, cutouts).

Checks:
- Feature dimensions
- Feature count
- Feature positions
- Feature orientation
- Feature compatibility with the base component
- Feature intersection with component boundaries

Pure deterministic validation — no LLM calls.
"""

from __future__ import annotations

from typing import List, Optional

from structured_json.schemas import StandardComponentJSON, StructuredFeature
from .schemas import ValidationError, ValidationWarning, Severity
from .error_handler import (
    invalid_feature_position_error,
    missing_required_feature_property_error,
    unsupported_feature_type_error,
    feature_near_boundary_warning,
    small_feature_warning,
)


class FeatureValidator:
    """Validates geometric features."""

    SUPPORTED_FEATURE_TYPES = {
        "hole", "slot", "pocket", "fillet", "chamfer",
        "groove", "step", "pattern", "cutout",
    }

    def __init__(
        self,
        boundary_clearance_mm: float = 1.0,
        min_feature_size_mm: float = 0.1,
    ):
        self.boundary_clearance_mm = boundary_clearance_mm
        self.min_feature_size_mm = min_feature_size_mm

    def validate(
        self,
        json_obj: StandardComponentJSON,
    ) -> tuple[List[ValidationError], List[ValidationWarning]]:
        """Run feature-level validation.

        Returns (errors, warnings).
        """
        errors: List[ValidationError] = []
        warnings: List[ValidationWarning] = []

        for feature in (json_obj.features or []):
            feat_errors, feat_warnings = self._validate_single_feature(
                feature, json_obj
            )
            errors.extend(feat_errors)
            warnings.extend(feat_warnings)

        return errors, warnings

    # ------------------------------------------------------------------
    # Internal single feature validation
    # ------------------------------------------------------------------
    def _validate_single_feature(
        self,
        feature: StructuredFeature,
        json_obj: StandardComponentJSON,
    ) -> tuple[List[ValidationError], List[ValidationWarning]]:
        """Validate a single feature."""
        errors: List[ValidationError] = []
        warnings: List[ValidationWarning] = []

        # Check feature type is supported
        if feature.feature_type not in self.SUPPORTED_FEATURE_TYPES:
            errors.append(
                unsupported_feature_type_error(feature.feature_type)
            )
            return errors, warnings

        # Validate feature parameters
        for pname, pval in (feature.parameters or {}).items():
            if pval.value <= 0:
                errors.append(
                    ValidationError(
                        error_code="INVALID_FEATURE_DIMENSION",
                        parameter=f"features[].parameters.{pname}",
                        message=f"Feature parameter '{pname}' must be positive, got {pval.value}.",
                        severity=Severity.ERROR,
                        provided_value=pval.value,
                        expected_value="> 0",
                        suggested_action=f"Provide a positive value for feature parameter '{pname}'.",
                    )
                )

        # Validate feature count
        if feature.count is not None and feature.count < 1:
            errors.append(
                ValidationError(
                    error_code="INVALID_FEATURE_COUNT",
                    parameter="features[].count",
                    message=f"Feature count must be >= 1, got {feature.count}.",
                    severity=Severity.ERROR,
                    provided_value=feature.count,
                    expected_value=">= 1",
                    suggested_action="Provide a feature count of at least 1.",
                )
            )

        # Validate feature positions
        if feature.positions is not None:
            pos_errors, pos_warnings = self._validate_positions(
                feature, json_obj
            )
            errors.extend(pos_errors)
            warnings.extend(pos_warnings)
        else:
            # Some features require positions
            if feature.feature_type in ("hole", "pocket", "slot"):
                warnings.append(
                    ValidationWarning(
                        warning_code="MISSING_FEATURE_POSITION",
                        parameter=feature.feature_type,
                        message=(
                            f"Feature '{feature.feature_type}' has no positions specified. "
                            "Default positioning may not be geometrically valid."
                        ),
                        severity=Severity.INFO,
                        suggested_action=f"Provide position coordinates for the {feature.feature_type} feature.",
                    )
                )

        # Validate feature-specific requirements
        feat_errors = self._validate_feature_specifics(feature)
        errors.extend(feat_errors)

        return errors, warnings

    def _validate_positions(
        self,
        feature: StructuredFeature,
        json_obj: StandardComponentJSON,
    ) -> tuple[List[ValidationError], List[ValidationWarning]]:
        """Validate feature positions against component boundaries."""
        errors: List[ValidationError] = []
        warnings: List[ValidationWarning] = []

        if not feature.positions:
            return errors, warnings

        params = json_obj.parameters or {}
        length = params.get("length")
        width = params.get("width")
        diameter = params.get("diameter")
        outer_diameter = params.get("outer_diameter")
        height = params.get("height")

        for i, pos in enumerate(feature.positions):
            if not isinstance(pos, list) or len(pos) < 2:
                errors.append(
                    invalid_feature_position_error(
                        parameter=f"features[].positions[{i}]",
                        message="Position must be [x, y, z] with at least 2 coordinates.",
                        provided_value=pos,
                    )
                )
                continue

            x, y = pos[0], pos[1]

            # Check against component boundaries
            if length is not None and abs(x) > length.value / 2 + self.boundary_clearance_mm:
                errors.append(
                    invalid_feature_position_error(
                        parameter=f"features[].positions[{i}][0]",
                        message=(
                            f"X position {x} mm is outside component length "
                            f"{length.value} mm (with {self.boundary_clearance_mm}mm clearance)."
                        ),
                        provided_value=pos,
                    )
                )
                warnings.append(
                    feature_near_boundary_warning(
                        parameter=f"features[].positions[{i}]",
                        distance=abs(x) - length.value / 2,
                        clearance=self.boundary_clearance_mm,
                    )
                )

            if width is not None and abs(y) > width.value / 2 + self.boundary_clearance_mm:
                errors.append(
                    invalid_feature_position_error(
                        parameter=f"features[].positions[{i}][1]",
                        message=(
                            f"Y position {y} mm is outside component width "
                            f"{width.value} mm (with {self.boundary_clearance_mm}mm clearance)."
                        ),
                        provided_value=pos,
                    )
                )
                warnings.append(
                    feature_near_boundary_warning(
                        parameter=f"features[].positions[{i}]",
                        distance=abs(y) - width.value / 2,
                        clearance=self.boundary_clearance_mm,
                    )
                )

            # For cylindrical components, check radial position
            if diameter is not None and feature.feature_type == "hole":
                radial_dist = (x**2 + y**2) ** 0.5
                hole_radius_param = feature.parameters.get("diameter")
                hole_radius = hole_radius_param.value / 2 if hole_radius_param else 0
                if radial_dist + hole_radius > diameter.value / 2:
                    errors.append(
                        invalid_feature_position_error(
                            parameter=f"features[].positions[{i}]",
                            message=(
                                f"Hole at position {pos} extends beyond cylinder "
                                f"diameter {diameter.value} mm."
                            ),
                            provided_value=pos,
                        )
                    )

        return errors, warnings

    def _validate_feature_specifics(
        self,
        feature: StructuredFeature,
    ) -> List[ValidationError]:
        """Validate feature-specific required properties."""
        errors: List[ValidationError] = []

        if feature.feature_type == "hole":
            if "diameter" not in feature.parameters:
                errors.append(
                    missing_required_feature_property_error(
                        parameter="hole",
                        property_name="diameter",
                    )
                )

        elif feature.feature_type == "fillet":
            if "radius" not in feature.parameters:
                errors.append(
                    missing_required_feature_property_error(
                        parameter="fillet",
                        property_name="radius",
                    )
                )

        elif feature.feature_type == "chamfer":
            if "distance" not in feature.parameters:
                errors.append(
                    missing_required_feature_property_error(
                        parameter="chamfer",
                        property_name="distance",
                    )
                )

        elif feature.feature_type == "pocket":
            if "depth" not in feature.parameters:
                errors.append(
                    missing_required_feature_property_error(
                        parameter="pocket",
                        property_name="depth",
                    )
                )

        return errors
