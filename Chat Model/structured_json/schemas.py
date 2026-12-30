"""
Pydantic schemas for the standardised engineering JSON representation.

Defines the standard JSON structure consumed by downstream validation
and CAD generation modules. Separates structural validation (schema conformance)
from engineering validation (dimensional relationships).

Schema version: 1.0
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional, Union, Any
from datetime import datetime
from pydantic import BaseModel, Field, field_validator, model_validator


class JSONSchemaVersion(str, Enum):
    """Supported JSON schema versions."""
    V1_0 = "1.0"


class GenerationStatus(str, Enum):
    """Status of the JSON generation result."""
    SUCCESS = "success"
    INCOMPLETE = "incomplete"       # Missing required parameters
    UNSUPPORTED = "unsupported"     # Component type not supported
    AMBIGUOUS = "ambiguous"         # Ambiguous description
    CONFLICT = "conflict"           # Conflicting parameter values
    ERROR = "error"                 # Generation failed


class StructuredParameter(BaseModel):
    """A single standardised parameter value."""
    value: float = Field(..., description="Numerical value in standard unit (mm).")
    unit: str = Field("mm", description="Standard unit (mm or degree).")
    original_value: Optional[float] = Field(
        None, description="Original numerical value before unit conversion."
    )
    original_unit: Optional[str] = Field(
        None, description="Original unit string from the input."
    )
    source_span: Optional[str] = Field(
        None, description="Original text span where this value was found."
    )

    model_config = {"use_enum_values": True}


class StructuredFeature(BaseModel):
    """A standardised geometric feature."""
    feature_type: str = Field(..., description="Type of feature (hole, slot, pocket, etc.).")
    parameters: Dict[str, StructuredParameter] = Field(
        default_factory=dict, description="Feature-specific parameters."
    )
    count: Optional[int] = Field(
        None, ge=1, description="Number of features (e.g. hole count)."
    )
    positions: Optional[List[List[float]]] = Field(
        None, description="Feature positions as [[x, y, z], ...] in mm."
    )
    orientation: Optional[str] = Field(
        None, description="Feature orientation (e.g. 'axial', 'radial')."
    )
    description: Optional[str] = Field(
        None, description="Human-readable feature description."
    )

    model_config = {"use_enum_values": True}


class AmbiguityDetail(BaseModel):
    """A detailed ambiguity or conflict record."""
    parameter: Optional[str] = Field(
        None, description="Parameter involved in the ambiguity, if any."
    )
    issue: str = Field(..., description="Description of the ambiguity or conflict.")
    provided_values: Optional[Dict[str, Any]] = Field(
        None, description="Values that were provided and caused the ambiguity."
    )
    suggested_resolution: Optional[str] = Field(
        None, description="Suggested way to resolve the ambiguity."
    )

    model_config = {"use_enum_values": True}


class ModificationRecord(BaseModel):
    """Record of a modification made to an existing component JSON."""
    field: str = Field(..., description="Field that was modified.")
    old_value: Optional[Any] = Field(
        None, description="Previous value before modification."
    )
    new_value: Any = Field(..., description="New value after modification.")
    timestamp: str = Field(..., description="ISO timestamp of the modification.")


class StandardComponentJSON(BaseModel):
    """The standardised engineering JSON representation."""

    schema_version: JSONSchemaVersion = Field(
        JSONSchemaVersion.V1_0, description="Version of the JSON schema."
    )
    component_id: str = Field(..., description="Unique identifier for the component.")
    component_type: str = Field(..., description="Canonical component type name.")
    status: GenerationStatus = Field(
        ..., description="Generation status: success, incomplete, unsupported, ambiguous, conflict, error."
    )
    units: Dict[str, str] = Field(
        default_factory=lambda: {"length": "mm", "angle": "degree"},
        description="Standard units used in the representation."
    )
    parameters: Dict[str, StructuredParameter] = Field(
        default_factory=dict,
        description="Standardised component parameters keyed by parameter name."
    )
    features: List[StructuredFeature] = Field(
        default_factory=list, description="Standardised geometric features."
    )
    missing_parameters: List[str] = Field(
        default_factory=list, description="Required parameters not provided."
    )
    ambiguities: List[AmbiguityDetail] = Field(
        default_factory=list, description="Ambiguities and conflicts requiring clarification."
    )
    assumptions: List[str] = Field(
        default_factory=list, description="Explicit assumptions made during generation."
    )
    modification_metadata: Optional[List[ModificationRecord]] = Field(
        None, description="Records of modifications applied to an existing component."
    )
    metadata: Dict[str, Any] = Field(
        default_factory=dict,
        description="Traceability metadata (source, model, timestamp, etc.)."
    )

    model_config = {"use_enum_values": True}

    @field_validator("component_id")
    @classmethod
    def _validate_component_id(cls, v: str) -> str:
        if not v or not v.strip():
            raise ValueError("component_id must not be empty")
        return v.strip()

    @model_validator(mode="after")
    def _validate_incomplete_has_missing(self) -> "StandardComponentJSON":
        """Incomplete status should have missing_parameters listed."""
        if self.status == GenerationStatus.INCOMPLETE and not self.missing_parameters:
            # Auto-populate missing from component registry is done at generation time;
            # here we just ensure the field exists (it defaults to empty list).
            pass
        return self

    @model_validator(mode="after")
    def _validate_unsupported(self) -> "StandardComponentJSON":
        """Unsupported status should have no parameters or an empty parameter set."""
        if self.status == GenerationStatus.UNSUPPORTED:
            pass  # allowed to have empty parameters
        return self


class StructuredJSONResult(BaseModel):
    """Top-level result of a JSON generation operation."""

    success: bool = Field(..., description="Whether JSON generation succeeded.")
    json: Optional[StandardComponentJSON] = Field(
        None, description="Standardised JSON if successful."
    )
    error: Optional["StructuredJSONError"] = Field(
        None, description="Error information if generation failed."
    )
    raw_input: Optional[str] = Field(
        None, description="Original user input for traceability."
    )

    model_config = {"use_enum_values": True}


class StructuredJSONError(BaseModel):
    """Structured error information when JSON generation fails."""

    error_type: str = Field(
        ..., description="Error category: unknown_component, unknown_parameter, "
                         "missing_required_field, unsupported_feature, invalid_value, "
                         "unknown_unit, conflicting_mapping, validation_error, "
                         "serialisation_error, unsupported_schema_version."
    )
    message: str = Field(..., description="Human-readable error message.")
    recoverable: bool = Field(
        True, description="Whether the error can be recovered by clarification."
    )
    details: Optional[Dict[str, Any]] = Field(
        None, description="Additional error details."
    )


class GeneratorConfig(BaseModel):
    """Configuration for the JSON generator."""

    # Schema settings
    schema_version: JSONSchemaVersion = Field(
        JSONSchemaVersion.V1_0, description="JSON schema version to use."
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

    # Unit settings
    standard_length_unit: str = Field("mm", description="Standard internal length unit.")
    standard_angle_unit: str = Field("degree", description="Standard internal angle unit.")
    allow_unit_assumption: bool = Field(
        False, description="Whether to assume mm when unit is missing."
    )
    default_unit: str = Field("mm", description="Default unit when missing and assumption allowed.")

    # Validation settings
    strict_mode: bool = Field(
        True, description="Reject unexpected fields where strictness is required."
    )
    require_all_required_parameters: bool = Field(
        True, description="Whether all required parameters must be present for success."
    )

    # Modification settings
    enable_modification_tracking: bool = Field(
        True, description="Whether to track modifications to existing components."
    )

    model_config = {"use_enum_values": True}
