"""
Structured Engineering JSON Generation Module for GenCAD.AI

Transforms extracted engineering parameters (from the Parameter Extraction module)
into a consistent, standardised, versioned JSON representation consumable by
downstream validation and CAD generation modules.

Pipeline position:

User Input
  ↓
CAD Domain Filter  (ACCEPT required)
  ↓
Parameter Extraction  (LLM-based)
  ↓
Structured JSON Generation  (this module — deterministic Python, no LLM calls)
  ↓
Pydantic Validation → Engineering Validation → CAD Operation Planning

Design principles:
- Deterministic data transformation (pure Python, zero LLM calls)
- Schema consistency (versioned JSON Schema + Pydantic models)
- Engineering accuracy (preserve values, never invent dimensions)
- Modular implementation (separate concerns: mapping, normalisation, features)
- Reuse existing modules (parameter_extraction.schemas, component_registry, unit_converter)
"""

from __future__ import annotations

from .schemas import (
    JSONSchemaVersion,
    GenerationStatus,
    StructuredParameter,
    StructuredFeature,
    AmbiguityDetail,
    ModificationRecord,
    StandardComponentJSON,
    StructuredJSONResult,
    StructuredJSONError,
    GeneratorConfig,
)
from .generator import JSONGenerator, generate_standard_json

__all__ = [
    "JSONSchemaVersion",
    "GenerationStatus",
    "StructuredParameter",
    "StructuredFeature",
    "AmbiguityDetail",
    "ModificationRecord",
    "StandardComponentJSON",
    "StructuredJSONResult",
    "StructuredJSONError",
    "GeneratorConfig",
    "JSONGenerator",
    "generate_standard_json",
]

__version__ = "1.0.0"
