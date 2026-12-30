"""
Stage E (top-level): CAD filter service — TOKEN-OPTIMIZED.

Public interface:

    from cad_filter import CadFilterService, classify

    result = cad_filter_service.classify(
        user_input=user_query,
        session_id="user_123",
    )

    if result.should_forward:
        # forward to Qwen parameter extraction
    else:
        # return result.response_message to the user

TOKEN-OPTIMIZATION STRATEGY:
- Tier 1: Rule-based detection only (ZERO tokens). Early accept/reject when confident.
- Tier 2: Semantic Qwen classification ONLY when rule signal is ambiguous/low confidence.
- Result cache: identical inputs within a session skip all classification.
- Compact context: only previous classification + component type sent to LLM.
"""

from __future__ import annotations

import hashlib
import logging
import time
from typing import Optional, Any, Dict

from .schemas import (
    FilterResult,
    ClassifierOutput,
    FilterDecision,
    FilterConfig,
    SafeFallback,
    StageSignal,
    ClassifierStage,
    ClassificationLabel,
)
from .preprocessing import preprocess, is_acceptable, PreprocessedInput
from .rules import RuleClassifier, RuleSignal
from .semantic_classifier import SemanticClassifier
from .context_manager import ContextManager, ContextSignal
from .decision_engine import DecisionEngine

logger = logging.getLogger("cad_filter.filter_service")


class CadFilterService:
    """Orchestrates all filter stages with token-optimized two-tier execution."""

    def __init__(
        self,
        model_manager: Optional[Any] = None,
        config: Optional[FilterConfig] = None,
    ):
        self.config = config or FilterConfig()
        self.rule_classifier = RuleClassifier(config=self.config)
        self.semantic_classifier = SemanticClassifier(
            model_manager=model_manager, config=self.config
        )
        self.context_manager = ContextManager(config=self.config)
        self.context_signal_builder = ContextSignal(self.context_manager)
        self.decision_engine = DecisionEngine(config=self.config)

        # Result cache: {cache_key: FilterResult} — skips re-classification
        self._cache: Dict[str, FilterResult] = {}
        self._cache_max = 1000

        # Token telemetry
        self._tokens_skipped_rule_only = 0
        self._tokens_skipped_cache = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def classify(
        self,
        user_input: str,
        session_id: str = "default",
        conversation_context: Optional[Dict[str, Any]] = None,
        force_semantic: bool = False,
    ) -> FilterResult:
        """Classify a user query with token-optimized two-tier execution.

        Args:
            user_input: Raw user query text.
            session_id: Conversation session identifier (for context tracking).
            conversation_context: Optional external context to merge.
            force_semantic: If True, always call semantic LLM (bypass early exit).

        Returns:
            FilterResult with should_forward flag and optional response_message.
        """
        start = time.perf_counter()

        # --- Result cache check (ZERO tokens, ZERO compute) ---
        cache_key = self._cache_key(user_input, session_id)
        if cache_key in self._cache:
            cached = self._cache[cache_key]
            self._tokens_skipped_cache += 1
            logger.debug("CAD filter cache HIT: %r", user_input[:60])
            return cached

        # Stage A: Preprocessing
        preprocessed = preprocess(user_input, config=self.config)
        ok, reason = is_acceptable(preprocessed)

        if not ok:
            output = SafeFallback()
            output.reason = reason or "Input not acceptable."
            decision = self.decision_engine._safe_decision(  # type: ignore[attr-defined]
                output.classification,
                output.decision,
                output.confidence,
                output.reason,
                fallback_used=True,
            )
        else:
            # Stage B: Rule-based detection (ZERO tokens)
            rule_signal = self._run_rule_stage(preprocessed)

            # --- TIER 1 early exit decision ---
            # If rule confidence is high enough, skip LLM entirely.
            rule_conf = rule_signal.confidence
            early_exit_threshold = self.config.accept_high_confidence  # 0.70 default
            can_early_exit = (
                not force_semantic
                and (
                    rule_conf >= early_exit_threshold
                    or rule_signal.classification == ClassificationLabel("NON_CAD")
                    and rule_conf >= 0.55
                )
            )

            if can_early_exit:
                # Zero tokens consumed
                self._tokens_skipped_rule_only += 1
                self.semantic_classifier.record_tokens_saved(280)
                decision = self.decision_engine.decide(
                    rule_signal=rule_signal,
                    semantic_signal=None,
                    context_signal=None,
                    preprocessed_too_long=preprocessed.is_too_long,
                    preprocessed_empty=preprocessed.is_empty,
                    allow_early_exit=True,
                )
                output = self._decision_to_output(decision)
            else:
                # --- TIER 2: Semantic classification (tokens consumed) ---
                semantic_output = self._run_semantic_stage(
                    preprocessed, conversation_context or {}
                )
                semantic_signal = (
                    self.semantic_classifier.to_stage_signal(semantic_output)
                    if semantic_output
                    else None
                )

                # Stage D: Context-aware adjustment
                context_signal = self.context_signal_builder.build(
                    preprocessed.lowercase, session_id, rule_signal
                )

                # Stage E: Decision engine (combines rule + semantic + context)
                decision = self.decision_engine.decide(
                    rule_signal=rule_signal,
                    semantic_signal=semantic_signal,
                    context_signal=context_signal,
                    preprocessed_too_long=preprocessed.is_too_long,
                    preprocessed_empty=preprocessed.is_empty,
                    allow_early_exit=True,
                )
                output = self._decision_to_output(decision)

                # Track tokens consumed vs saved
                self.semantic_classifier.record_tokens_saved(
                    self._estimate_tokens_skipped(semantic_output is not None)
                )

            # Update conversation context after classification
            if self.config.enable_context_tracking:
                self.context_manager.update_after_classification(
                    session_id=session_id,
                    classification=decision.classification,
                    intent=decision.classification,
                    component_type=self._infer_component(preprocessed.lowercase),
                    parameters={},
                )

        latency_ms = (time.perf_counter() - start) * 1000
        if self.config.log_classifications:
            logger.info(
                "CAD filter | input=%r | decision=%s | classification=%s | "
                "confidence=%.2f | agreement=%s | latency=%.1fms | semantic=%s",
                user_input[:80],
                decision.decision,
                decision.classification,
                decision.confidence,
                decision.agreement,
                latency_ms,
                decision.semantic_signal is not None,
            )

        result = self.decision_engine.build_result(
            user_input=user_input,
            normalized_input=preprocessed.normalized,
            decision=decision,
            output=output,
        )

        # Store in cache
        if len(self._cache) >= self._cache_max:
            self._cache.pop(next(iter(self._cache)))
        self._cache[cache_key] = result

        return result

    # ------------------------------------------------------------------
    # Stage runners
    # ------------------------------------------------------------------
    def _run_rule_stage(self, preprocessed: PreprocessedInput):
        rule_signal = self.rule_classifier.classify(
            preprocessed.normalized, preprocessed.lowercase
        )
        return self.rule_classifier.to_stage_signal(rule_signal)

    def _run_semantic_stage(
        self,
        preprocessed: PreprocessedInput,
        external_context: Dict[str, Any],
    ) -> Optional[ClassifierOutput]:
        if not self.semantic_classifier.is_available():
            return None
        context_json = self.context_manager.build_context_json("default")
        if external_context:
            import json as _json
            try:
                merged = {**_json.loads(context_json), **external_context}
                context_json = _json.dumps(merged)
            except Exception:
                pass
        return self.semantic_classifier.classify(
            preprocessed.normalized, context_json=context_json
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _cache_key(user_input: str, session_id: str) -> str:
        h = hashlib.sha256(
            f"{session_id}:{user_input.strip().lower()}".encode("utf-8")
        ).hexdigest()[:16]
        return h

    @staticmethod
    def _decision_to_output(decision: FilterDecision) -> ClassifierOutput:
        return ClassifierOutput(
            classification=decision.classification,
            decision=decision.decision,
            confidence=decision.confidence,
            reason=decision.reason,
            detected_entities=(decision.rule_signal.detected_entities
                               if decision.rule_signal else []),
            detected_operations=(decision.rule_signal.detected_operations
                                 if decision.rule_signal else []),
            detected_parameters=(decision.rule_signal.detected_parameters
                                 if decision.rule_signal else []),
            requires_context=decision.context_signal.requires_context
            if decision.context_signal else False,
            clarification_required=(decision.decision == "CLARIFY"),
        )

    @staticmethod
    def _estimate_tokens_skipped(semantic_was_called: bool) -> int:
        """Estimate tokens saved by early-exit vs a full LLM call."""
        # A full classification call: ~200 tokens prompt + ~80 tokens output ≈ 280
        # Rule-only: 0 tokens
        return 0 if semantic_was_called else 280

    @staticmethod
    def _infer_component(text: str) -> Optional[str]:
        import re
        for comp in ("plate", "bracket", "shaft", "cylinder", "box", "cone",
                     "sphere", "prism"):
            if re.search(rf"\b{comp}\b", text):
                return comp
        return None

    def get_context(self, session_id: str):
        return self.context_manager.get(session_id)

    def clear_context(self, session_id: str) -> None:
        self.context_manager.remove(session_id)

    def clear_cache(self) -> None:
        self._cache.clear()

    def stats(self) -> dict[str, Any]:
        """Return token-usage telemetry."""
        return {
            "cache_size": len(self._cache),
            "rule_only_decisions": self._tokens_skipped_rule_only,
            "cache_hits": self._tokens_skipped_cache,
            "semantic_stats": self.semantic_classifier.stats(),
        }


# ------------------------------------------------------------------
# Module-level convenience function
# ------------------------------------------------------------------
_default_service: Optional[CadFilterService] = None


def get_default_service(
    model_manager: Optional[Any] = None,
) -> CadFilterService:
    """Return a singleton CadFilterService (lazy initialised)."""
    global _default_service
    if _default_service is None:
        _default_service = CadFilterService(model_manager=model_manager)
    return _default_service


def classify(
    user_input: str,
    session_id: str = "default",
    conversation_context: Optional[Dict[str, Any]] = None,
    model_manager: Optional[Any] = None,
    force_semantic: bool = False,
) -> FilterResult:
    """Convenience wrapper around CadFilterService.classify."""
    service = get_default_service(model_manager)
    return service.classify(
        user_input=user_input,
        session_id=session_id,
        conversation_context=conversation_context,
        force_semantic=force_semantic,
    )
