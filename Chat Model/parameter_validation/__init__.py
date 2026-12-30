"""
Parameter Validation and Engineering Constraint Checking Module for GenCAD.AI

Deterministic validation module that evaluates whether the generated engineering
JSON contains valid parameters and satisfies geometric constraints required by
the selected mechanical component. Acts as a reliability gate between the
AI-based interpretation layer and the deterministic CAD generation pipeline.

Pipeline position:

User Input
  ↓
CAD Domain Filter  (ACCEPT required)
  ↓
Parameter Extraction  (LLM-based)
  ↓
Structured JSON Generation  (deterministic Python)
  ↓
Parameter Validation  (this module — deterministic Python, zero LLM calls)
  ↓
CAD Operation Planning → Python Macro Generation → FreeCAD Execution → STL Export

Design principles:
- Deterministic validation (pure Python, zero LLM calls)
- Multi-stage pipeline: Structural → Parameter → Engineering → Feature → Readiness
- Component-specific rules via configurable registry (no scattered conditions)
- Engineering correctness (never invent or silently modify dimensions)
- Modular implementation (separate concerns per validation stage)
- Structured error reporting (error codes, severity, suggested actions)
- Reuse existing modules (structured_json.schemas, component_registry, unit_normalizer)
"""

from __future__ import annotations

from .schemas import (
    ValidationStatus,
    CADReadiness,
    ValidationError,
    ValidationWarning,
    ValidationResult,
    ValidationConfig,
    ErrorCode,
    Severity,
)
from .validator import ParameterValidator, validate_component_json

__all__ = [
    "ValidationStatus",
    "CADReadiness",
    "ValidationError",
    "ValidationWarning",
    "ValidationResult",
    "ValidationConfig",
    "ErrorCode",
    "Severity",
    "ParameterValidator",
    "validate_component_json",
]

__version__ = "1.0.0"
