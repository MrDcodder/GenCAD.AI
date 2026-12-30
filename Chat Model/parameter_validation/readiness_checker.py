"""
Stage E: CAD Readiness Decision.

Determines whether the component definition is sufficiently complete for
the CAD generation stage. Only VALID component definitions proceed.

Possible statuses:
- VALID
- INVALID
- INCOMPLETE
- REQUIRES_CLARIFICATION
- UNSUPPORTED
"""

from __future__ import annotations

from typing import Optional

from structured_json.schemas import StandardComponentJSON
from structured_json.component_registry import get_required_parameters
from .schemas import (
    ValidationResult,
    ValidationStatus,
    CADReadiness,
    ValidationError,
    ValidationWarning,
)
from .error_handler import make_error, make_warning


class ReadinessChecker:
    """Determines CAD readiness based on validation results."""

    def __init__(
        self,
        require_all_required_parameters: bool = True,
        allow_warnings_without_rejection: bool = True,
    ):
        self.require_all_required_parameters = require_all_required_parameters
        self.allow_warnings_without_rejection = allow_warnings_without_rejection

    def check(
        self,
        json_obj: StandardComponentJSON,
        errors: list,
        warnings: list,
        missing_parameters: list,
        failed_constraints: list,
    ) -> ValidationResult:
        """Determine the final validation status and CAD readiness.

        Returns a ValidationResult.
        """
        # Determine status based on errors and missing parameters
        # Check unsupported component type first (engineering validator sets this)
        has_unsupported_component = any(
            err.error_code == "UNSUPPORTED_COMPONENT_TYPE" for err in errors
        )
        if has_unsupported_component:
            validation_status = ValidationStatus.UNSUPPORTED
            cad_readiness = CADReadiness.NOT_READY
        elif errors:
            validation_status = ValidationStatus.INVALID
            cad_readiness = CADReadiness.NOT_READY
        elif missing_parameters:
            validation_status = ValidationStatus.INCOMPLETE
            cad_readiness = CADReadiness.NOT_READY
        elif json_obj.status in ("ambiguous", "conflict"):
            validation_status = ValidationStatus.REQUIRES_CLARIFICATION
            cad_readiness = CADReadiness.NOT_READY
        elif json_obj.status == "unsupported":
            validation_status = ValidationStatus.UNSUPPORTED
            cad_readiness = CADReadiness.NOT_READY
        else:
            validation_status = ValidationStatus.VALID
            cad_readiness = CADReadiness.READY

        # Warnings alone don't block CAD readiness (by default)
        if warnings and not self.allow_warnings_without_rejection:
            if validation_status == ValidationStatus.VALID:
                validation_status = ValidationStatus.INVALID
                cad_readiness = CADReadiness.NOT_READY

        # Build validation summary
        summary = self._build_summary(
            validation_status, cad_readiness, errors, warnings, missing_parameters
        )

        return ValidationResult(
            validation_status=validation_status,
            cad_readiness=cad_readiness,
            component_type=json_obj.component_type,
            errors=errors,
            warnings=warnings,
            missing_parameters=missing_parameters,
            failed_constraints=failed_constraints,
            validation_summary=summary,
            component_id=json_obj.component_id,
            stage_reached="readiness_check",
        )

    def check_missing_parameters(
        self,
        json_obj: StandardComponentJSON,
    ) -> list:
        """Determine missing required parameters based on component registry."""
        component_type = json_obj.component_type
        required = get_required_parameters(component_type)
        provided = set((json_obj.parameters or {}).keys())

        missing = [p for p in required if p not in provided]

        # Also include parameters already flagged as missing by the JSON generator
        existing_missing = set(json_obj.missing_parameters or [])
        missing.extend(p for p in existing_missing if p not in missing)

        return missing

    def _build_summary(
        self,
        status: ValidationStatus,
        readiness: CADReadiness,
        errors: list,
        warnings: list,
        missing: list,
    ) -> str:
        """Build a human-readable validation summary."""
        if status == ValidationStatus.VALID:
            if warnings:
                return (
                    f"All structural and engineering checks passed. "
                    f"{len(warnings)} warning(s) issued. Component is CAD-ready."
                )
            return "All structural and engineering checks passed. Component is CAD-ready."
        elif status == ValidationStatus.INVALID:
            return f"{len(errors)} error(s) found. Component is not CAD-ready."
        elif status == ValidationStatus.INCOMPLETE:
            return (
                f"{len(missing)} required parameter(s) missing. "
                "Component is incomplete and not CAD-ready."
            )
        elif status == ValidationStatus.REQUIRES_CLARIFICATION:
            return "Ambiguities or conflicts detected. Clarification required before CAD generation."
        elif status == ValidationStatus.UNSUPPORTED:
            return "Component type is not supported."
        return "Unknown validation status."
