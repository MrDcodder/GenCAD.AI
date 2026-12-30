"""
Conflict Handler

Handles conflicting parameter values and user confirmation logic.

Responsible for:
- Detecting when a user response conflicts with earlier specified values
- Requesting confirmation for modifications
- Maintaining the previous value until confirmation
- Tracking conflict history for the session
"""

from __future__ import annotations

from typing import Dict, List, Optional, Any

from .schemas import (
    ClarificationSessionState,
    ClarificationStatus,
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


# Export for external imports
__all__ = ["StateTransitionError"]


class ConflictHandler:
    """Handles conflicting parameter values and confirmation logic."""

    @staticmethod
    def detect_conflict(
        interpreted: InterpretedResponse,
        session_state: ClarificationSessionState,
    ) -> Optional[Dict[str, Any]]:
        """Detect if any resolved parameters conflict with earlier values.

        Returns conflict dict if conflict found, None otherwise.
        """
        conflicts = []

        for rp in interpreted.resolved_parameters:
            # Check if this parameter was previously resolved
            prev = ConflictHandler._find_previous_resolution(
                rp.parameter, session_state
            )

            if prev is not None:
                # Check for numerical conflict
                if isinstance(prev.value, (int, float)) and isinstance(
                    rp.value, (int, float)
                ):
                    if rp.value != prev.value:
                        conflict = {
                            "parameter": rp.parameter,
                            "previous_value": prev.value,
                            "new_value": rp.value,
                            "previous_session": prev.source,
                            "new_session": rp.source,
                            "conflict_type": "numeric_modification",
                        }
                        conflicts.append(conflict)

                # Check for unit conflict
                if rp.unit != prev.unit:
                    conflict = {
                        "parameter": rp.parameter,
                        "previous_value": f"{prev.value} {prev.unit}",
                        "new_value": f"{rp.value} {rp.unit}",
                        "previous_session": prev.source,
                        "new_session": rp.source,
                        "conflict_type": "unit_modification",
                    }
                    conflicts.append(conflict)

        if conflicts:
            # Return the most significant conflict (first one)
            return conflicts[0]

        return None

    @staticmethod
    def _find_previous_resolution(
        parameter: str,
        session_state: ClarificationSessionState,
    ) -> Optional[ResolvedParameter]:
        """Find the previous resolution of a parameter."""
        for rp in session_state.resolved_parameters:
            if rp.parameter == parameter:
                # Exclude the most recent one if it's from the same interpretation
                return rp
        return None

    @staticmethod
    def request_confirmation(
        conflict: Dict[str, Any],
        session_state: ClarificationSessionState,
    ) -> ClarificationSessionState:
        """Prepare a confirmation request for a conflicting modification."""
        # Update status to require confirmation
        from .schemas import ClarificationStatus

        session_state.status = ClarificationStatus.REQUIRES_CONFIRMATION

        # Add to conflict pairs
        if conflict not in session_state.conflict_pairs:
            session_state.conflict_pairs.append(conflict)

        # Set next action
        session_state.next_action = "ASK_CONFIRMATION"

        return session_state

    @staticmethod
    def process_confirmation(
        session_state: ClarificationSessionState,
        confirm: bool,
    ) -> ClarificationSessionState:
        """Process user confirmation of a conflicting modification.

        Args:
            session_state: Current clarification session state.
            confirm: True if user confirms the modification, False to keep previous.

        Returns:
            Updated session state.
        """
        if confirm:
            # User confirmed - accept the new value
            # In a full implementation, we'd update the resolved parameter
            # For now, just transition back to waiting state
            session_state.status = ClarificationStatus.WAITING_FOR_USER
            session_state.next_action = "ASK_NEXT_QUESTION"
        else:
            # User rejected - keep previous value
            session_state.status = ClarificationStatus.PARTIALLY_RESOLVED
            session_state.next_action = "ASK_NEXT_QUESTION"

        return session_state

    @staticmethod
    def add_conflict_record(
        session_state: ClarificationSessionState,
        parameter: str,
        previous_value: Any,
        new_value: Any,
        previous_source: str,
        new_source: str,
    ) -> ClarificationSessionState:
        """Add a conflict record to the session state."""
        conflict = {
            "parameter": parameter,
            "previous_value": previous_value,
            "new_value": new_value,
            "previous_session": previous_source,
            "new_session": new_source,
            "conflict_type": "numeric_modification",
        }

        if conflict not in session_state.conflict_pairs:
            session_state.conflict_pairs.append(conflict)

        return session_state