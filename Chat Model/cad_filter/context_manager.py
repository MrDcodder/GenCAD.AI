"""
Stage D: Context-aware classification.

Tracks conversation context per session so short follow-up queries (e.g.
"Change its height to 80 mm.") are classified relative to the previous CAD
intent rather than in isolation.

Does NOT blindly accept unrelated messages just because the previous turn was
CAD-related. Unrelated content in a follow-up is still flagged.
"""

from __future__ import annotations

import threading
import time
from collections import OrderedDict
from typing import Optional, Dict, Any, List

from .schemas import (
    ConversationContext,
    ClassificationLabel,
    StageSignal,
    ClassifierStage,
    FilterConfig,
)


class ContextManager:
    """Thread-safe per-session conversation context store."""

    def __init__(self, config: Optional[FilterConfig] = None, max_sessions: int = 500):
        self.config = config or FilterConfig()
        self.max_sessions = max_sessions
        self._sessions: "OrderedDict[str, ConversationContext]" = OrderedDict()
        self._lock = threading.RLock()

    # ------------------------------------------------------------------
    # Session lifecycle
    # ------------------------------------------------------------------
    def get_or_create(self, session_id: str) -> ConversationContext:
        with self._lock:
            if session_id in self._sessions:
                ctx = self._sessions[session_id]
                # Move to end (LRU)
                self._sessions.move_to_end(session_id)
                return ctx
            ctx = ConversationContext(session_id=session_id, turn_count=0)
            self._sessions[session_id] = ctx
            if len(self._sessions) > self.max_sessions:
                self._sessions.popitem(last=False)
            return ctx

    def get(self, session_id: str) -> Optional[ConversationContext]:
        with self._lock:
            return self._sessions.get(session_id)

    def remove(self, session_id: str) -> None:
        with self._lock:
            self._sessions.pop(session_id, None)

    # ------------------------------------------------------------------
    # Context update / retrieval for classification
    # ------------------------------------------------------------------
    def update_after_classification(
        self,
        session_id: str,
        classification: ClassificationLabel,
        intent: Optional[str] = None,
        component_type: Optional[str] = None,
        model_id: Optional[str] = None,
        parameters: Optional[Dict[str, Any]] = None,
    ) -> ConversationContext:
        """Record the outcome of a classification for future follow-ups."""
        ctx = self.get_or_create(session_id)
        ctx.turn_count += 1
        ctx.previous_classification = classification
        if intent is not None:
            ctx.previous_intent = intent
        if component_type is not None:
            ctx.previous_component_type = component_type
        if model_id is not None:
            ctx.previous_model_id = model_id
        if parameters is not None:
            ctx.previous_parameters = parameters or {}
        ctx.conversation_history.append(
            {
                "turn": ctx.turn_count,
                "classification": classification,
                "timestamp": time.time(),
            }
        )
        # Keep history bounded
        if len(ctx.conversation_history) > 20:
            ctx.conversation_history = ctx.conversation_history[-20:]
        with self._lock:
            self._sessions[session_id] = ctx
        return ctx

    def build_context_json(self, session_id: str) -> str:
        """Return a compact JSON string of relevant context for the semantic classifier."""
        import json

        ctx = self.get(session_id)
        if ctx is None or not self.config.enable_context_tracking:
            return "{}"
        relevant = {
            "previous_classification": ctx.previous_classification,
            "previous_intent": ctx.previous_intent,
            "previous_component_type": ctx.previous_component_type,
            "previous_model_id": ctx.previous_model_id,
            "previous_parameters": ctx.previous_parameters,
            "turn_count": ctx.turn_count,
        }
        return json.dumps(relevant, default=str)

    def is_follow_up(self, session_id: str) -> bool:
        """True if this session has a prior CAD turn to reference."""
        ctx = self.get(session_id)
        return bool(ctx and ctx.turn_count > 0)

    def previous_was_cad(self, session_id: str) -> bool:
        ctx = self.get(session_id)
        if not ctx or not ctx.previous_classification:
            return False
        cad_labels = {
            "CAD_DESIGN", "CAD_MODIFICATION", "CAD_KNOWLEDGE",
            "CAD_TROUBLESHOOTING", "ENGINEERING_PARAMETERS",
        }
        return ctx.previous_classification in cad_labels


class ContextSignal:
    """Builds a context-aware StageSignal from prior conversation state."""

    def __init__(self, context_manager: ContextManager):
        self.context_manager = context_manager

    def build(
        self,
        user_input: str,
        session_id: str,
        rule_signal: StageSignal,
    ) -> StageSignal:
        """Adjust the rule-based signal using conversation context.

        If the current input is a short follow-up and the previous turn was CAD,
        bias toward the previous classification. If the input is unrelated,
        keep the original signal but flag requires_context.
        """
        ctx = self.context_manager.get(session_id)
        is_follow_up = self.context_manager.is_follow_up(session_id)
        prev_was_cad = self.context_manager.previous_was_cad(session_id)

        adjusted_classification = rule_signal.classification
        adjusted_confidence = rule_signal.confidence
        requires_context = False
        reason = rule_signal.reason

        if is_follow_up and prev_was_cad:
            # Short, parameter-only follow-ups likely modify the previous model
            looks_like_modification = self._looks_like_modification(user_input)
            if looks_like_modification:
                adjusted_classification = ClassificationLabel("CAD_MODIFICATION")
                adjusted_confidence = min(0.85, rule_signal.confidence + 0.15)
                requires_context = True
                reason += " | Context: short follow-up after CAD turn -> CAD_MODIFICATION"
            else:
                requires_context = True
                reason += " | Context: follow-up after CAD turn; verified independently"

        return StageSignal(
            stage=ClassifierStage("context"),
            classification=adjusted_classification,
            confidence=round(adjusted_confidence, 3),
            detected_entities=rule_signal.detected_entities,
            detected_operations=rule_signal.detected_operations,
            detected_parameters=rule_signal.detected_parameters,
            reason=reason,
            requires_context=requires_context,
        )

    @staticmethod
    def _looks_like_modification(text: str) -> bool:
        import re
        modification_cues = [
            r"\bchange\b", r"\bmodify\b", r"\bupdate\b", r"\bresize\b",
            r"\bto\s+\d+\s*(mm|cm|m)\b", r"\bheight\b", r"\bwidth\b",
            r"\blength\b", r"\bdiameter\b", r"\bthickness\b",
        ]
        return any(re.search(cue, text, re.IGNORECASE) for cue in modification_cues)
