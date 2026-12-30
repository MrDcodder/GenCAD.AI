"""
Stage B: Rule-based CAD-domain detection.

Uses configurable dictionaries and compiled regex patterns (see config.py) to
detect geometric entities, operations, parameters, CAD terminology, and
non-CAD / unsupported signals.

Important: keyword matching alone does NOT determine the final classification.
It produces a weighted signal that the decision engine combines with the
semantic classifier.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Optional

from .schemas import (
    ClassificationLabel,
    DecisionLabel,
    StageSignal,
    ClassifierStage,
    FilterConfig,
)
from .config import (
    ENTITY_PATTERNS,
    OPERATION_PATTERNS,
    PARAMETER_PATTERNS,
    CAD_TERM_PATTERNS,
    NON_CAD_PATTERNS,
    UNSUPPORTED_CAD_PATTERNS,
    CAD_DOMAIN_SIGNALS,
    CAD_VERBS,
)


@dataclass
class RuleMatch:
    """A single rule match result."""
    category: str  # e.g. "entity", "operation", "parameter", "cad_term"
    key: str       # e.g. "cylinder", "diameter"
    text: str      # matched substring


@dataclass
class RuleSignal:
    """Aggregated rule-based signal."""
    classification: ClassificationLabel
    confidence: float
    matched_entities: list[str] = field(default_factory=list)
    matched_operations: list[str] = field(default_factory=list)
    matched_parameters: list[str] = field(default_factory=list)
    matched_cad_terms: list[str] = field(default_factory=list)
    matched_non_cad: list[str] = field(default_factory=list)
    matched_unsupported: list[str] = field(default_factory=list)
    cad_verb_count: int = 0
    cad_domain_signal_count: int = 0
    reason: str = ""


class RuleClassifier:
    """Rule-based CAD-domain classifier (Stage B)."""

    def __init__(self, config: Optional[FilterConfig] = None):
        self.config = config or FilterConfig()
        self._entity_patterns = ENTITY_PATTERNS
        self._operation_patterns = OPERATION_PATTERNS
        self._parameter_patterns = PARAMETER_PATTERNS
        self._cad_term_patterns = CAD_TERM_PATTERNS
        self._non_cad_patterns = NON_CAD_PATTERNS
        self._unsupported_cad_patterns = UNSUPPORTED_CAD_PATTERNS

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def classify(self, text: str, lowercase_text: str) -> RuleSignal:
        """Run rule-based detection on preprocessed text."""
        matches: list[RuleMatch] = []

        entities = self._scan(self._entity_patterns, lowercase_text, "entity")
        operations = self._scan(self._operation_patterns, lowercase_text, "operation")
        parameters = self._scan(self._parameter_patterns, lowercase_text, "parameter")
        cad_terms = self._scan(self._cad_term_patterns, lowercase_text, "cad_term")
        non_cad = self._scan(self._non_cad_patterns, lowercase_text, "non_cad")
        unsupported = self._scan(self._unsupported_cad_patterns, lowercase_text, "unsupported_cad")

        matches.extend(entities)
        matches.extend(operations)
        matches.extend(parameters)
        matches.extend(cad_terms)
        matches.extend(non_cad)
        matches.extend(unsupported)

        cad_verb_count = self._count_cad_verbs(lowercase_text)
        cad_domain_signal_count = self._count_cad_domain_signals(lowercase_text)

        signal = self._aggregate(
            entities=entities,
            operations=operations,
            parameters=parameters,
            cad_terms=cad_terms,
            non_cad=non_cad,
            unsupported=unsupported,
            cad_verb_count=cad_verb_count,
            cad_domain_signal_count=cad_domain_signal_count,
            full_text=lowercase_text,
        )
        return signal

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _scan(
        self,
        patterns: dict[str, re.Pattern],
        text: str,
        category: str,
    ) -> list[RuleMatch]:
        matches: list[RuleMatch] = []
        for key, pattern in patterns.items():
            for m in pattern.finditer(text):
                matches.append(
                    RuleMatch(category=category, key=key, text=m.group(0))
                )
        return matches

    def _count_cad_verbs(self, text: str) -> int:
        count = 0
        for verb in CAD_VERBS:
            if re.search(rf"\b{re.escape(verb)}\b", text):
                count += 1
        return count

    def _count_cad_domain_signals(self, text: str) -> int:
        count = 0
        for sig in CAD_DOMAIN_SIGNALS:
            if re.search(rf"\b{re.escape(sig)}\b", text):
                count += 1
        return count

    def _aggregate(
        self,
        entities: list[RuleMatch],
        operations: list[RuleMatch],
        parameters: list[RuleMatch],
        cad_terms: list[RuleMatch],
        non_cad: list[RuleMatch],
        unsupported: list[RuleMatch],
        cad_verb_count: int,
        cad_domain_signal_count: int,
        full_text: str,
    ) -> RuleSignal:
        """Aggregate raw matches into a classification signal.

        Confidence is heuristic and based on signal density, not a calibrated
        probability. The decision engine treats it as one input among several.
        """
        entity_keys = sorted({m.key for m in entities})
        operation_keys = sorted({m.key for m in operations})
        parameter_keys = sorted({m.key for m in parameters})
        cad_term_keys = sorted({m.key for m in cad_terms})
        non_cad_keys = sorted({m.key for m in non_cad})
        unsupported_keys = sorted({m.key for m in unsupported})

        cad_core_signal_count = (
            len(entity_keys)
            + len(operation_keys)
            + len(parameter_keys)
            + len(cad_term_keys)
        )
        cad_support_signal_count = min(cad_verb_count, 3) + min(cad_domain_signal_count, 3)
        cad_signal_count = cad_core_signal_count + cad_support_signal_count

        non_cad_signal_count = len(non_cad_keys)
        unsupported_signal_count = len(unsupported_keys)

        # Determine preliminary classification.
        # Core CAD signals (entities/operations/parameters/terms) are decisive.
        # Support signals (verbs/domain words) alone are not enough to override
        # a non-CAD signal.
        if unsupported_signal_count > 0:
            classification = ClassificationLabel("UNSUPPORTED_CAD")
        elif non_cad_signal_count > 0 and cad_core_signal_count == 0:
            classification = ClassificationLabel("NON_CAD")
        elif cad_core_signal_count > 0:
            # Distinguish design vs modification vs knowledge vs parameters
            classification = self._infer_cad_subtype(
                operation_keys, parameter_keys, cad_verb_count,
                text_matches=entities + operations, full_text=full_text,
            )
        elif cad_support_signal_count > 0 and non_cad_signal_count == 0:
            # Weak CAD-flavoured signal but no concrete CAD entity/operation
            classification = ClassificationLabel("AMBIGUOUS")
        else:
            classification = ClassificationLabel("AMBIGUOUS")

        # Confidence heuristic. Core signals weigh more than support signals.
        total_signals = cad_signal_count + non_cad_signal_count + unsupported_signal_count
        if total_signals == 0:
            confidence = 0.15
        else:
            cad_ratio = cad_signal_count / max(total_signals, 1)
            core_weight = 0.70 if cad_core_signal_count > 0 else 0.25
            confidence = min(
                0.95,
                core_weight + 0.50 * cad_ratio + 0.10 * min(cad_signal_count, 5) / 5,
            )

        # Cap confidence for keyword-only signal (not decisive)
        confidence = min(confidence, 0.80)

        reason_parts: list[str] = []
        if entity_keys:
            reason_parts.append(f"entities: {', '.join(entity_keys)}")
        if operation_keys:
            reason_parts.append(f"operations: {', '.join(operation_keys)}")
        if parameter_keys:
            reason_parts.append(f"parameters: {', '.join(parameter_keys)}")
        if cad_term_keys:
            reason_parts.append(f"cad_terms: {', '.join(cad_term_keys)}")
        if non_cad_keys:
            reason_parts.append(f"non_cad: {', '.join(non_cad_keys)}")
        if unsupported_keys:
            reason_parts.append(f"unsupported: {', '.join(unsupported_keys)}")
        if not reason_parts:
            reason_parts.append("no strong keyword signals")

        return RuleSignal(
            classification=classification,
            confidence=round(confidence, 3),
            matched_entities=entity_keys,
            matched_operations=operation_keys,
            matched_parameters=parameter_keys,
            matched_cad_terms=cad_term_keys,
            matched_non_cad=non_cad_keys,
            matched_unsupported=unsupported_keys,
            cad_verb_count=cad_verb_count,
            cad_domain_signal_count=cad_domain_signal_count,
            reason="; ".join(reason_parts),
        )

    def _infer_cad_subtype(
        self,
        operation_keys: list[str],
        parameter_keys: list[str],
        cad_verb_count: int,
        text_matches: list[RuleMatch],
        full_text: str,
    ) -> ClassificationLabel:
        """Infer CAD sub-type from rule signals and full input text."""
        joined_ops = " ".join(operation_keys)
        matched_text = " ".join(m.text for m in text_matches)
        # Check both matched keywords and the full input text for intent verbs
        searchable = (joined_ops + " " + matched_text + " " + full_text).lower()

        # Modification signals
        modification_verbs = {"modify", "change", "alter", "update", "edit", "resize"}
        if any(v in searchable for v in modification_verbs):
            return ClassificationLabel("CAD_MODIFICATION")

        # Troubleshooting signals
        troubleshooting = {"troubleshoot", "fix", "repair", "debug", "error", "fail", "broken", "failed"}
        if any(v in searchable for v in troubleshooting):
            return ClassificationLabel("CAD_TROUBLESHOOTING")

        # Knowledge signals
        knowledge = {"what is", "how to", "explain", "concept", "difference between", "what are"}
        if any(k in searchable for k in knowledge):
            return ClassificationLabel("CAD_KNOWLEDGE")

        # Engineering parameters (parameter-heavy, no create/modify verb)
        create_verbs = {"create", "make", "build", "design", "model", "draw", "generate"}
        has_create = any(v in searchable for v in create_verbs)
        if len(parameter_keys) >= 2 and not has_create:
            return ClassificationLabel("ENGINEERING_PARAMETERS")

        # Default to CAD_DESIGN for creation-oriented CAD signal
        return ClassificationLabel("CAD_DESIGN")

    def to_stage_signal(self, rule_signal: RuleSignal) -> StageSignal:
        """Convert RuleSignal to a StageSignal for the decision engine."""
        return StageSignal(
            stage=ClassifierStage("rule"),
            classification=rule_signal.classification,
            confidence=rule_signal.confidence,
            detected_entities=rule_signal.matched_entities,
            detected_operations=rule_signal.matched_operations,
            detected_parameters=rule_signal.matched_parameters,
            reason=rule_signal.reason,
            requires_context=False,
        )
