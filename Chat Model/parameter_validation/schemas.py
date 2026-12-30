"""
Pydantic schemas for the parameter validation module.

Defines the validation result schema, error/warning structures, and
configuration models. Separates validation logic from data representation.
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field, field_validator, model_validator


class ValidationStatus(str, Enum):
    """Validation result status."""
    VALID = "VALID"
    INVALID = "INVALID"
    INCOMPLETE = "INCOMPLETE"
    REQUIRES_CLARIFICATION = "REQUIRES_CLARIFICATION"
    UNSUPPORTED = "UNSUPPORTED"


class CADReadiness(str, Enum):
    """CAD generation readiness decision."""
    READY = "READY"
    NOT_READY = "NOT_READY"


class Severity(str, Enum):
    """Error/warning severity level."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ErrorCode(str, Enum):
    """Configurable error codes for validation failures."""
    # Structural errors
    MALFORMED_JSON = "MALFORMED_JSON"
    MISSING_REQUIRED_FIELD = "MISSING_REQUIRED_FIELD"
    INVALID_DATA_TYPE = "INVALID_DATA_TYPE"
    UNSUPPORTED_SCHEMA_VERSION = "UNSUPPORTED_SCHEMA_VERSION"

    # Parameter errors
    NEGATIVE_DIMENSION = "NEGATIVE_DIMENSION"
    ZERO_DIMENSION = "ZERO_DIMENSION"
    INVALID_NUMERICAL_VALUE = "INVALID_NUMERICAL_VALUE"
    UNKNOWN_UNIT = "UNKNOWN_UNIT"
    BOOLEAN_AS_DIMENSION = "BOOLEAN_AS_DIMENSION"
    NAN_VALUE = "NAN_VALUE"
    INFINITE_VALUE = "INFINITE_VALUE"

    # Engineering errors
    INVALID_GEOMETRIC_RELATION = "INVALID_GEOMETRIC_RELATION"
    HOLE_LARGER_THAN_COMPONENT = "HOLE_LARGER_THAN_COMPONENT"
    POCKET_DEPTH_INCOMPATIBLE = "POCKET_DEPTH_INCOMPATIBLE"
    INVALID_FEATURE_POSITION = "INVALID_FEATURE_POSITION"
    INCONSISTENT_SECTION_DIMENSIONS = "INCONSISTENT_SECTION_DIMENSIONS"

    # Completeness errors
    MISSING_DIMENSION = "MISSING_DIMENSION"
    MISSING_FEATURE_POSITION = "MISSING_FEATURE_POSITION"
    MISSING_REQUIRED_FEATURE_PROPERTY = "MISSING_REQUIRED_FEATURE_PROPERTY"

    # Unsupported configurations
    UNSUPPORTED_COMPONENT_TYPE = "UNSUPPORTED_COMPONENT_TYPE"
    UNSUPPORTED_FEATURE_TYPE = "UNSUPPORTED_FEATURE_TYPE"
    UNSUPPORTED_OPERATION_COMBINATION = "UNSUPPORTED_OPERATION_COMBINATION"


class ValidationError(BaseModel):
    """A single validation error."""
    error_code: ErrorCode = Field(..., description="Configurable error code.")
    parameter: Optional[str] = Field(
        None, description="Parameter or feature reference involved."
    )
    message: str = Field(..., description="Human-readable explanation.")
    severity: Severity = Field(Severity.ERROR, description="Error severity.")
    suggested_action: Optional[str] = Field(
        None, description="Suggested action to resolve the error."
    )
    provided_value: Optional[Any] = Field(
        None, description="The value that caused the error, if applicable."
    )
    expected_value: Optional[Any] = Field(
        None, description="The expected value or range, if applicable."
    )

    model_config = {"use_enum_values": True}


class ValidationWarning(BaseModel):
    """A single validation warning (non-blocking)."""
    warning_code: str = Field(..., description="Warning code.")
    parameter: Optional[str] = Field(
        None, description="Parameter or feature reference involved."
    )
    message: str = Field(..., description="Human-readable explanation.")
    severity: Severity = Field(Severity.WARNING, description="Warning severity.")
    suggested_action: Optional[str] = Field(
        None, description="Suggested action, if any."
    )

    model_config = {"use_enum_values": True}


class ValidationResult(BaseModel):
    """Top-level validation result."""

    validation_status: ValidationStatus = Field(
        ..., description="Overall validation status."
    )
    cad_readiness: CADReadiness = Field(
        ..., description="Whether the component is ready for CAD generation."
    )
    component_type: str = Field(
        ..., description="The component type being validated."
    )
    errors: List[ValidationError] = Field(
        default_factory=list, description="List of validation errors."
    )
    warnings: List[ValidationWarning] = Field(
        default_factory=list, description="List of validation warnings."
    )
    missing_parameters: List[str] = Field(
        default_factory=list, description="Required parameters not provided."
    )
    failed_constraints: List[str] = Field(
        default_factory=list, description="List of failed engineering constraints."
    )
    validation_summary: str = Field(
        ..., description="Human-readable summary of validation outcome."
    )
    component_id: Optional[str] = Field(
        None, description="Component identifier for traceability."
    )
    stage_reached: Optional[str] = Field(
        None, description="Last validation stage completed before failure."
    )

    model_config = {"use_enum_values": True}

    @model_validator(mode="after")
    def _validate_consistency(self) -> "ValidationResult":
        """Ensure consistency between status, readiness, and errors."""
        if self.validation_status == ValidationStatus.VALID:
            if self.cad_readiness != CADReadiness.READY:
                raise ValueError("VALID status requires CADReadiness.READY")
            if self.errors:
                raise ValueError("VALID status cannot have errors")
        if self.validation_status == ValidationStatus.INVALID:
            if self.cad_readiness != CADReadiness.NOT_READY:
                raise ValueError("INVALID status requires CADReadiness.NOT_READY")
        if self.validation_status == ValidationStatus.INCOMPLETE:
            if self.cad_readiness != CADReadiness.NOT_READY:
                raise ValueError("INCOMPLETE status requires CADReadiness.NOT_READY")
        return self


class ValidationConfig(BaseModel):
    """Configuration for the parameter validator."""

    # Stage settings
    enable_structural_validation: bool = Field(
        True, description="Enable Stage A: JSON structural validation."
    )
    enable_parameter_validation: bool = Field(
        True, description="Enable Stage B: Parameter-level validation."
    )
    enable_engineering_validation: bool = Field(
        True, description="Enable Stage C: Engineering constraint validation."
    )
    enable_feature_validation: bool = Field(
        True, description="Enable Stage D: Feature-level validation."
    )
    enable_readiness_check: bool = Field(
        True, description="Enable Stage E: CAD readiness decision."
    )

    # Thresholds
    min_wall_thickness_mm: float = Field(
        0.5, ge=0.0, description="Minimum acceptable wall thickness in mm."
    )
    min_feature_size_mm: float = Field(
        0.1, ge=0.0, description="Minimum acceptable feature size in mm."
    )
    max_dimension_mm: float = Field(
        10000.0, ge=0.0, description="Maximum acceptable dimension in mm."
    )
    boundary_clearance_mm: float = Field(
        1.0, ge=0.0, description="Minimum clearance from component boundary in mm."
    )

    # Unit settings
    standard_length_unit: str = Field("mm", description="Standard internal length unit.")
    standard_angle_unit: str = Field("degree", description="Standard internal angle unit.")
    allow_warnings_without_rejection: bool = Field(
        True, description="Whether warnings alone should prevent CAD readiness."
    )
    strict_mode: bool = Field(
        True, description="Reject unexpected fields where strictness is required."
    )
    require_all_required_parameters: bool = Field(
        True, description="Whether all required parameters must be present for success."
    )

    # Component settings
    supported_components: List[str] = Field(
        default_factory=lambda: [
            "box", "cylinder", "hollow_cylinder", "cone", "sphere",
            "rectangular_plate", "shaft", "disc", "prism",
            "plate_with_holes", "cylinder_with_holes", "shaft_with_steps",
            "block_with_pockets", "mounting_plate", "simple_mounting_bracket",
        ],
        description="List of supported component type names.",
    )

    model_config = {"use_enum_values": True}
