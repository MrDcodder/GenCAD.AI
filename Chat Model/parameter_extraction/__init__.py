"""
Engineering Parameter Extraction Module for GenCAD.AI

Converts natural-language mechanical component descriptions into structured,
machine-readable engineering parameters using the existing Qwen2.5-Coder-7B
LLM via llama.cpp.

Pipeline position (after CAD Domain Filter):

User Input
  ↓
CAD Domain Filter  (ACCEPT required)
  ↓
Parameter Extraction  (this module)
  ↓
Structured JSON → Pydantic Validation → Engineering Validation → CAD Planning

Design priorities:
- Deterministic outputs (low temperature)
- Engineering consistency (Pydantic + engineering checks)
- Modular architecture (reusable, testable modules)
- Safe fallback (never silently invent dimensions)
- Reuse existing LLM client (ModelManager) — no duplicate infrastructure
"""

from __future__ import annotations

from .schemas import (
    ExtractionStatus,
    ComponentType,
    ParameterValue,
    GeometricFeature,
    ExtractedParameters,
    ExtractionResult,
    ExtractionError,
    ExtractorConfig,
)
from .extractor import ParameterExtractor, extract

__all__ = [
    "ExtractionStatus",
    "ComponentType",
    "ParameterValue",
    "GeometricFeature",
    "ExtractedParameters",
    "ExtractionResult",
    "ExtractionError",
    "ExtractorConfig",
    "ParameterExtractor",
    "extract",
]

__version__ = "1.0.0"
