"""
User Clarification and Cross-Questioning Module

Conversational clarification system for the Generative AI-Powered Parametric CAD Assistant.

This module integrates with the existing parameter extraction and missing parameter
detection modules to provide a deterministic, rule-based clarification pipeline
that minimizes unnecessary questions while ensuring complete CAD definitions.

Major components:
- controller: Orchestrates the clarification workflow
- question_generator: Generates component-specific clarification questions
- response_interpreter: Interprets natural-language user responses using Qwen
- state_manager: Manages clarification session state across turns
- conflict_handler: Handles conflicting values and confirmation logic
- schemas: Pydantic input/output models for all clarification objects
"""

from .schemas import (
    ClarificationStatus,
    ClarificationRequest,
    ClarificationSessionState,
    ClarificationSummary,
    ClarificationQuestion,
    ResolvedParameter,
    UserResponse,
    InterpretedResponse,
)
from .conflict_handler import ConflictHandler

from .controller import ClarificationController

from .question_generator import generate_questions_from_detection, get_question_priority

from .response_interpreter import interpret_user_response

from .state_manager import StateManager

__all__ = [
    "ClarificationStatus",
    "ClarificationRequest",
    "ClarificationSessionState",
    "ClarificationSummary",
    "ClarificationQuestion",
    "ResolvedParameter",
    "UserResponse",
    "InterpretedResponse",
    "ConflictHandler",
    "ClarificationController",
    "generate_questions_from_detection",
    "get_question_priority",
    "interpret_user_response",
    "StateManager",
]