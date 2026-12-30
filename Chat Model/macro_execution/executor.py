"""Core Execution Engine

Provides the subprocess-based execution of FreeCAD Python macros
(.FCMacro files) in a headless environment.

Uses Python's subprocess.Popen for controlled process management.
Never uses shell=True. Supports timeouts, output capture, and
proper process cleanup.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List, Tuple

from .configuration import ExecutionConfiguration, EXPECTED_FCSTD, EXPECTED_STL, EXPECTED_LOG, EXPECTED_RESULT
from .session_manager import get_session_manager


class ExecutionResult:
    """Result of a FreeCAD macro execution."""
    
    def __init__(
        self,
        execution_id: str,
        status: str,
        exit_code: Optional[int],
        execution_time_seconds: float,
        macro_path: str,
        freecad_executable: str,
        outputs: Dict[str, str],
        stdout_path: str,
        stderr_path: str,
        error_message: Optional[str] = None,
        stdout_content: Optional[str] = None,
        stderr_content: Optional[str] = None,
    ) -> None:
        self.execution_id = execution_id
        self.status = status
        self.exit_code = exit_code
        self.execution_time_seconds = execution_time_seconds
        self.macro_path = macro_path
        self.freecad_executable = freecad_executable
        self.outputs = outputs
        self.stdout_path = stdout_path
        self.stderr_path = stderr_path
        self.error_message = error_message
        self.stdout_content = stdout_content
        self.stderr_content = stderr_content
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "execution_id": self.execution_id,
            "status": self.status,
            "exit_code": self.exit_code,
            "execution_time_seconds": round(self.execution_time_seconds, 2),
            "macro_path": self.macro_path,
            "freecad_executable": self.freecad_executable,
            "outputs": self.outputs,
            "stdout_path": self.stdout_path,
            "stderr_path": self.stderr_path,
            "error_message": self.error_message,
            "stdout": self.stdout_content,
            "stderr": self.stderr_content,
        }
    
    @property
    def is_success(self) -> bool:
        return self.status == "SUCCESS"
    
    @property
    def is_failure(self) -> bool:
        return self.status in ("FAILED", "TIMEOUT", "CANCELLED", "OUTPUT_ERROR")


class MacroExecutor:
    """Executes FreeCAD Python macros via the command-line executable."""
    
    def __init__(self, configuration: Optional[ExecutionConfiguration] = None) -> None:
        """Initialize the executor.
        
        Args:
            configuration: Execution configuration. If None, uses defaults.
        """
        self.configuration = configuration or get_default_configuration()
        self._session_mgr = get_session_manager()
    
    def execute(
        self,
        macro_path: str,
        configuration: Optional[ExecutionConfiguration] = None,
        session_id: Optional[str] = None,
    ) -> ExecutionResult:
        """Execute a FreeCAD Python macro.
        
        Args:
            macro_path: Path to the .FCMacro file to execute.
            configuration: Execution configuration overrides.
            session_id: Optional session ID for tracking.
            
        Returns:
            ExecutionResult with status, outputs, and diagnostics.
        """
        # Use provided configuration or default
        config = configuration or self.configuration
        config = self._override_config(config, macro_path=macro_path)
        
        # Validate inputs
        self._validate_inputs(macro_path, config)
        
        # Update session if provided
        if session_id:
            self._session_mgr.update_macro_path(session_id, macro_path)
        
        # Build execution command
        cmd = self._build_command(macro_path, config)
        
        # Execute
        return self._run_execution(cmd, config, macro_path)
    
    def _override_config(
        self, 
        config: ExecutionConfiguration, 
        **overrides: Any
    ) -> ExecutionConfiguration:
        """Override configuration values.
        
        Creates a new config with the given overrides.
        """
        # Simple override - in a full implementation, would deep-merge
        kwargs = {k: v for k, v in overrides.items() if v is not None}
        config_dict = config.to_dict()
        config_dict.update(kwargs)
        # Recreate config
        from .configuration import ExecutionConfiguration
        new_config = ExecutionConfiguration(
            freecad_executable=config_dict.get("freecad_executable"),
            timeout=config_dict.get("timeout", config.timeout),
            working_dir=config_dict.get("working_dir", config.working_dir),
            output_dir=config_dict.get("output_dir", config.output_dir),
            macro_path=config_dict.get("macro_path"),
        )
        return new_config
    
    def _validate_inputs(self, macro_path: str, config: ExecutionConfiguration) -> None:
        """Validate that required inputs exist."""
        if not os.path.isfile(macro_path):
            raise FileNotFoundError(f"Macro file not found: {macro_path}")
        
        if not os.path.isfile(config.freecad_executable):
            raise FileNotFoundError(
                f"FreeCAD executable not found: {config.freecad_executable}"
            )
    
    def _build_command(
        self, 
        macro_path: str, 
        config: ExecutionConfiguration
    ) -> List[str]:
        """Build the subprocess command list.
        
        Never uses shell=True. Constructs a safe command list.
        """
        # FreeCADCmd executes macros passed as arguments
        # Typical: FreeCADCmd -c "import generated_macro; generate_model()"
        # Or: FreeCADCmd macro_path
        
        freecad_exec = config.freecad_executable
        abs_macro_path = os.path.abspath(macro_path)
        
        # Use the macro path directly - FreeCADCmd can execute macros
        cmd = [freecad_exec, abs_macro_path]
        
        return cmd
    
    def _run_execution(
        self,
        cmd: List[str],
        config: ExecutionConfiguration,
        macro_path: str,
    ) -> ExecutionResult:
        """Run the FreeCAD execution process.
        
        Uses subprocess.Popen for controlled process management.
        Captures stdout/stderr, handles timeouts.
        """
        start_time = datetime.now()
        
        # Prepare output directories
        output_dir = os.path.join(config.working_dir, config.output_dir)
        os.makedirs(output_dir, exist_ok=True)
        
        # Prepare log file paths
        stdout_path = os.path.join(output_dir, "stdout.log")
        stderr_path = os.path.join(output_dir, "stderr.log")
        
        # Open log files for writing
        with open(stdout_path, "w") as stdout_f, open(stderr_path, "w") as stderr_f:
            # Start the process
            process = subprocess.Popen(
                cmd,
                stdout=stdout_f,
                stderr=stderr_f,
                cwd=config.working_dir,
            )
        
        # Wait for completion with timeout
        timeout = timedelta(seconds=config.timeout)
        
        try:
            process.wait(timeout=config.timeout)
        except subprocess.TimeoutExpired:
            # Process timed out - terminate it
            process.terminate()
            try:
                process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
            
            execution_time = (datetime.now() - start_time).total_seconds()
            
            return ExecutionResult(
                execution_id=self._generate_execution_id(),
                status="TIMEOUT",
                exit_code=-1,
                execution_time_seconds=execution_time,
                macro_path=macro_path,
                freecad_executable=config.freecad_executable,
                outputs=self._collect_outputs(output_dir, macro_path),
                stdout_path=stdout_path,
                stderr_path=stderr_path,
                error_message="Execution exceeded configured timeout",
                stdout_content="",
                stderr_content="",
            )
        
        execution_time = (datetime.now() - start_time).total_seconds()
        exit_code = process.returncode
        
        # Collect outputs
        outputs = self._collect_outputs(output_dir, macro_path)
        
        # Determine status
        status = self._determine_status(exit_code, outputs, config)
        
        # Read log contents
        stdout_content = self._read_file(stdout_path) if os.path.exists(stdout_path) else ""
        stderr_content = self._read_file(stderr_path) if os.path.exists(stderr_path) else ""
        
        # Check for execution result generated by macro
        result_path = os.path.join(output_dir, EXPECTED_RESULT)
        
        error_message = None
        if status != "SUCCESS":
            error_message = self._generate_error_message(
                status, exit_code, error_message
            )
        
        return ExecutionResult(
            execution_id=self._generate_execution_id(),
            status=status,
            exit_code=exit_code,
            execution_time_seconds=execution_time,
            macro_path=macro_path,
            freecad_executable=config.freecad_executable,
            outputs=outputs,
            stdout_path=stdout_path,
            stderr_path=stderr_path,
            error_message=error_message,
            stdout_content=stdout_content,
            stderr_content=stderr_content,
        )
    
    def _determine_status(
        self, 
        exit_code: int, 
        outputs: Dict[str, str], 
        config: ExecutionConfiguration
    ) -> str:
        """Determine the execution status based on exit code and outputs."""
        # Check for expected output files
        has_fcstd = EXPECTED_FCSTD in outputs
        has_stl = EXPECTED_STL in outputs
        has_log = EXPECTED_LOG in outputs
        
        if exit_code == 0 and has_fcstd and has_log:
            if config.timeout and execution_time > config.timeout:
                return "TIMEOUT"
            return "SUCCESS"
        elif exit_code == 0 and has_fcstd:
            # FCStd present but missing log - partial success
            return "SUCCESS"
        elif exit_code != 0:
            return "FAILED"
        else:
            # Exit 0 but missing expected outputs
            return "OUTPUT_ERROR"
    
    def _collect_outputs(self, output_dir: str, macro_path: str) -> Dict[str, str]:
        """Collect output file paths that exist."""
        outputs: Dict[str, str] = {}
        
        # First, check expected output files in the output directory
        for filename in [EXPECTED_FCSTD, EXPECTED_STL, EXPECTED_LOG]:
            filepath = os.path.join(output_dir, filename)
            if os.path.isfile(filepath):
                outputs[filename] = filepath
        
        # Also check for output files referenced in the macro code (e.g., saveAs calls,
        # variable assignments for FCStd/STL paths)
        # This handles macros that save to absolute paths outside the output directory
        try:
            with open(macro_path, "r", encoding="utf-8") as f:
                macro_content = f.read()
            
            # Pattern: variable = r"path" or variable = "path" or variable = 'path'
            # Handles: fcstd_path = r"C:/.../user_query_mechanical_addition_00098.FCStd"
            path_patterns = [
                r'^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*"([^"]+)"',
                r'^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*r?"([^"]+)"',
                r"^\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*=\s*'([^']+)'",
            ]
            for pattern in path_patterns:
                path_matches = re.findall(pattern, macro_content)
                for var_name, saved_path in path_matches:
                    abs_p = os.path.abspath(saved_path)
                    if os.path.isfile(abs_p):
                        fcstd_ext = abs_p.lower().endswith('.fcstd')
                        stl_ext = abs_p.lower().endswith('.stl')
                        if fcstd_ext and EXPECTED_FCSTD not in outputs:
                            outputs[EXPECTED_FCSTD] = abs_p
                        if stl_ext and EXPECTED_STL not in outputs:
                            outputs[EXPECTED_STL] = abs_p
            
            # Also check for any quoted FCStd/STL paths in the macro
            # Pattern: "path/File.FCStd" or 'path/File.FCStd'
            quoted_path_matches = re.findall(
                r'["\']([^"\']+\.(?:FCStd|STL|stl))["\']', macro_content
            )
            for p in quoted_path_matches:
                abs_p = os.path.abspath(p)
                if os.path.isfile(abs_p):
                    fcstd_ext = abs_p.lower().endswith('.fcstd')
                    stl_ext = abs_p.lower().endswith('.stl')
                    if fcstd_ext and EXPECTED_FCSTD not in outputs:
                        outputs[EXPECTED_FCSTD] = abs_p
                    if stl_ext and EXPECTED_STL not in outputs:
                        outputs[EXPECTED_STL] = abs_p
        except (IOError, OSError):
            # If we can't read the macro, continue with just the output directory check
            pass
        
        # Also check for execution_result.json generated by macro
        result_path = os.path.join(output_dir, EXPECTED_RESULT)
        if os.path.isfile(result_path):
            outputs[EXPECTED_RESULT] = result_path
        
        # Add stdout/stderr log paths
        stdout_path = os.path.join(output_dir, "stdout.log")
        stderr_path = os.path.join(output_dir, "stderr.log")
        if os.path.isfile(stdout_path):
            outputs["stdout"] = stdout_path
        if os.path.isfile(stderr_path):
            outputs["stderr"] = stderr_path
        
        return outputs
    
    def _generate_execution_id(self) -> str:
        """Generate a unique execution ID."""
        import uuid
        return str(uuid.uuid4())
    
    def _read_file(self, path: str) -> str:
        """Read file content safely."""
        try:
            with open(path, "r") as f:
                return f.read()
        except (IOError, OSError):
            return ""
    
    def _generate_error_message(
        self, 
        status: str, 
        exit_code: int, 
        base_message: Optional[str] = None
    ) -> Optional[str]:
        """Generate a meaningful error message for the given status."""
        messages = {
            "FAILED": f"FreeCAD execution failed with exit code {exit_code}",
            "TIMEOUT": "Execution exceeded configured timeout",
            "CANCELLED": "Execution was intentionally terminated",
            "OUTPUT_ERROR": "Expected output artifacts are missing or invalid",
        }
        return messages.get(status, base_message)
    
    def _find_executable(self, name: str) -> str:
        """Find executable in PATH (duplicate from config for convenience)."""
        import shutil
        path = shutil.which(name)
        if path is None:
            raise FileNotFoundError(f"Executable '{name}' not found in PATH")
        return path
    
    def _find_freecad_executable(self) -> str:
        """Find the FreeCAD command-line executable."""
        # Check environment variable first
        env_path = os.environ.get("FREECAD_CMD")
        if env_path and os.path.isfile(env_path):
            return env_path
        
        # Search PATH
        import shutil
        path = shutil.which("FreeCADCmd")
        if path:
            return path
        
        # Try common locations
        common_locations = [
            r"C:\Program Files\FreeCAD 1\bin\FreeCADCmd.exe",
            r"C:\Program Files\FreeCAD\bin\FreeCADCmd.exe",
            "/usr/bin/FreeCADCmd",
            "/usr/local/bin/FreeCADCmd",
        ]
        for loc in common_locations:
            if os.path.isfile(loc):
                return loc
        
        raise FileNotFoundError(
            "FreeCADCmd executable not found. "
            "Set FREECAD_CMD environment variable or install FreeCAD."
        )
    
    def validate_macro_integrity(self, macro_path: str) -> bool:
        """Validate that the macro file is legitimate (basic check).
        
        Args:
            macro_path: Path to the .FCMacro file.
            
        Returns:
            True if the file appears to be a valid FreeCAD macro.
        """
        if not os.path.isfile(macro_path):
            return False
        
        try:
            with open(macro_path, "r") as f:
                content = f.read()
            
            # Basic checks - must contain Python code and FreeCAD imports
            has_python = any(
                keyword in content for keyword in [
                    "import FreeCAD", "import Part", "def generate_model"
                ]
            )
            has_freecad_ref = "generate_model" in content
            
            return has_python and has_freecad_ref
        except (IOError, OSError):
            return False


# Provide a convenience instance
_executor: Optional[MacroExecutor] = None


def get_executor() -> MacroExecutor:
    """Get the global executor instance."""
    global _executor
    if _executor is None:
        _executor = MacroExecutor()
    return _executor


def execute_macro(
    macro_path: str,
    execution_id: str,
    output_dir: str,
    timeout: int,
    freecad_executable: Optional[str] = None,
) -> ExecutionResult:
    """Convenience function to execute a macro.
    
    Args:
        macro_path: Path to the .FCMacro file.
        execution_id: Unique execution identifier.
        output_dir: Directory for output files.
        timeout: Maximum execution time in seconds.
        freecad_executable: Path to FreeCADCmd.
        
    Returns:
        ExecutionResult with the execution outcome.
    """
    config = ExecutionConfiguration(
        freecad_executable=freecad_executable,
        timeout=timeout,
        working_dir=os.path.dirname(output_dir),
        output_dir=os.path.basename(output_dir),
    )
    
    executor = get_executor()
    result = executor.execute(macro_path, configuration=config)
    result.execution_id = execution_id
    
    return result