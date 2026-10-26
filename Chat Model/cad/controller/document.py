"""
Document Controller for CAD operations
Handles document creation, management, and basic operations.
"""

from typing import Optional, Dict, Any
from cad.controller.cad_platform import get_cad_detector, CADPlatform


class DocumentController:
    """
    Controls CAD document operations.
    Provides a clean interface for creating, managing, and manipulating CAD documents.
    Uses CAD platform abstraction for software independence.
    """
    
    def __init__(self, document_name: str = "AI_Document", cad_platform: Optional[CADPlatform] = None):
        """
        Initialize the document controller.
        
        Args:
            document_name: Name for the new document
            cad_platform: Optional CAD platform to use (auto-detected if not provided)
        """
        self.document_name = document_name
        self.cad_platform = cad_platform or get_cad_detector().get_default_platform()
        self.document = None
        self._init_document()
    
    def _init_document(self) -> None:
        """Initialize a new CAD document."""
        if self.cad_platform and self.cad_platform.is_available():
            # Close any existing documents
            self.cad_platform.create_document(self.document_name)
            self.document = self.document_name  # Simplified reference
        else:
            self.document = None
    
    def create_document(self, name: Optional[str] = None) -> Dict[str, Any]:
        """
        Create a new CAD document.
        
        Args:
            name: Optional name for the document
            
        Returns:
            Dict with status and document info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {
                "status": "error",
                "message": "No CAD platform available"
            }
        
        try:
            doc_name = name or self.document_name
            success = self.cad_platform.create_document(doc_name)
            if success:
                self.document_name = doc_name
                self.document = doc_name
                return {
                    "status": "success",
                    "document_name": doc_name
                }
            else:
                return {
                    "status": "error",
                    "message": "Failed to create document"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def get_active_document(self) -> Optional[str]:
        """
        Get the currently active document.
        
        Returns:
            Document name or None if no document is active
        """
        return self.document_name if self.document else None
    
    def close_document(self, name: Optional[str] = None) -> Dict[str, Any]:
        """
        Close a CAD document.
        
        Args:
            name: Optional name of the document to close
            
        Returns:
            Dict with status
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            doc_name = name or self.document_name
            # In a real implementation, this would call the CAD platform's close method
            if doc_name == self.document_name:
                self.document = None
                self.document_name = ""
            return {
                "status": "success",
                "message": f"Document '{doc_name}' closed"
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def create_body(self, body_name: str) -> Dict[str, Any]:
        """
        Create a new body in the active document.
        
        Args:
            body_name: Name for the new body
            
        Returns:
            Dict with status and body info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {
                "status": "error",
                "message": "No CAD platform available"
            }
        
        try:
            success = self.cad_platform.create_body(body_name)
            if success:
                return {
                    "status": "success",
                    "body_name": body_name
                }
            else:
                return {
                    "status": "error",
                    "message": "Failed to create body"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def save_document(self, file_path: str) -> Dict[str, Any]:
        """
        Save the document to a file.
        
        Args:
            file_path: Path to save the document
            
        Returns:
            Dict with status
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'save_document'):
                success = self.cad_platform.save_document(file_path)
                if success:
                    return {
                        "status": "success",
                        "file_path": file_path
                    }
                else:
                    return {
                        "status": "error",
                        "message": "Failed to save document"
                    }
            else:
                return {
                    "status": "error",
                    "message": "Save document not implemented for this CAD platform"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def get_document_objects(self) -> Dict[str, Any]:
        """
        Get all objects in the current document.
        
        Returns:
            Dict with list of objects
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'get_document_objects'):
                return self.cad_platform.get_document_objects()
            else:
                return {
                    "status": "success",
                    "objects": []
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }