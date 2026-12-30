"""
Pydantic response schemas for the CAD-domain classifier.

Every classification operation returns structured JSON that is validated
against these schemas before a decision is made.
"""

from __future__ import annotations

from enum import Enum
from typing import List, Optional, Literal
from pydantic import BaseModel, Field, field_validator, model_validator


class ClassificationLabel(str, Enum):
    """Supported classification labels for user queries."""
    CAD_DESIGN = "CAD_DESIGN"
    CAD_MODIFICATION = "CAD_MODIFICATION"
    CAD_KNOWLEDGE = "CAD_KNOWLEDGE"
    CAD_TROUBLESHOOTING = "CAD_TROUBLESHOOTING"
    ENGINEERING_PARAMETERS = "ENGINEERING_PARAMETERS"
    NON_CAD = "NON_CAD"
    AMBIGUOUS = "AMBIGUOUS"
    UNSUPPORTED_CAD = "UNSUPPORTED_CAD"


class DecisionLabel(str, Enum):
    """Filter decision labels determining pipeline action."""
    ACCEPT = "ACCEPT"
    REJECT = "REJECT"
    CLARIFY = "CLARIFY"
    UNSUPPORTED = "UNSUPPORTED"


class EntitySpan(BaseModel):
    """A detected entity/operation/parameter span in the user input."""
    text: str = Field(..., description="The matched substring from user input.")
    label: str = Field(..., description="Semantic label of the entity (e.g. 'diameter', 'plate').")
    start: Optional[int] = Field(None, description="Start character index in original input.")
    end: Optional[int] = Field(None, description="End character index in original input.")


class ClassifierStage(str, Enum):
    """Pipeline stage that produced this classification signal."""
    rule = "rule"
    semantic = "semantic"
    context = "context"
    decision = "decision"


class StageSignal(BaseModel):
    """Classification signal from a single pipeline stage."""
    stage: ClassifierStage
    classification: ClassificationLabel
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence in [0, 1].")
    detected_entities: List[str] = Field(default_factory=list)
    detected_operations: List[str] = Field(default_factory=list)
    detected_parameters: List[str] = Field(default_factory=list)
    reason: str = Field(default="")
    requires_context: bool = False


class ClassifierOutput(BaseModel):
    """Strict output schema returned by the classifier (LLM or rule-based)."""

    classification: ClassificationLabel = Field(
        ..., description="Primary classification label."
    )
    decision: DecisionLabel = Field(
        ..., description="Filter decision: ACCEPT, REJECT, CLARIFY, or UNSUPPORTED."
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0,
        description="Confidence score in [0, 1]. Not a calibrated probability.",
    )
    reason: str = Field(..., description="Human-readable explanation of the classification.")
    detected_entities: List[str] = Field(default_factory=list)
    detected_operations: List[str] = Field(default_factory=list)
    detected_parameters: List[str] = Field(default_factory=list)
    requires_context: bool = Field(default=False)
    clarification_required: bool = Field(default=False)

    @field_validator("confidence")
    @classmethod
    def _confidence_range(cls, v: float) -> float:
        if not 0.0 <= v <= 1.0:
            raise ValueError("confidence must be in [0, 1]")
        return v

    @model_validator(mode="after")
    def _consistency_check(self) -> "ClassifierOutput":
        """Enforce consistency between classification, decision, and flags."""
        if self.decision == DecisionLabel.ACCEPT and self.classification == ClassificationLabel.NON_CAD:
            raise ValueError("ACCEPT decision incompatible with NON_CAD classification")
        if self.decision == DecisionLabel.REJECT and self.classification in (
            ClassificationLabel.CAD_DESIGN, ClassificationLabel.CAD_MODIFICATION,
            ClassificationLabel.CAD_KNOWLEDGE, ClassificationLabel.CAD_TROUBLESHOOTING,
            ClassificationLabel.ENGINEERING_PARAMETERS,
        ):
            raise ValueError("REJECT decision incompatible with supported CAD classification")
        if self.clarification_required and self.decision != DecisionLabel.CLARIFY:
            raise ValueError("clarification_required=true requires CLARIFY decision")
        return self


class FilterDecision(BaseModel):
    """Final filter decision after combining all stages."""

    decision: DecisionLabel
    classification: ClassificationLabel
    confidence: float = Field(..., ge=0.0, le=1.0)
    reason: str
    rule_signal: Optional[StageSignal] = None
    semantic_signal: Optional[StageSignal] = None
    context_signal: Optional[StageSignal] = None
    agreement: bool = Field(
        default=True,
        description="Whether rule-based and semantic signals agreed.",
    )
    fallback_used: bool = Field(
        default=False,
        description="Whether a safe fallback was applied due to parse/failure.",
    )


class FilterResult(BaseModel):
    """Top-level result returned to the caller."""

    user_input: str
    normalized_input: str
    decision: FilterDecision
    output: ClassifierOutput
    should_forward: bool = Field(
        ..., description="True when the request should reach the main LLM."
    )
    response_message: Optional[str] = Field(
        None,
        description="User-facing message for REJECT/CLARIFY/UNSUPPORTED decisions.",
    )
    requires_context: bool = False
    clarification_required: bool = False


class ConversationContext(BaseModel):
    """Lightweight conversation context for follow-up handling."""

    session_id: str
    previous_classification: Optional[ClassificationLabel] = None
    previous_intent: Optional[str] = None
    previous_component_type: Optional[str] = None
    previous_model_id: Optional[str] = None
    previous_parameters: dict = Field(default_factory=dict)
    conversation_history: List[dict] = Field(default_factory=list)
    turn_count: int = 0


class FilterConfig(BaseModel):
    """Configuration for the CAD filter."""

    # Stage B - rule-based thresholds
    rule_cad_keyword_threshold: float = Field(
        default=0.30, ge=0.0, le=1.0,
        description="Minimum rule-based CAD signal to consider CAD domain.",
    )
    rule_non_cad_keyword_threshold: float = Field(
        default=0.25, ge=0.0, le=1.0,
        description="Minimum rule-based non-CAD signal to consider non-CAD.",
    )

    # Stage C - semantic thresholds
    semantic_high_confidence: float = Field(
        default=0.75, ge=0.0, le=1.0,
        description="Confidence above which semantic classification is trusted.",
    )
    semantic_ambiguous_threshold: float = Field(
        default=0.45, ge=0.0, le=1.0,
        description="Confidence below which semantic result is treated as ambiguous.",
    )

    # Stage E - decision thresholds
    accept_high_confidence: float = Field(
        default=0.70, ge=0.0, le=1.0,
        description="Minimum combined confidence to ACCEPT a CAD query.",
    )
    reject_high_confidence: float = Field(
        default=0.70, ge=0.0, le=1.0,
        description="Minimum combined confidence to REJECT a non-CAD query.",
    )
    ambiguous_confidence: float = Field(
        default=0.40, ge=0.0, le=1.0,
        description="Confidence below which result is CLARIFY.",
    )

    # General
    max_input_length: int = Field(default=2000, ge=50, le=10000)
    enable_semantic_classifier: bool = Field(default=True)
    enable_context_tracking: bool = Field(default=True)
    semantic_model_name: str = Field(default="qwen2.5-coder-7b-instruct-q4_k_m")
    semantic_timeout_seconds: int = Field(default=15, ge=5, le=60)
    log_classifications: bool = Field(default=True)

    model_config = {"extra": "forbid"}


class SafeFallback(ClassifierOutput):
    """Safe fallback output when classification fails."""

    classification: ClassificationLabel = ClassificationLabel.AMBIGUOUS
    decision: DecisionLabel = DecisionLabel.CLARIFY
    confidence: float = 0.0
    reason: str = "Classifier unavailable or returned malformed output."
    detected_entities: list = []
    detected_operations: list = []
    detected_parameters: list = []
    requires_context: bool = True
    clarification_required: bool = True
