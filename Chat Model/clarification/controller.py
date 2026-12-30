"""
User Clarification and Cross-Questioning Controller

Orchestrates the conversational clarification workflow, integrating with the
existing parameter extraction and missing parameter detection modules.

The controller manages:
- Session state transitions
- Question generation and priority ordering
- User response interpretation (LLM-based with deterministic validation)
- Ambiguity and conflict detection
- Re-running missing parameter detection
- Determining when clarification is complete
"""

from __future__ import annotations

from typing import List, Dict, Any, Optional, Tuple

from .schemas import (
    ClarificationStatus,
    ClarificationRequest,
    ClarificationSessionState,
    ClarificationSummary,
    ClarificationQuestion,
    ResolvedParameter,
    UserResponse,
    InterpretedResponse,
    ComponentType,
    DetectionResult,
    DetectionStatus,
    ErrorCode,
    ValidationError,
)
from .question_generator import generate_questions_from_detection
from .response_interpreter import interpret_user_response
from .conflict_handler import ConflictHandler, StateTransitionError
from .state_manager import StateManager

# Import the existing detection module functions
from missing_parameter_detection import detect_missing_parameters


class ClarificationController:
    """Main controller for the clarification workflow."""

    def __init__(self, session_id: str, component_type: ComponentType,
                 original_prompt: str, llm_callable: callable):
        """Initialize the clarification controller.

        Args:
            session_id: Unique session identifier.
            component_type: The mechanical component type.
            original_prompt: User's original natural language prompt.
            llm_callable: Function that takes a prompt string and returns LLM text response.
        """
        self.session_id = session_id
        self.component_type = component_type
        self.original_prompt = original_prompt
        self.llm_callable = llm_callable

        # Initialize detection result (will be set when starting clarification)
        self.detected_result: Optional[DetectionResult] = None

        # Initialize state manager
        self.state_manager = StateManager(
            session_id=session_id,
            component_type=component_type,
            detected_result=self.detected_result,
            original_prompt=original_prompt,
        )

    def start(self, detected_result: DetectionResult):
        """Start clarification with a detection result.

        Args:
            detected_result: Result from missing parameter detection.

        Returns:
            Initial clarification session state.
        """
        self.detected_result = detected_result

        # Update state manager with the detection result
        self.state_manager = StateManager(
            session_id=self.session_id,
            component_type=self.component_type,
            detected_result=detected_result,
            original_prompt=self.original_prompt,
        )

        # Set initial status
        if detected_result.requires_clarification():
            state_status = ClarificationStatus.REQUIRES_CLARIFICATION
        elif detected_result.is_incomplete():
            state_status = ClarificationStatus.WAITING_FOR_USER
        else:
            state_status = ClarificationStatus.COMPLETED

        return self.state_manager.transition_to(state_status)

    def get_next_question(self):
        """Get the next clarification question to present to the user.

        Returns:
            ClarificationQuestion or None if clarification is complete.
        """
        # Get questions based on current state and detected result
        if not self.detected_result:
            return None

        # Get existing features if any (from session context or detection result)
        existing_features = self._get_existing_features()

        # Generate questions
        questions = generate_questions_from_detection(
            component_type=self.component_type,
            detected_result=self.detected_result,
            existing_features=existing_features,
            resolved_params=self.state_manager.state.resolved_parameters,
        )

        # Select next question
        question = self.state_manager.ask_next_question(questions)

        return question

    def process_user_response(self, raw_response: str):
        """Process a user's natural language response.

        Args:
            raw_response: The exact user input text.
        """
        if not self.detected_result:
            # Cannot process without detection result
            return

        # Get current session context for LLM interpretation
        session_context = self._build_session_context()

        # Interpret the user response using LLM
        interpreted = interpret_user_response(
            user_response=raw_response,
            session_context=session_context,
            llm_callable=self.llm_callable,
        )

        # Record the response and update state
        from .schemas import UserResponse as UR

        user_response = UR(
            session_id=self.session_id,
            raw_response=raw_response,
            session_context=session_context,
        )

        self.state_manager.record_response(
            response=user_response,
            interpreted=interpreted,
        )

        # Check for conflicts and handle
        conflict = ConflictHandler.detect_conflict(interpreted, self.state_manager.state)

        if conflict:
            # Handle the conflict - request confirmation
            ConflictHandler.request_confirmation(conflict, self.state_manager.state)

        # Check if clarification is complete
        clarification_complete = self.state_manager.check_completion()

        if clarification_complete:
            # Transition to completed status
            try:
                self.state_manager.transition_to(ClarificationStatus.COMPLETED)
            except Exception:
                pass  # Already in a terminal state

    def re_run_detection(self):
        """Re-run missing parameter detection with current resolved parameters.

        Returns:
            Updated DetectionResult.
        """
        if not self.detected_result:
            from missing_parameter_detection.schemas import DetectionInput

            # Build detection input from resolved parameters
            resolved_dict = {
                rp.parameter: rp.value
                for rp in self.state_manager.state.resolved_parameters
            }

            input_data = DetectionInput(
                component_type=self.component_type,
                extracted_parameters=resolved_dict,
            )
            result = detect_missing_parameters(input_data)
            return result

        # Build updated parameters dict
        resolved_dict = {
            rp.parameter: rp.value
            for rp in self.state_manager.state.resolved_parameters
        }

        # Create updated detection input
        from missing_parameter_detection.schemas import DetectionInput

        input_data = DetectionInput(
            component_type=self.component_type,
            extracted_parameters=resolved_dict,
            existing_features=self._get_existing_features(),
        )

        result = detect_missing_parameters(input_data)
        return result

    def check_and_advance(self):
        """Check current state and advance the workflow.

        Returns:
            Tuple of (session state, clarification complete, next question).
        """
        # If status is COMPLETED or CANCELLED, don't advance
        if self.state_manager.state.status in (
                ClarificationStatus.COMPLETED,
                ClarificationStatus.CANCELLED):
            return self.state_manager.state, True, None

        # Try to get next question
        question = self.get_next_question()

        if question is None:
            # No more questions to ask - re-run detection
            new_detected = self.re_run_detection()

            # Update detected result
            self.detected_result = new_detected

            # Update state manager
            self.state_manager = StateManager(
                session_id=self.session_id,
                component_type=self.component_type,
                detected_result=new_detected,
                original_prompt=self.original_prompt,
            )

            # Check if complete after re-detection
            if new_detected.is_complete():
                try:
                    self.state_manager.transition_to(ClarificationStatus.COMPLETED)
                except Exception:
                    pass
                return self.state_manager.state, True, None
            else:
                # Still incomplete - but no questions generated
                # Return current state and let the caller decide
                return self.state_manager.state, False, None

        return self.state_manager.state, False, question

    def _get_existing_features(self) -> List[Dict[str, Any]]:
        """Get existing feature definitions from session context."""
        # Try to get from detected result features
        if self.detected_result and self.detected_result.feature_gaps:
            # Convert feature gaps to feature definitions
            features = []
            for gap in self.detected_result.feature_gaps:
                features.append({
                    "feature_type": gap.get("feature_type", ""),
                    "parameters": gap.get("parameters", {}),
                })
            return features

        # Check session state context
        ctx = self.state_manager.state.session_context
        if ctx and "existing_features" in ctx:
            return ctx["existing_features"]

        return []

    def _build_session_context(self) -> Dict[str, Any]:
        """Build the session context dict for LLM interpretation."""
        resolved = self.state_manager.state.resolved_parameters

        return {
            "component_type": self.component_type,
            "detected_missing": self.detected_result.missing_parameters
            if self.detected_result else [],
            "resolved_parameters": [
                {"parameter": rp.parameter, "value": rp.value, "unit": rp.unit}
                for rp in resolved
            ],
            "active_question": self._get_active_question(),
            "original_prompt": self.original_prompt,
            "session_id": self.session_id,
        }

    def _get_active_question(self) -> Optional[str]:
        """Get the currently active question text."""
        for q in self.state_manager.state.asked_questions:
            # Return the most recently asked question
            return q.question
        return None

    def finish(self, confirmed_cancel: bool = False):
        """Finish the clarification session and return a summary.

        Args:
            confirmed_cancel: Whether the user confirmed cancellation.

        Returns:
            ClarificationSummary of the session.
        """
        if confirmed_cancel:
            self.state_manager.state.status = ClarificationStatus.CANCELLED
            self.state_manager.state.next_action = "CANCEL"

        # Transition to appropriate final state
        if self.state_manager.state.status != ClarificationStatus.COMPLETED:
            # Run one final detection check
            try:
                new_detected = self.re_run_detection()
                self.detected_result = new_detected

                # Update state manager
                self.state_manager = StateManager(
                    session_id=self.session_id,
                    component_type=self.component_type,
                    detected_result=new_detected,
                    original_prompt=self.original_prompt,
                )
            except Exception:
                pass

        # Generate and return summary
        return self.state_manager.to_summary()