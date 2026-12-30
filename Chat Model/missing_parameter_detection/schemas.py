"""
Pydantic schemas for the missing parameter detection module.

Defines the input and output models for the detection pipeline, including
the DetectionResult, DetectionStatus, and related models.

All models use deterministic Python logic — no LLM calls.
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional, Any
from pydantic import BaseModel, Field

from parameter_extraction.schemas import ComponentType as PEComponentType

# Use the existing ComponentType from parameter_extraction,
# but create a local alias for consistency with this module's namespace
ComponentType = PEComponentType


class DetectionStatus(str, Enum):
    """Status of the missing parameter detection result."""
    COMPLETE = "complete"       # All required parameters present
    INCOMPLETE = "incomplete"   # One or more required parameters missing
    REQUIRES_CLARIFICATION = "requires_clarification"  # Ambiguous or conflicting info
    UNSUPPORTED = "unsupported" # Component type not supported


class Severity(str, Enum):
    """Severity level for errors and warnings."""
    ERROR = "error"
    WARNING = "warning"
    INFO = "info"


class ErrorCode(str, Enum):
    """Error codes for missing parameter detection."""
    MISSING_REQUIRED_PARAMETER = "MISSING_REQUIRED_PARAMETER"
    UNSUPPORTED_COMPONENT_TYPE = "UNSUPPORTED_COMPONENT_TYPE"
    AMBIGUOUS_DESCRIPTION = "AMBIGUOUS_DESCRIPTION"
    CONFLICTING_PARAMETERS = "CONFLICTING_PARAMETERS"


class ValidationError(BaseModel):
    """A validation error found during parameter detection."""
    error_code: ErrorCode = Field(..., description="The error code.")
    parameter: str = Field(..., description="The parameter involved.")
    message: str = Field(..., description="Human-readable error message.")
    suggested_action: str = Field(
        ..., description="Suggested action to resolve the error."
    )


class ValidationWarning(BaseModel):
    """A warning generated during parameter detection."""
    warning_code: str = Field(..., description="The warning code.")
    parameter: Optional[str] = Field(
        None, description="The parameter involved, if any."
    )
    message: str = Field(..., description="Human-readable warning message.")
    suggested_action: str = Field(
        ..., description="Suggested action to resolve the warning."
    )


class DetectionResult(BaseModel):
    """Result of missing parameter detection."""

    component_type: ComponentType = Field(
        ..., description="Identified mechanical component type."
    )
    detection_status: DetectionStatus = Field(
        ..., description="Status: complete, incomplete, requires_clarification, or unsupported."
    )
    cad_ready: bool = Field(
        ..., description="Whether the component is ready for CAD generation."
    )
    present_parameters: List[str] = Field(
        default_factory=list,
        description="Parameter names that are present and valid."
    )
    missing_parameters: List[str] = Field(
        default_factory=list,
        description="Required parameter names that are missing or invalid."
    )
    optional_parameters: List[str] = Field(
        default_factory=list,
        description="Optional parameter names that were provided (if any)."
    )
    clarification_questions: List[str] = Field(
        default_factory=list,
        description="Targeted questions for user clarification."
    )
    feature_gaps: List[Dict[str, object]] = Field(
        default_factory=list,
        description="Incomplete feature definitions detected."
    )
    errors: List[ValidationError] = Field(
        default_factory=list,
        description="Validation errors found during detection."
    )
    warnings: List[ValidationWarning] = Field(
        default_factory=list,
        description="Warnings generated during detection."
    )
    summary: str = Field(
        ..., description="Human-readable summary of the detection result."
    )
    component_id: Optional[str] = Field(
        None, description="Component identifier for traceability."
    )
    stage_reached: str = Field(
        "detection", description="Last validation stage completed."
    )

    model_config = {"use_enum_values": True}

    def is_complete(self) -> bool:
        """Check if detection status is COMPLETE."""
        return self.detection_status == DetectionStatus.COMPLETE

    def is_incomplete(self) -> bool:
        """Check if detection status is INCOMPLETE."""
        return self.detection_status == DetectionStatus.INCOMPLETE

    def requires_clarification(self) -> bool:
        """Check if detection status requires clarification."""
        return self.detection_status == DetectionStatus.REQUIRES_CLARIFICATION

    def is_unsupported(self) -> bool:
        """Check if component type is unsupported."""
        return self.detection_status == DetectionStatus.UNSUPPORTED


class DetectionInput(BaseModel):
    """Input to the missing parameter detection module."""

    component_type: ComponentType = Field(
        ..., description="Identified mechanical component type from extraction."
    )
    extracted_parameters: Dict[str, object] = Field(
        ..., description="Parameters extracted from the LLM output, keyed by name."
    )
    existing_json: Optional[Dict[str, Any]] = Field(
        None,
        description="Existing StandardComponentJSON as dict if this is a modification/clarification follow-up."
    )
    existing_features: Optional[List[Dict[str, Any]]] = Field(
        default_factory=list,
        description="Existing feature definitions from a previous JSON generation."
    )
    component_id: Optional[str] = Field(
        None, description="Component identifier for traceability across clarifications."
    )

    model_config = {"use_enum_values": True}

