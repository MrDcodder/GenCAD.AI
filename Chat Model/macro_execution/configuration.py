"""Execution Configuration Management

Provides configurable execution settings for the FreeCAD command-line executor.

Settings are sourced in priority order:
1. Explicit parameters passed to execution functions.
2. Environment variables.
3. Default values defined in this module.

Do not hardcode machine-specific FreeCAD installation paths. Support
environment variables or application configuration.
"""

from __future__ import annotations

from typing import Dict, Any, Optional
import os

#: Default FreeCAD executable search path (system PATH first)
FREECAD_EXECUTABLE_ENV_VAR = "FREECAD_CMD"
FREECAD_EXECUTABLE_DEFAULT_SEARCH = "FreeCADCmd"

#: Default execution timeout in seconds (15 minutes)
DEFAULT_EXECUTION_TIMEOUT = 900

#: Default working directory for macro execution
DEFAULT_WORKING_DIR = None

#: Default output directory relative to working directory
DEFAULT_OUTPUT_DIR = "output"

#: Expected output file names (relative to output directory)
EXPECTED_FCSTD = "model.FCStd"
EXPECTED_STL = "model.stl"
EXPECTED_LOG = "execution.log"
EXPECTED_RESULT = "execution_result.json"


class ExecutionConfiguration:
    """Configuration for FreeCAD macro execution."""
    
    def __init__(
        self,
        *,
        freecad_executable: Optional[str] = None,
        timeout: int = DEFAULT_EXECUTION_TIMEOUT,
        working_dir: Optional[str] = None,
        output_dir: str = DEFAULT_OUTPUT_DIR,
        macro_path: Optional[str] = None,
    ) -> None:
        """Initialize execution configuration.
        
        Args:
            freecad_executable: Path to FreeCADCmd executable.
                If None, searches PATH environment variable.
            timeout: Maximum execution time in seconds.
                Default: 900 seconds (15 minutes).
            working_dir: Directory where execution occurs.
                If None, uses current working directory.
            output_dir: Subdirectory relative to working_dir for output files.
                Default: "output".
            macro_path: Path to the .FCMacro file to execute.
                Set at execution time if not provided here.
        """
        # Resolve FreeCAD executable
        if freecad_executable:
            self.freecad_executable = self._validate_executable_path(freecad_executable)
        elif os.environ.get(FREECAD_EXECUTABLE_ENV_VAR):
            self.freecad_executable = self._validate_executable_path(
                os.environ[FREECAD_EXECUTABLE_ENV_VAR]
            )
        else:
            # Search PATH
            self.freecad_executable = self._find_executable(
                FREECAD_EXECUTABLE_DEFAULT_SEARCH
            )
        
        self.timeout = timeout
        self.working_dir = working_dir or os.getcwd()
        self.output_dir = output_dir
        self.macro_path = macro_path
    
    def _validate_executable_path(self, path: str) -> str:
        """Validate that the executable path exists."""
        import os
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"FreeCAD executable not found at: {path}"
            )
        if not os.access(path, os.X_OK):
            raise PermissionError(
                f"FreeCAD executable not executable: {path}"
            )
        return os.path.abspath(path)
    
    def _find_executable(self, name: str) -> str:
        """Find executable in PATH."""
        import shutil
        path = shutil.which(name)
        if path is None:
            raise FileNotFoundError(
                f"FreeCAD executable '{name}' not found in PATH. "
                f"Set {FREECAD_EXECUTABLE_ENV_VAR} environment variable "
                f"or provide freecad_executable parameter."
            )
        return path
    
    def get_output_path(self, filename: str) -> str:
        """Get full path for an output file."""
        import os
        return os.path.join(self.working_dir, self.output_dir, filename)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return {
            "freecad_executable": self.freecad_executable,
            "timeout": self.timeout,
            "working_dir": self.working_dir,
            "output_dir": self.output_dir,
            "macro_path": self.macro_path,
        }


def get_default_configuration() -> ExecutionConfiguration:
    """Get default execution configuration."""
    return ExecutionConfiguration()