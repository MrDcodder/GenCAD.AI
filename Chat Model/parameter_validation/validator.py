"""
Main parameter validation module.

Orchestrates the full validation pipeline:

Stage A: JSON Structural Validation (Pydantic)
Stage B: Parameter-Level Validation
Stage C: Engineering Constraint Validation
Stage D: Feature-Level Validation
Stage E: CAD Readiness Decision

Pure deterministic Python — zero LLM calls.

Exposes a simple interface:

    result = parameter_validator.validate(
        component_json=generated_json
    )
"""

from __future__ import annotations

from typing import Optional, Any

from structured_json.schemas import StandardComponentJSON
from .schemas import (
    ValidationResult,
    ValidationConfig,
)
from .structural_validator import StructuralValidator
from .parameter_validator import ParameterValidator as StageBParameterValidator
from .engineering_rules import EngineeringValidator
from .feature_validator import FeatureValidator
from .readiness_checker import ReadinessChecker


class ParameterValidator:
    """Orchestrates the full parameter validation pipeline."""

    def __init__(
        self,
        config: Optional[ValidationConfig] = None,
    ):
        self.config = config or ValidationConfig()

        # Initialize stage validators
        self.structural_validator = StructuralValidator(
            strict_mode=self.config.strict_mode
        )
        self.parameter_validator = StageBParameterValidator(
            min_dimension_mm=0.0,
            max_dimension_mm=self.config.max_dimension_mm,
            min_wall_thickness_mm=self.config.min_wall_thickness_mm,
            min_feature_size_mm=self.config.min_feature_size_mm,
        )
        self.engineering_validator = EngineeringValidator()
        self.feature_validator = FeatureValidator(
            boundary_clearance_mm=self.config.boundary_clearance_mm,
            min_feature_size_mm=self.config.min_feature_size_mm,
        )
        self.readiness_checker = ReadinessChecker(
            require_all_required_parameters=self.config.require_all_required_parameters,
            allow_warnings_without_rejection=self.config.allow_warnings_without_rejection,
        )

        # Telemetry
        self._calls = 0
        self._valid_count = 0
        self._invalid_count = 0
        self._incomplete_count = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def validate(
        self,
        component_json: StandardComponentJSON,
    ) -> ValidationResult:
        """Validate a StandardComponentJSON through all stages.

        Args:
            component_json: The standardised JSON from the JSON generation module.

        Returns:
            ValidationResult with status, errors, warnings, and CAD readiness.
        """
        self._calls += 1

        # Collect all errors and warnings across stages
        all_errors: list = []
        all_warnings: list = []
        failed_constraints: list = []
        stage_reached = None

        # Stage A: JSON Structural Validation
        if self.config.enable_structural_validation:
            stage_reached = "structural_validation"
            struct_errors, struct_warnings = self.structural_validator.validate(component_json)
            all_errors.extend(struct_errors)
            all_warnings.extend(struct_warnings)

            # If structural errors exist, we can still continue to parameter validation
            # but mark that structural issues were found

        # Stage B: Parameter-Level Validation
        if self.config.enable_parameter_validation and not self._has_fatal_errors(all_errors):
            stage_reached = "parameter_validation"
            param_errors, param_warnings = self.parameter_validator.validate(component_json)
            all_errors.extend(param_errors)
            all_warnings.extend(param_warnings)

        # Stage C: Engineering Constraint Validation
        if self.config.enable_engineering_validation and not self._has_fatal_errors(all_errors):
            stage_reached = "engineering_validation"
            eng_errors, eng_warnings = self.engineering_validator.validate(component_json)
            all_errors.extend(eng_errors)
            all_warnings.extend(eng_warnings)

            # Collect failed constraint names
            for err in eng_errors:
                failed_constraints.append(err.message)

        # Stage D: Feature-Level Validation
        if self.config.enable_feature_validation and not self._has_fatal_errors(all_errors):
            stage_reached = "feature_validation"
            feat_errors, feat_warnings = self.feature_validator.validate(component_json)
            all_errors.extend(feat_errors)
            all_warnings.extend(feat_warnings)

        # Determine missing parameters
        missing_parameters = self.readiness_checker.check_missing_parameters(component_json)

        # Stage E: CAD Readiness Decision
        if self.config.enable_readiness_check:
            stage_reached = "readiness_check"
            result = self.readiness_checker.check(
                json_obj=component_json,
                errors=all_errors,
                warnings=all_warnings,
                missing_parameters=missing_parameters,
                failed_constraints=failed_constraints,
            )
        else:
            # Build a minimal result without readiness check
            result = ValidationResult(
                validation_status=self._infer_status(all_errors, missing_parameters),
                cad_readiness=self._infer_readiness(all_errors, missing_parameters),
                component_type=component_json.component_type,
                errors=all_errors,
                warnings=all_warnings,
                missing_parameters=missing_parameters,
                failed_constraints=failed_constraints,
                validation_summary="Validation completed without readiness check.",
                component_id=component_json.component_id,
                stage_reached=stage_reached,
            )

        # Update telemetry
        if result.validation_status == "VALID":
            self._valid_count += 1
        elif result.validation_status == "INVALID":
            self._invalid_count += 1
        elif result.validation_status == "INCOMPLETE":
            self._incomplete_count += 1

        return result

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _has_fatal_errors(errors: list) -> bool:
        """Check if there are errors that should stop further validation."""
        # Structural errors like MALFORMED_JSON or MISSING_REQUIRED_FIELD for
        # component_type are fatal — we can't meaningfully continue.
        for err in errors:
            if err.error_code in (
                "MALFORMED_JSON",
                "UNSUPPORTED_SCHEMA_VERSION",
                "UNSUPPORTED_COMPONENT_TYPE",
            ):
                return True
        return False

    @staticmethod
    def _infer_status(errors: list, missing: list) -> Any:
        """Infer validation status from errors and missing parameters."""
        from .schemas import ValidationStatus
        if errors:
            return ValidationStatus.INVALID
        if missing:
            return ValidationStatus.INCOMPLETE
        return ValidationStatus.VALID

    @staticmethod
    def _infer_readiness(errors: list, missing: list) -> Any:
        """Infer CAD readiness from errors and missing parameters."""
        from .schemas import CADReadiness
        if errors or missing:
            return CADReadiness.NOT_READY
        return CADReadiness.READY

    def get_stats(self) -> dict:
        """Return validation telemetry."""
        return {
            "total_calls": self._calls,
            "valid_count": self._valid_count,
            "invalid_count": self._invalid_count,
            "incomplete_count": self._incomplete_count,
        }


# ------------------------------------------------------------------
# Module-level convenience function
# ------------------------------------------------------------------
_default_validator: Optional[ParameterValidator] = None


def get_default_validator(
    config: Optional[ValidationConfig] = None,
) -> ParameterValidator:
    """Return a singleton ParameterValidator (lazy initialised)."""
    global _default_validator
    if _default_validator is None:
        _default_validator = ParameterValidator(config=config)
    return _default_validator


def validate_component_json(
    component_json: StandardComponentJSON,
    config: Optional[ValidationConfig] = None,
) -> ValidationResult:
    """Convenience wrapper around ParameterValidator.validate."""
    validator = get_default_validator(config)
    return validator.validate(component_json)
