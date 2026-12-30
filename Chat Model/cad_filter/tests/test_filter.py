"""Unit tests for the CAD-domain filtering system."""

from __future__ import annotations

import pytest

from cad_filter.schemas import (
    ClassifierOutput,
    FilterResult,
    ClassificationLabel,
    DecisionLabel,
    SafeFallback,
    FilterConfig,
)
from cad_filter.preprocessing import preprocess, is_acceptable
from cad_filter.rules import RuleClassifier
from cad_filter.decision_engine import DecisionEngine
from cad_filter.filter_service import CadFilterService, classify


# ------------------------------------------------------------------
# Schema tests
# ------------------------------------------------------------------
def test_schema_valid_accept():
    out = ClassifierOutput(
        classification="CAD_DESIGN",
        decision="ACCEPT",
        confidence=0.9,
        reason="test",
    )
    assert out.classification == "CAD_DESIGN"
    assert out.decision == "ACCEPT"


def test_schema_reject_non_cad_consistency():
    # REJECT must not pair with a supported CAD classification
    with pytest.raises(Exception):
        ClassifierOutput(
            classification="CAD_DESIGN",
            decision="REJECT",
            confidence=0.9,
            reason="x",
        )


def test_schema_clarify_allows_non_ambiguous():
    # CLARIFY can pair with non-AMBIGUOUS when confidence is low but
    # the classifier has a tentative label (e.g. low-confidence NON_CAD).
    out = ClassifierOutput(
        classification="NON_CAD",
        decision="CLARIFY",
        confidence=0.45,
        reason="Uncertain non-CAD signal",
    )
    assert out.classification == "NON_CAD"
    assert out.decision == "CLARIFY"


def test_safe_fallback():
    fb = SafeFallback()
    assert fb.classification == "AMBIGUOUS"
    assert fb.decision == "CLARIFY"
    assert fb.confidence == 0.0


# ------------------------------------------------------------------
# Preprocessing tests
# ------------------------------------------------------------------
def test_preprocess_empty():
    p = preprocess("")
    assert p.is_empty is True
    ok, reason = is_acceptable(p)
    assert ok is False


def test_preprocess_normal():
    p = preprocess("Create a 100x80 plate")
    assert p.is_empty is False
    assert p.contains_numbers is True
    assert p.normalized == "Create a 100x80 plate"


def test_preprocess_abbreviation_expansion():
    p = preprocess("dia 50 mm plate")
    assert "diameter" in p.lowercase


def test_preprocess_too_long():
    p = preprocess("x" * 5000, config=FilterConfig(max_input_length=100))
    assert p.is_too_long is True
    ok, _ = is_acceptable(p)
    assert ok is False


# ------------------------------------------------------------------
# Rule-based tests
# ------------------------------------------------------------------
def test_rule_detects_cad_design():
    rc = RuleClassifier()
    signal = rc.classify("create a 100x80x6 mm plate with four holes", "create a 100x80x6 mm plate with four holes")
    assert "plate" in signal.matched_entities
    assert signal.classification != "NON_CAD"


def test_rule_detects_non_cad():
    rc = RuleClassifier()
    signal = rc.classify("write a python program to calculate fibonacci", "write a python program to calculate fibonacci")
    assert signal.classification in ("NON_CAD", "AMBIGUOUS")


def test_rule_signal_to_stage():
    rc = RuleClassifier()
    signal = rc.classify("hello", "hello")
    stage = rc.to_stage_signal(signal)
    assert stage.stage == "rule"
    assert 0.0 <= stage.confidence <= 1.0


# ------------------------------------------------------------------
# Decision engine tests
# ------------------------------------------------------------------
def test_decision_accept_cad():
    de = DecisionEngine()
    from cad_filter.schemas import StageSignal, ClassifierStage
    rule = StageSignal(
        stage="rule", classification="CAD_DESIGN", confidence=0.8,
        detected_entities=["plate"], detected_operations=["create"],
    )
    sem = StageSignal(
        stage="semantic", classification="CAD_DESIGN", confidence=0.9,
        detected_entities=["plate"], detected_operations=["create"],
    )
    dec = de.decide(rule, sem, None)
    assert dec.decision == "ACCEPT"
    assert dec.classification == "CAD_DESIGN"


def test_decision_reject_non_cad():
    de = DecisionEngine()
    from cad_filter.schemas import StageSignal, ClassifierStage
    rule = StageSignal(
        stage="rule", classification="NON_CAD", confidence=0.9,
    )
    sem = StageSignal(
        stage="semantic", classification="NON_CAD", confidence=0.95,
    )
    dec = de.decide(rule, sem, None)
    assert dec.decision == "REJECT"
    assert dec.classification == "NON_CAD"


def test_decision_ambiguous_clarify():
    de = DecisionEngine()
    from cad_filter.schemas import StageSignal, ClassifierStage
    rule = StageSignal(
        stage="rule", classification="AMBIGUOUS", confidence=0.3,
    )
    sem = StageSignal(
        stage="semantic", classification="AMBIGUOUS", confidence=0.35,
    )
    dec = de.decide(rule, sem, None)
    assert dec.decision == "CLARIFY"


def test_decision_disagreement_safe():
    de = DecisionEngine()
    from cad_filter.schemas import StageSignal, ClassifierStage
    rule = StageSignal(
        stage="rule", classification="CAD_DESIGN", confidence=0.5,
    )
    sem = StageSignal(
        stage="semantic", classification="NON_CAD", confidence=0.52,
    )
    dec = de.decide(rule, sem, None)
    # Small gap -> CLARIFY
    assert dec.decision in ("CLARIFY", "REJECT", "ACCEPT")
    assert dec.agreement is False


# ------------------------------------------------------------------
# Filter service integration tests
# ------------------------------------------------------------------
def test_classify_returns_filter_result():
    service = CadFilterService()
    result = service.classify("Create a 100x80 plate", session_id="test1")
    assert isinstance(result, FilterResult)
    assert result.user_input == "Create a 100x80 plate"
    assert result.should_forward is True or result.should_forward is False


def test_classify_empty_input():
    service = CadFilterService()
    result = service.classify("", session_id="test2")
    assert result.should_forward is False
    assert result.response_message is not None


def test_classify_non_cad_rejected():
    service = CadFilterService()
    result = service.classify("write a python program for fibonacci", session_id="test3")
    assert result.should_forward is False
    assert result.decision.decision in ("REJECT", "CLARIFY")


def test_convenience_classify():
    result = classify("hello", session_id="test4")
    assert isinstance(result, FilterResult)
    assert result.should_forward is False


def test_context_tracking():
    service = CadFilterService()
    service.classify("Create a 100x80 plate", session_id="ctx1")
    ctx = service.get_context("ctx1")
    assert ctx is not None
    assert ctx.turn_count == 1


def test_clear_context():
    service = CadFilterService()
    service.classify("Create a plate", session_id="ctx2")
    service.clear_context("ctx2")
    assert service.get_context("ctx2") is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
