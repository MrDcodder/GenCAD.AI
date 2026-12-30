"""Session Manager

Manages execution sessions and output directories for FreeCAD macro execution.

Ensures that:
- Each execution session has a unique working directory.
- Output directories are isolated between sessions.
- Sessions can be cleaned up after completion.
- Multiple independent executions can run concurrently without interference.
"""

from __future__ import annotations

import uuid
import os
import shutil
from datetime import datetime
from typing import Dict, Optional, Any

from .configuration import ExecutionConfiguration


class SessionManager:
    """Manages execution sessions for FreeCAD macro execution."""
    
    def __init__(self) -> None:
        """Initialize the session manager."""
        self._sessions: Dict[str, Dict[str, Any]] = {}
    
    def create_session(
        self,
        working_dir: Optional[str] = None,
        output_dir: str = "output",
    ) -> str:
        """Create a new execution session.
        
        Args:
            working_dir: Base directory for the session.
                If None, uses system temp directory.
            output_dir: Subdirectory name for output files.
            
        Returns:
            Unique session ID.
        """
        session_id = str(uuid.uuid4())
        
        # Determine working directory
        if working_dir:
            session_working_dir = os.path.abspath(working_dir)
        else:
            session_working_dir = os.path.join(os.sep, "tmp", f"gencad_{session_id}")
        
        # Create session directories
        os.makedirs(session_working_dir, exist_ok=True)
        session_output_dir = os.path.join(session_working_dir, output_dir)
        os.makedirs(session_output_dir, exist_ok=True)
        
        # Store session info
        self._sessions[session_id] = {
            "working_dir": session_working_dir,
            "output_dir": session_output_dir,
            "created_at": datetime.now().isoformat(),
            "macro_path": None,
        }
        
        return session_id
    
    def get_session_info(self, session_id: str) -> Optional[Dict[str, Any]]:
        """Get session information.
        
        Args:
            session_id: Unique session identifier.
            
        Returns:
            Session info dict, or None if not found.
        """
        if session_id in self._sessions:
            info = dict(self._sessions[session_id])
            info["session_id"] = session_id
            return info
        return None
    
    def update_macro_path(self, session_id: str, macro_path: str) -> None:
        """Update the macro path for a session.
        
        Args:
            session_id: Session identifier.
            macro_path: Path to the .FCMacro file.
        """
        if session_id in self._sessions:
            self._sessions[session_id]["macro_path"] = os.path.abspath(macro_path)
    
    def cleanup_session(self, session_id: str, keep_output: bool = False) -> None:
        """Clean up a session's working directory.
        
        Args:
            session_id: Session identifier.
            keep_output: If True, keep the output directory files.
        """
        if session_id not in self._sessions:
            return
        
        session = self._sessions[session_id]
        working_dir = session["working_dir"]
        
        if keep_output:
            # Remove everything except output directory contents tracking
            pass
        else:
            # Remove entire session directory
            if os.path.exists(working_dir):
                shutil.rmtree(working_dir, ignore_errors=True)
        
        # Remove from tracking
        del self._sessions[session_id]
    
    def list_sessions(self) -> Dict[str, Dict[str, Any]]:
        """List all active sessions.
        
        Returns:
            Dictionary mapping session IDs to their info.
        """
        return {
            sid: info 
            for sid, info in self._sessions.items()
        }


# Global session manager instance
_session_manager: Optional[SessionManager] = None


def get_session_manager() -> SessionManager:
    """Get the global session manager instance."""
    global _session_manager
    if _session_manager is None:
        _session_manager = SessionManager()
    return _session_manager


def execution_session(
    func,
) -> callable:
    """Decorator to manage execution sessions automatically.
    
    Wraps an execution function to:
    1. Create a unique session.
    2. Update the session with the macro path.
    3. Clean up the session after execution (unless instructed otherwise).
    4. Return the session ID in the result.
    """
    from .executor import ExecutionResult
    
    def wrapper(
        macro_path: str,
        configuration: Optional[ExecutionConfiguration] = None,
        **kwargs,
    ) -> ExecutionResult:
        session_mgr = get_session_manager()
        session_id = session_mgr.create_session()
        
        # Update session with macro path
        session_mgr.update_macro_path(session_id, macro_path)
        
        try:
            result = func(
                macro_path=macro_path,
                session_id=session_id,
                configuration=configuration,
                **kwargs,
            )
            # Include session info in result
            result.session_id = session_id
            return result
        finally:
            # Clean up session (keep output for debugging)
            session_mgr.cleanup_session(session_id, keep_output=True)
    
    return wrapper