"""
Context-aware parameter extraction handler.

Maintains per-session conversation context so follow-up queries (e.g.
"Change its height to 100 mm") update the existing parameter representation
rather than starting from scratch.

Context is isolated between different user sessions.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List

from .schemas import (
    ExtractedParameters,
    ComponentType,
    ParameterValue,
    GeometricFeature,
    ExtractionStatus,
    Unit,
)
from .component_registry import get_required_parameters, is_supported_component


@dataclass
class SessionContext:
    """Per-session conversation context."""
    session_id: str
    current_parameters: Optional[ExtractedParameters] = None
    previous_component_type: Optional[ComponentType] = None
    conversation_history: List[Dict[str, Any]] = field(default_factory=list)
    turn_count: int = 0
    last_update: Optional[float] = None


class ContextHandler:
    """Thread-safe per-session context handler for parameter extraction."""

    def __init__(self, max_sessions: int = 500):
        self.max_sessions = max_sessions
        self._sessions: "OrderedDict[str, SessionContext]" = OrderedDict()
        self._lock = threading.RLock()

    # ------------------------------------------------------------------
    # Session lifecycle
    # ------------------------------------------------------------------
    def get_or_create(self, session_id: str) -> SessionContext:
        with self._lock:
            if session_id in self._sessions:
                ctx = self._sessions[session_id]
                self._sessions.move_to_end(session_id)
                return ctx
            ctx = SessionContext(session_id=session_id)
            self._sessions[session_id] = ctx
            if len(self._sessions) > self.max_sessions:
                self._sessions.popitem(last=False)
            return ctx

    def get(self, session_id: str) -> Optional[SessionContext]:
        with self._lock:
            return self._sessions.get(session_id)

    def remove(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)

    # ------------------------------------------------------------------
    # Context-aware update
    # ------------------------------------------------------------------
    def merge_with_context(
        self,
        session_id: str,
        new_params: ExtractedParameters,
    ) -> ExtractedParameters:
        """Merge new extraction results with existing session context.

        If there is a previous extraction for this session, preserve parameters
        that were not changed and update only the ones mentioned in the new input.
        """
        ctx = self.get_or_create(session_id)

        if ctx.current_parameters is None:
            # No previous context - use new params as-is
            ctx.current_parameters = new_params
            ctx.previous_component_type = new_params.component_type
            ctx.turn_count += 1
            ctx.last_update = time.time()
            ctx.conversation_history.append({
                "turn": ctx.turn_count,
                "component_type": new_params.component_type,
                "status": new_params.status,
                "timestamp": ctx.last_update,
            })
            return new_params

        # Merge: preserve unchanged parameters from previous
        prev = ctx.current_parameters
        merged = ExtractedParameters(
            component_type=new_params.component_type or prev.component_type,
            status=new_params.status,
            unit=new_params.unit or prev.unit,
            parameters=dict(prev.parameters),  # start with previous
            features=list(prev.features),       # start with previous features
            missing_parameters=list(new_params.missing_parameters),
            ambiguities=list(new_params.ambiguities),
            assumptions=list(new_params.assumptions),
            confidence=new_params.confidence,
            raw_input=new_params.raw_input,
            model_version=new_params.model_version,
        )

        # Override with new parameters that were explicitly provided
        for pname, pval in new_params.parameters.items():
            merged.parameters[pname] = pval

        # Add new features (don't duplicate)
        for new_feature in new_params.features:
            # Check if a feature of the same type already exists
            existing = next(
                (f for f in merged.features if f.feature_type == new_feature.feature_type),
                None,
            )
            if existing is None:
                merged.features.append(new_feature)

        # Re-evaluate missing parameters based on merged set
        required = get_required_parameters(merged.component_type)
        merged.missing_parameters = [
            p for p in required if p not in merged.parameters
        ]

        # Update context
        ctx.current_parameters = merged
        ctx.previous_component_type = merged.component_type
        ctx.turn_count += 1
        ctx.last_update = time.time()
        ctx.conversation_history.append({
            "turn": ctx.turn_count,
            "component_type": merged.component_type,
            "status": merged.status,
            "timestamp": ctx.last_update,
        })
        if len(ctx.conversation_history) > 20:
            ctx.conversation_history = ctx.conversation_history[-20:]

        return merged

    def get_context_summary(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get a summary of the session context for the LLM prompt."""
        ctx = self.get(session_id)
        if ctx is None or ctx.current_parameters is None:
            return None
        return {
            "previous_component_type": ctx.previous_component_type,
            "previous_parameters": {
                k: v.value for k, v in (ctx.current_parameters.parameters or {}).items()
            },
            "previous_status": ctx.current_parameters.status,
            "turn_count": ctx.turn_count,
        }

    def clear(self, session_id: str) -> None:
        """Clear context for a session."""
        self.remove(session_id)


# Default context handler instance
_default_context_handler: Optional[ContextHandler] = None


def get_default_context_handler() -> ContextHandler:
    global _default_context_handler
    if _default_context_handler is None:
        _default_context_handler = ContextHandler()
    return _default_context_handler
