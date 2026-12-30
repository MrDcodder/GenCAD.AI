"""
Pydantic schemas for the User Clarification and Cross-Questioning module.

Defines input/output models for clarification requests, interpreted responses,
and session state management. Reuses existing parameter_extraction and
missing_parameter_detection schemas where applicable.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any, Literal
from enum import Enum
from pydantic import BaseModel, Field

from missing_parameter_detection.schemas import (
    ComponentType,
    DetectionStatus,
    DetectionResult,
    DetectionInput,
    ErrorCode,
    ValidationError,
    ValidationWarning,
)


class ClarificationStatus(str, Enum):
    """Status of the clarification session."""
    INITIALIZED = "initialized"
    WAITING_FOR_USER = "waiting_for_user"
    PROCESSING_RESPONSE = "processing_response"
    PARTIALLY_RESOLVED = "partially_resolved"
    AMBIGUOUS = "ambiguous"
    REQUIRES_CONFIRMATION = "requires_confirmation"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class ClarificationRequest(BaseModel):
    """Request to start a clarification session."""

    session_id: str = Field(
        ..., description="Unique session identifier."
    )
    component_type: ComponentType = Field(
        ..., description="Identified mechanical component type."
    )
    detected_result: DetectionResult = Field(
        ..., description="Result from missing parameter detection."
    )
    user_prompt: str = Field(
        ..., description="Original natural language prompt from user."
    )
    current_question: Optional[str] = Field(
        None, description="Currently active clarification question."
    )
    question_status: Literal["PENDING", "ANSWERED", "SKIPPED"] = Field(
        "PENDING", description="Status of the current question."
    )


class ClarificationQuestion(BaseModel):
    """A single clarification question."""

    parameter: str = Field(
        ..., description="The missing parameter being asked about."
    )
    question: str = Field(
        ..., description="The natural-language question text."
    )
    unit: str = Field(
        "mm", description="Expected unit for the answer."
    )
    priority: int = Field(
        ..., description="Question priority (1=highest, higher=lower priority)."
    )
    depends_on: Optional[List[str]] = Field(
        None, description="Parameters this depends on being resolved first."
    )


class ResolvedParameter(BaseModel):
    """A parameter resolved from a user response."""

    parameter: str = Field(..., description="The parameter name.")
    value: float = Field(..., description="The extracted numerical value.")
    unit: str = Field(
        "mm", description="The unit of the value."
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Confidence score (0-1)."
    )
    source: Literal["user_response", "llm_interpretation", "default"] = Field(
        "user_response", description="How the parameter was resolved."
    )


class UserResponse(BaseModel):
    """A user's natural language response to a clarification question."""

    session_id: str = Field(..., description="Session identifier.")
    raw_response: str = Field(..., description="The exact user input text.")
    session_context: Optional[Dict[str, Any]] = Field(
        None, description="Previous clarification state."
    )


class InterpretedResponse(BaseModel):
    """LLM-interpreted user response containing resolved parameters."""

    session_id: str = Field(..., description="Session identifier.")
    interpretation_status: Literal[
        "RESOLVED", "AMBIGUOUS", "CONFLICTING", "UNSUPPORTED"
    ] = Field(..., description="How the response was interpreted.")
    resolved_parameters: List[ResolvedParameter] = Field(
        default_factory=list,
        description="Parameters successfully resolved from the response."
    )
    unresolved_parameters: List[str] = Field(
        default_factory=list,
        description="Parameters that could not be resolved."
    )
    ambiguous_indicators: List[str] = Field(
        default_factory=list,
        description="Text indicators of ambiguity."
    )
    conflict_detected: bool = Field(
        False, description="Whether a conflict with earlier values was found."
    )
    follow_up_required: bool = Field(
        False, description="Whether a follow-up question is needed."
    )
    follow_up_question: Optional[str] = Field(
        None, description="Suggested follow-up question text."
    )
    confidence: float = Field(
        ..., ge=0.0, le=1.0, description="Overall interpretation confidence."
    )
    llm_raw_output: Optional[Dict[str, Any]] = Field(
        None, description="Raw LLM output for debugging."
    )


class ClarificationSessionState(BaseModel):
    """Complete state of a clarification session."""

    session_id: str = Field(..., description="Session identifier.")
    component_type: ComponentType = Field(
        ..., description="Mechanical component type."
    )
    original_prompt: str = Field(
        ..., description="User's original natural language prompt."
    )
    status: ClarificationStatus = Field(
        ClarificationStatus.INITIALIZED, description="Current session status."
    )
    detected_result: DetectionResult = Field(
        ..., description="Result from missing parameter detection."
    )
    asked_questions: List[ClarificationQuestion] = Field(
        default_factory=list,
        description="Questions that have been asked."
    )
    resolved_parameters: List[ResolvedParameter] = Field(
        default_factory=list,
        description="Parameters resolved from user responses."
    )
    unresolved_parameters: List[str] = Field(
        default_factory=list,
        description="Parameters still missing."
    )
    user_responses: List[UserResponse] = Field(
        default_factory=list,
        description="Record of user responses."
    )
    conflict_pairs: List[Dict[str, Any]] = Field(
        default_factory=list,
        description="Pairs of conflicting parameter values."
    )
    question_order: List[int] = Field(
        default_factory=list,
        description="Order questions were asked (for tracking)."
    )
    cad_ready: bool = Field(
        False, description="Whether the component is ready for CAD generation."
    )
    completed_at: Optional[str] = Field(
        None, description="Timestamp when clarification completed."
    )
    next_action: Literal[
        "ASK_NEXT_QUESTION", "GENERATE_JSON", "CANCEL"
    ] = Field(
        "ASK_NEXT_QUESTION", description="Suggested next action."
    )


class ClarificationSummary(BaseModel):
    """Summary of a completed clarification session."""

    session_id: str = Field(..., description="Session identifier.")
    component_type: ComponentType = Field(..., description="Component type.")
    clarification_status: ClarificationStatus = Field(
        ..., description="Final clarification status."
    )
    resolved_parameters: List[ResolvedParameter] = Field(
        ..., description="All resolved parameters."
    )
    unresolved_parameters: List[str] = Field(
        default_factory=list, description="Parameters still missing."
    )
    cad_ready: bool = Field(..., description="Whether CAD generation can proceed.")
    summary_text: str = Field(
        ..., description="Human-readable summary."
    )
    next_action: str = Field(
        ..., description="Recommended next step."
    )