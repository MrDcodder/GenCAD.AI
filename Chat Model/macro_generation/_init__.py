"""
Python Macro Generation Module

Deterministic module that converts CAD Operation Plan JSON into executable
FreeCAD Python macros (.FCMacro files).

Major components:
- schemas: Pydantic models for macro generation inputs/outputs
- template_engine: Generates code from predefined FreeCAD API templates
- variable_manager: Manages intermediate geometry references
- operation_mapper: Maps operation types to FreeCAD implementations
- macro_builder: Assembles the complete macro and metadata

The module produces deterministic, reproducible Python macros from validated
CAD Operation Plan JSON, integrating with the existing pipeline:
CAD Operation Plan JSON -> Macro Generation -> FreeCAD CLI Execution -> STL/FCStd

All code generation is deterministic - identical operation plans produce
equivalent macros. No LLM calls are made in the generation pipeline.
"""

import sys
import os

# Add project directories to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'cad_operation_planning'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'structured_json'))

from .schemas import (
    MacroStatus,
    MacroGenerationResult,
    MacroGenerationError,
    OperationMap,
)
from .template_engine import generate_macro_from_plan
from .variable_manager import VariableManager
from .operation_mapper import OperationMapper, init_operation_mapper, operation_mapper
from .macro_builder import MacroBuilder

__all__ = [
    "MacroStatus",
    "MacroGenerationResult",
    "MacroGenerationError",
    "OperationMap",
    "generate_macro_from_plan",
    "VariableManager",
    "OperationMapper",
    "init_operation_mapper",
]