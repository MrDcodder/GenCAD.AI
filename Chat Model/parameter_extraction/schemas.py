"""
Pydantic schemas for engineering parameter extraction.

Defines the standard JSON representation consumed by downstream validation
and CAD generation modules. Separates structural validation (schema conformance)
from engineering validation (dimensional relationships).
"""

from __future__ import annotations

from enum import Enum
from typing import Dict, List, Optional, Union, Any
from pydantic import BaseModel, Field, field_validator, model_validator


class ExtractionStatus(str, Enum):
    """Extraction result status."""
    COMPLETE = "complete"       # All required parameters present
    INCOMPLETE = "incomplete"   # Missing required parameters
    UNSUPPORTED = "unsupported" # Component type not supported
    AMBIGUOUS = "ambiguous"     # Ambiguous description
    CONFLICT = "conflict"       # Conflicting parameter values
    ERROR = "error"             # Extraction failed


class ComponentType(str, Enum):
    """Supported mechanical component types."""
    BOX = "box"
    CYLINDER = "cylinder"
    HOLLOW_CYLINDER = "hollow_cylinder"
    CONE = "cone"
    SPHERE = "sphere"
    RECTANGULAR_PLATE = "rectangular_plate"
    SHAFT = "shaft"
    DISC = "disc"
    PRISM = "prism"
    PLATE_WITH_HOLES = "plate_with_holes"
    CYLINDER_WITH_HOLES = "cylinder_with_holes"
    SHAFT_WITH_STEPS = "shaft_with_steps"
    BLOCK_WITH_POCKETS = "block_with_pockets"
    MOUNTING_PLATE = "mounting_plate"
    SIMPLE_MOUNTING_BRACKET = "simple_mounting_bracket"
    UNSUPPORTED = "unsupported"


class FeatureType(str, Enum):
    """Supported geometric feature types."""
    HOLE = "hole"
    SLOT = "slot"
    POCKET = "pocket"
    FILLET = "fillet"
    CHAMFER = "chamfer"
    GROOVE = "groove"
    STEP = "step"
    PATTERN = "pattern"
    CUTOUT = "cutout"


class Unit(str, Enum):
    """Supported measurement units."""
    MM = "mm"
    CM = "cm"
    M = "m"
    INCH = "inch"
    DEGREE = "degree"


class ParameterValue(BaseModel):
    """A single extracted parameter value with traceability."""
    value: float = Field(..., description="Numerical value in standard unit (mm).")
    unit: Unit = Field(Unit.MM, description="Original unit from the input.")
    original_value: Optional[float] = Field(
        None, description="Original numerical value before unit conversion."
    )
    original_unit: Optional[Unit] = Field(
        None, description="Original unit string from the input."
    )
    source_span: Optional[str] = Field(
        None, description="Original text span where this value was found."
    )

    model_config = {"use_enum_values": True}


class GeometricFeature(BaseModel):
    """A geometric feature (hole, slot, pocket, fillet, chamfer, etc.)."""
    feature_type: FeatureType
    parameters: Dict[str, ParameterValue] = Field(default_factory=dict)
    count: Optional[int] = Field(
        None, ge=1, description="Number of features (e.g. hole count)."
    )
    positions: Optional[List[List[float]]] = Field(
        None, description="Feature positions as [[x, y, z], ...] in mm."
    )
    description: Optional[str] = Field(
        None, description="Human-readable feature description."
    )

    model_config = {"use_enum_values": True}


class ExtractedParameters(BaseModel):
    """Top-level structured extraction result."""

    component_type: ComponentType = Field(
        ..., description="Identified mechanical component type."
    )
    status: ExtractionStatus = Field(
        ..., description="Extraction status: complete, incomplete, unsupported, ambiguous, conflict, error."
    )
    unit: Unit = Field(Unit.MM, description="Standard internal unit (always mm).")
    parameters: Dict[str, ParameterValue] = Field(
        default_factory=dict,
        description="Extracted component parameters keyed by parameter name.",
    )
    features: List[GeometricFeature] = Field(
        default_factory=list, description="Detected geometric features."
    )
    missing_parameters: List[str] = Field(
        default_factory=list,
        description="Required parameters not provided in the input.",
    )
    ambiguities: List[str] = Field(
        default_factory=list,
        description="Ambiguous descriptions requiring clarification.",
    )
    assumptions: List[str] = Field(
        default_factory=list,
        description="Explicit assumptions made during extraction.",
    )
    confidence: float = Field(
        0.0, ge=0.0, le=1.0,
        description="Extraction confidence (not a calibrated probability).",
    )
    raw_input: Optional[str] = Field(
        None, description="Original user input for traceability."
    )
    model_version: Optional[str] = Field(
        None, description="Model used for extraction."
    )

    model_config = {"use_enum_values": True}


class ExtractionError(BaseModel):
    """Structured error information when extraction fails."""

    error_type: str = Field(
        ..., description="Error category: empty_response, invalid_json, missing_fields, "
                         "unsupported_component, inference_error, timeout, etc."
    )
    message: str = Field(..., description="Human-readable error message.")
    recoverable: bool = Field(
        True, description="Whether the error can be recovered by clarification."
    )
    details: Optional[Dict[str, Any]] = Field(
        None, description="Additional error details."
    )


class ExtractionResult(BaseModel):
    """Top-level result of a parameter extraction operation."""

    success: bool = Field(..., description="Whether extraction succeeded.")
    parameters: Optional[ExtractedParameters] = Field(
        None, description="Extracted parameters if successful."
    )
    error: Optional[ExtractionError] = Field(
        None, description="Error information if extraction failed."
    )
    raw_input: Optional[str] = Field(
        None, description="Original user input for traceability."
    )

    model_config = {"use_enum_values": True}


class ExtractorConfig(BaseModel):
    """Configuration for the parameter extractor."""

    # Inference settings (deterministic)
    temperature: float = Field(
        0.1, ge=0.0, le=1.0, description="LLM temperature for extraction."
    )
    max_tokens: int = Field(
        1024, ge=64, le=4096, description="Maximum tokens for extraction response."
    )
    timeout_seconds: int = Field(
        30, ge=5, le=120, description="Inference request timeout."
    )
    stop_sequences: List[str] = Field(
        default_factory=lambda: ["\n\nUser:", " user\n", " assistant:"],
        description="Stop sequences for clean JSON output.",
    )

    # Validation settings
    require_all_parameters: bool = Field(
        True, description="Whether all required parameters must be present."
    )
    allow_unit_assumption: bool = Field(
        False, description="Whether to assume mm when unit is missing."
    )
    default_unit: Unit = Field(
        Unit.MM, description="Default unit when missing and assumption allowed."
    )

    # Context settings
    enable_context_tracking: bool = Field(
        True, description="Whether to maintain conversation context per session."
    )
    max_context_turns: int = Field(
        20, ge=1, le=100, description="Maximum conversation turns to retain."
    )

    # Component library
    supported_components: List[ComponentType] = Field(
        default_factory=lambda: list(ComponentType),
        description="List of supported component types.",
    )

    model_config = {"use_enum_values": True}
