"""
Clarification State Manager

Manages the conversation state across clarification turns, tracking:
- Which questions have been asked and answered
- Resolved and unresolved parameters
- Session status and progress
- Conflict detection and resolution
- Priority-based question ordering
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any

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
    ErrorCode,
    ValidationError,
)


class StateTransitionError(Exception):
    """Raised when an invalid state transition is attempted."""
    pass


class StateManager:
    """Manages clarification session state and transitions."""

    def __init__(self, session_id: str, component_type: ComponentType,
                 detected_result: DetectionResult, original_prompt: str):
        self.session_id = session_id
        self.component_type = component_type
        self.original_prompt = original_prompt
        self.detected_result = detected_result

        # Initialize session state
        self.state = ClarificationSessionState(
            session_id=session_id,
            component_type=component_type,
            original_prompt=original_prompt,
            detected_result=detected_result,
        )

        # Track question priority order
        self.question_counter = 0

    def transition_to(self, new_status: ClarificationStatus) -> ClarificationSessionState:
        """Transition to a new status with validation."""
        # Define valid transitions
        valid_transitions = {
            ClarificationStatus.INITIALIZED: [
                ClarificationStatus.WAITING_FOR_USER,
                ClarificationStatus.CANCELLED,
            ],
            ClarificationStatus.WAITING_FOR_USER: [
                ClarificationStatus.PROCESSING_RESPONSE,
                ClarificationStatus.CANCELLED,
            ],
            ClarificationStatus.PROCESSING_RESPONSE: [
                ClarificationStatus.PARTIALLY_RESOLVED,
                ClarificationStatus.AMBIGUOUS,
                ClarificationStatus.REQUIRES_CONFIRMATION,
                ClarificationStatus.WAITING_FOR_USER,  # Re-ask if needed
                ClarificationStatus.CANCELLED,
            ],
            ClarificationStatus.PARTIALLY_RESOLVED: [
                ClarificationStatus.WAITING_FOR_USER,
                ClarificationStatus.AMBIGUOUS,
                ClarificationStatus.COMPLETED,
                ClarificationStatus.CANCELLED,
            ],
            ClarificationStatus.AMBIGUOUS: [
                ClarificationStatus.WAITING_FOR_USER,
                ClarificationStatus.REQUIRES_CONFIRMATION,
                ClarificationStatus.CANCELLED,
            ],
            ClarificationStatus.REQUIRES_CONFIRMATION: [
                ClarificationStatus.WAITING_FOR_USER,
                ClarificationStatus.CANCELLED,
            ],
            ClarificationStatus.COMPLETED: [],  # Terminal state
            ClarificationStatus.CANCELLED: [],  # Terminal state
        }

        # Check if transition is valid
        allowed = valid_transitions.get(self.state.status, [])
        if new_status not in allowed:
            raise StateTransitionError(
                f"Invalid transition from {self.state.status} to {new_status}. "
                f"Allowed: {allowed}"
            )

        self.state.status = new_status

        # Set completion timestamp if reaching COMPLETED
        if new_status == ClarificationStatus.COMPLETED:
            from datetime import datetime, timezone
            self.state.completed_at = datetime.now(
                timezone.utc).isoformat()

        # Set next action based on status
        self._set_next_action()

        return self.state

    def _set_next_action(self) -> None:
        """Set the next_action field based on current status."""
        if self.state.status == ClarificationStatus.COMPLETED:
            self.state.next_action = "GENERATE_JSON"
        elif self.state.status == ClarificationStatus.CANCELLED:
            self.state.next_action = "CANCEL"
        elif self.state.status == ClarificationStatus.AMBIGUOUS:
            self.state.next_action = "ASK_NEXT_QUESTION"
        elif self.state.status == ClarificationStatus.REQUIRES_CONFIRMATION:
            self.state.next_action = "ASK_NEXT_QUESTION"
        else:
            self.state.next_action = "ASK_NEXT_QUESTION"

    def ask_next_question(self, questions: List[ClarificationQuestion]) \
            -> Optional[ClarificationQuestion]:
        """Select the next question to ask, respecting dependencies and priority."""
        # Filter questions not already asked
        asked_ids = {q.parameter for q in self.state.asked_questions}

        # Find unasked questions not yet resolved
        candidates = [
            q for q in questions
            if q.parameter not in asked_ids
            and q.parameter not in self._get_resolved_parameter_names()
        ]

        if not candidates:
            return None

        # Sort by priority (lower number = higher priority)
        candidates.sort(key=lambda q: q.priority)

        # Check dependencies - a question can only be asked if its
        # dependencies are resolved
        resolved_names = self._get_resolved_parameter_names()
        for question in candidates[:]:  # Copy to iterate, modify original
            if question.depends_on:
                deps_met = all(dep in resolved_names for dep in question.depends_on)
                if not deps_met:
                    candidates.remove(question)

        if not candidates:
            return None

        # Select the highest priority question with met dependencies
        selected = candidates[0]

        # Mark as asked
        self.state.asked_questions.append(selected)
        self.state.question_order.append(selected.priority)

        return selected

    def _get_resolved_parameter_names(self) -> List[str]:
        """Get list of parameter names that have been resolved."""
        return [
            rp.parameter for rp in self.state.resolved_parameters
        ]

    def record_response(self, response: UserResponse,
                        interpreted: InterpretedResponse) -> ClarificationSessionState:
        """Record a user response and update state."""
        self.state.user_responses.append(response)
        self.state.session_context = {
            "resolved_parameters": [
                {"parameter": rp.parameter, "value": rp.value}
                for rp in interpreted.resolved_parameters
            ],
            "unresolved": interpreted.unresolved_parameters,
            "status": interpreted.interpretation_status,
            "conflict_detected": interpreted.conflict_detected,
        }

        # Update resolved parameters
        for rp in interpreted.resolved_parameters:
            # Check if already resolved
            already_resolved = any(
                p.parameter == rp.parameter for p in self.state.resolved_parameters
            )
            if not already_resolved:
                self.state.resolved_parameters.append(rp)

        # Update unresolved parameters (remove those just resolved)
        resolved_names = self._get_resolved_parameter_names()
        self.state.unresolved_parameters = [
            p for p in self.state.unresolved_parameters
            if p not in resolved_names
        ]

        # Check for conflicts
        for pair in interpreted.conflict_detected or []:
            self.state.conflict_pairs.append(pair)

        # Update status based on interpretation
        if interpreted.interpretation_status == "AMBIGUOUS":
            self.state.status = ClarificationStatus.AMBIGUOUS
        elif interpreted.conflict_detected:
            self.state.status = ClarificationStatus.REQUIRES_CONFIRMATION
        elif not interpreted.resolved_parameters and not interpreted.unresolved_parameters:
            # No new info - keep current status
            pass
        elif interpreted.unresolved_parameters:
            # Some parameters still missing
            self.state.status = ClarificationStatus.PARTIALLY_RESOLVED
        else:
            # All resolved
            self.state.status = ClarificationStatus.COMPLETED
            from datetime import datetime, timezone
            self.state.completed_at = datetime.now(
                timezone.utc).isoformat()
            self.state.next_action = "GENERATE_JSON"

        return self.state

    def check_completion(self) -> bool:
        """Check if clarification is complete (all required params resolved)."""
        # Check if all previously missing parameters are now resolved
        previously_missing = self.detected_result.missing_parameters
        resolved_names = self._get_resolved_parameter_names()

        # All previously missing parameters should be in resolved set
        all_resolved = all(
            p in resolved_names for p in previously_missing
        )

        # No unresolved parameters remaining
        no_unresolved = (
            not self.state.unresolved_parameters
            and all(
                p not in resolved_names or p not in previously_missing
                for p in self.state.unresolved_parameters
            )
        )

        return all_resolved and no_unresolved

    def to_summary(self) -> ClarificationSummary:
        """Convert current session state to a summary."""
        resolved_params = [
            rp for rp in self.state.resolved_parameters
        ]

        # Determine CAD readiness
        previously_missing = self.detected_result.missing_parameters
        resolved_names = self._get_resolved_parameter_names()
        all_previously_missing_resolved = all(
            p in resolved_names for p in previously_missing
        )
        no_still_unresolved = all(
            p not in resolved_names or p in previously_missing
            for p in self.state.unresolved_parameters
        )

        cad_ready = (
            self.state.status == ClarificationStatus.COMPLETED
            and all_previously_missing_resolved
            and no_still_unresolved
        )

        return ClarificationSummary(
            session_id=self.session_id,
            component_type=self.component_type,
            clarification_status=self.state.status,
            resolved_parameters=resolved_params,
            unresolved_parameters=self.state.unresolved_parameters,
            cad_ready=cad_ready,
            summary_text=self._generate_summary_text(),
            next_action=self.state.next_action,
        )

    def _generate_summary_text(self) -> str:
        """Generate a human-readable summary of the clarification session."""
        if self.state.status == ClarificationStatus.COMPLETED:
            return (
                f"Clarification complete for {self.component_type}. "
                f"All required parameters resolved. "
                f"{len(self.state.resolved_parameters)} parameters provided."
            )
        elif self.state.status == ClarificationStatus.CANCELLED:
            return "Clarification session cancelled by user."
        elif self.state.status == ClarificationStatus.AMBIGUOUS:
            return (
                f"Clarification ambiguous for {self.component_type}. "
                f"Some parameters could not be resolved."
            )
        else:
            return (
                f"Clarification in progress for {self.component_type}. "
                f"{len(self.state.resolved_parameters)} parameters resolved."
            )