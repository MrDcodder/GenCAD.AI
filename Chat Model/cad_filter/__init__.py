"""
CAD-Domain Filtering System for GenCAD.AI

A lightweight, context-aware hybrid filter that classifies incoming user queries
and ensures only supported CAD-domain requests reach the main Qwen2.5-Coder-7B
parameter-extraction pipeline.

Architecture (hybrid, staged):
  Stage A  Input preprocessing
  Stage B  Rule-based detection (configurable dictionaries/patterns)
  Stage C  Semantic intent classification (Qwen via llama.cpp)
  Stage D  Context-aware follow-up handling
  Stage E  Decision engine (confidence-based, explicit disagreement handling)

Design priorities:
- Reliability and modularity
- Low computational overhead (no extra large model)
- Easy integration before parameter extraction
- Safe fallback behaviour on failure
"""

from __future__ import annotations

from .schemas import (
    ClassificationLabel,
    DecisionLabel,
    ClassifierOutput,
    FilterResult,
    FilterDecision,
    EntitySpan,
    ClassifierStage,
)
from .filter_service import CadFilterService, classify

__all__ = [
    "ClassificationLabel",
    "DecisionLabel",
    "ClassifierOutput",
    "FilterResult",
    "FilterDecision",
    "EntitySpan",
    "ClassifierStage",
    "CadFilterService",
    "classify",
]

__version__ = "1.0.0"
