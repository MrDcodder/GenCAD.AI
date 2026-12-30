"""
Stage E: Classification decision engine.

COMBINES rule-based and semantic signals with confidence-based logic.
SUPPORTS EARLY EXIT: when rule-based confidence is high enough, the semantic
LLM is never called (zero token consumption).

Decisions:
- ACCEPT: forward to main LLM
- REJECT: return domain restriction message
- CLARIFY: ask user for clarification
- UNSUPPORTED: explain unsupported CAD capability
"""

from __future__ import annotations

from typing import Optional, Tuple

from .schemas import (
    ClassificationLabel,
    DecisionLabel,
    ClassifierOutput,
    StageSignal,
    FilterDecision,
    FilterResult,
    FilterConfig,
    SafeFallback,
)
from .responses import response_for_decision


class DecisionEngine:
    """Combines classifier signals into a final filter decision."""

    def __init__(self, config: Optional[FilterConfig] = None):
        self.config = config or FilterConfig()

    # ------------------------------------------------------------------
    # Public API - two-tier decision
    # ------------------------------------------------------------------
    def decide(
        self,
        rule_signal: StageSignal,
        semantic_signal: Optional[StageSignal],
        context_signal: Optional[StageSignal],
        preprocessed_too_long: bool = False,
        preprocessed_empty: bool = False,
        allow_early_exit: bool = True,
    ) -> FilterDecision:
        """Produce the final FilterDecision from all stage signals.

        If allow_early_exit and the rule signal alone is high-confidence,
        the semantic LLM is skipped (semantic_signal will be None).
        """
        # Empty / too-long inputs are safe-rejected (zero tokens)
        if preprocessed_empty:
            return self._safe_decision(
                ClassificationLabel("NON_CAD"),
                DecisionLabel("REJECT"),
                1.0,
                "Empty input provided.",
                fallback_used=True,
            )
        if preprocessed_too_long:
            return self._safe_decision(
                ClassificationLabel("NON_CAD"),
                DecisionLabel("REJECT"),
                1.0,
                "Input exceeds maximum length.",
                fallback_used=True,
            )

        # --- TIER 1: Rule-based early exit (ZERO tokens) ---
        if allow_early_exit and semantic_signal is None:
            return self._decide_rule_only(rule_signal, context_signal)

        # --- TIER 2: Semantic available; combine signals ---
        if semantic_signal is None:
            # Semantic failed/unavailable; fall back to rule only
            return self._decide_rule_only(rule_signal, context_signal, fallback_used=True)

        # Determine agreement
        agreement = rule_signal.classification == semantic_signal.classification

        # Weighted confidence: semantic primary when confident, else rule
        semantic_conf = semantic_signal.confidence
        rule_conf = rule_signal.confidence
        context_conf = context_signal.confidence if context_signal else 0.0

        if semantic_conf >= self.config.semantic_high_confidence:
            primary = semantic_signal
            secondary = rule_signal
        elif rule_conf >= self.config.semantic_high_confidence:
            primary = rule_signal
            secondary = semantic_signal
        else:
            primary = semantic_signal if semantic_conf >= rule_conf else rule_signal
            secondary = rule_signal if primary is semantic_signal else semantic_signal

        # Explicit disagreement handling
        if not agreement:
            return self._handle_disagreement(
                rule_signal, semantic_signal, context_signal
            )

        # Both agree - combine
        combined_confidence = self._combine_confidence(
            primary.confidence, secondary.confidence, context_conf
        )

        classification = primary.classification
        decision = self._map_classification_to_decision(
            classification, combined_confidence, agreement
        )

        reason = (
            f"Rule: {rule_signal.reason}. "
            f"Semantic: {semantic_signal.reason}. "
            f"Agreement: {agreement}."
        )

        return FilterDecision(
            decision=decision,
            classification=classification,
            confidence=round(combined_confidence, 3),
            reason=reason,
            rule_signal=rule_signal,
            semantic_signal=semantic_signal,
            context_signal=context_signal,
            agreement=agreement,
            fallback_used=False,
        )

    # ------------------------------------------------------------------
    # Tier 1: rule-only early exit
    # ------------------------------------------------------------------
    def _decide_rule_only(
        self,
        rule_signal: StageSignal,
        context_signal: Optional[StageSignal],
        fallback_used: bool = False,
    ) -> FilterDecision:
        """Decide using rule-based signal alone. No LLM tokens consumed."""
        conf = rule_signal.confidence
        classification = rule_signal.classification
        reason = f"Rule-only (early exit): {rule_signal.reason}"

        # Context can nudge a low-confidence rule signal
        if context_signal and context_signal.confidence > conf:
            conf = context_signal.confidence
            classification = context_signal.classification
            reason += f" | Context nudge: {context_signal.reason}"

        decision = self._map_classification_to_decision(
            classification, conf, agreement=True
        )

        return FilterDecision(
            decision=decision,
            classification=classification,
            confidence=round(conf, 3),
            reason=reason,
            rule_signal=rule_signal,
            semantic_signal=None,
            context_signal=context_signal,
            agreement=True,
            fallback_used=fallback_used,
        )

    # ------------------------------------------------------------------
    # Disagreement handling
    # ------------------------------------------------------------------
    def _handle_disagreement(
        self,
        rule_signal: StageSignal,
        semantic_signal: StageSignal,
        context_signal: Optional[StageSignal],
    ) -> FilterDecision:
        """Handle explicit disagreement between rule and semantic signals."""
        rule_cad = rule_signal.classification != ClassificationLabel("NON_CAD")
        sem_cad = semantic_signal.classification != ClassificationLabel("NON_CAD")

        if rule_cad != sem_cad:
            higher = (
                rule_signal
                if rule_signal.confidence >= semantic_signal.confidence
                else semantic_signal
            )
            gap = abs(rule_signal.confidence - semantic_signal.confidence)
            if gap < 0.20:
                return FilterDecision(
                    decision=DecisionLabel("CLARIFY"),
                    classification=ClassificationLabel("AMBIGUOUS"),
                    confidence=round(max(higher.confidence, 0.35), 3),
                    reason=(
                        f"Disagreement: rule={rule_signal.classification} "
                        f"({rule_signal.confidence}), semantic={semantic_signal.classification} "
                        f"({semantic_signal.confidence}). "
                        f"Rule: {rule_signal.reason}. Semantic: {semantic_signal.reason}."
                    ),
                    rule_signal=rule_signal,
                    semantic_signal=semantic_signal,
                    context_signal=context_signal,
                    agreement=False,
                    fallback_used=False,
                )
            decision = self._map_classification_to_decision(
                higher.classification, higher.confidence, agreement=False
            )
            return FilterDecision(
                decision=decision,
                classification=higher.classification,
                confidence=round(higher.confidence, 3),
                reason=(
                    f"Disagreement resolved by higher confidence: {higher.classification} "
                    f"({higher.confidence}). Rule: {rule_signal.reason}. "
                    f"Semantic: {semantic_signal.reason}."
                ),
                rule_signal=rule_signal,
                semantic_signal=semantic_signal,
                context_signal=context_signal,
                agreement=False,
                fallback_used=False,
            )

        # Same CAD/non-CAD side but different sub-label
        if semantic_signal.confidence >= self.config.semantic_high_confidence:
            decision = self._map_classification_to_decision(
                semantic_signal.classification, semantic_signal.confidence, agreement=False
            )
            return FilterDecision(
                decision=decision,
                classification=semantic_signal.classification,
                confidence=round(semantic_signal.confidence, 3),
                reason=(
                    f"Sub-label disagreement, semantic trusted: {semantic_signal.reason}. "
                    f"Rule: {rule_signal.reason}."
                ),
                rule_signal=rule_signal,
                semantic_signal=semantic_signal,
                context_signal=context_signal,
                agreement=False,
                fallback_used=False,
        )

        conf = rule_signal.confidence * 0.85
        decision = self._map_classification_to_decision(
            rule_signal.classification, conf, agreement=False
        )
        return FilterDecision(
            decision=decision,
            classification=rule_signal.classification,
            confidence=round(conf, 3),
            reason=(
                f"Low-confidence disagreement; rule used: {rule_signal.reason}. "
                f"Semantic: {semantic_signal.reason}."
            ),
            rule_signal=rule_signal,
            semantic_signal=semantic_signal,
            context_signal=context_signal,
            agreement=False,
            fallback_used=False,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _combine_confidence(
        primary: float, secondary: float, context: float
    ) -> float:
        combined = primary * 0.6 + secondary * 0.3
        if context > 0:
            combined = combined * 0.9 + context * 0.1
        return min(0.99, max(0.0, combined))

    def _map_classification_to_decision(
        self,
        classification: ClassificationLabel,
        confidence: float,
        agreement: bool,
    ) -> DecisionLabel:
        if classification == ClassificationLabel("UNSUPPORTED_CAD"):
            return DecisionLabel("UNSUPPORTED")

        if classification == ClassificationLabel("NON_CAD"):
            return DecisionLabel("REJECT")

        if classification == ClassificationLabel("AMBIGUOUS"):
            return DecisionLabel("CLARIFY")

        if classification in (
            "CAD_DESIGN", "CAD_MODIFICATION", "CAD_KNOWLEDGE",
            "CAD_TROUBLESHOOTING", "ENGINEERING_PARAMETERS",
        ):
            if confidence >= self.config.accept_high_confidence and agreement:
                return DecisionLabel("ACCEPT")
            if confidence >= self.config.accept_high_confidence and not agreement:
                return DecisionLabel("CLARIFY")
            if confidence >= self.config.ambiguous_confidence:
                return DecisionLabel("CLARIFY")
            return DecisionLabel("CLARIFY")

        return DecisionLabel("CLARIFY")

    @staticmethod
    def _safe_decision(
        classification: ClassificationLabel,
        decision: DecisionLabel,
        confidence: float,
        reason: str,
        fallback_used: bool = True,
    ) -> FilterDecision:
        return FilterDecision(
            decision=decision,
            classification=classification,
            confidence=confidence,
            reason=reason,
            rule_signal=None,
            semantic_signal=None,
            context_signal=None,
            agreement=True,
            fallback_used=fallback_used,
        )

    # ------------------------------------------------------------------
    # Result assembly
    # ------------------------------------------------------------------
    def build_result(
        self,
        user_input: str,
        normalized_input: str,
        decision: FilterDecision,
        output: ClassifierOutput,
    ) -> FilterResult:
        should_forward = decision.decision == DecisionLabel("ACCEPT")
        response_message = None
        if not should_forward:
            response_message = response_for_decision(
                decision.decision, decision.classification
            )

        return FilterResult(
            user_input=user_input,
            normalized_input=normalized_input,
            decision=decision,
            output=output,
            should_forward=should_forward,
            response_message=response_message,
            requires_context=output.requires_context,
            clarification_required=output.clarification_required,
        )
