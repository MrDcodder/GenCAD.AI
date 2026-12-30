"""FreeCAD Command-Line Execution Module

Deterministic module that executes validated FreeCAD Python macros
(.FCMacro files) in a headless environment using FreeCADCmd.

Major components:
- configuration: Execution settings and defaults
- executor: Core subprocess-based execution engine
- result_handler: Processes execution outputs and generates reports
- session_manager: Manages execution sessions and output directories

The module integrates with the existing pipeline:
CAD Operation Planning → Python Macro Generation → Macro Validation →
FreeCAD CLI Execution → Geometry Validation → STL Export

All code execution is deterministic - identical macros with identical
operation plans produce equivalent execution results.
"""

from .configuration import ExecutionConfiguration
from .executor import ExecutionResult, MacroExecutor
from .result_handler import ExecutionReport
from .session_manager import SessionManager, execution_session

__all__ = [
    "ExecutionConfiguration",
    "ExecutionResult",
    "MacroExecutor",
    "ExecutionReport",
    "SessionManager",
    "execution_session",
]
