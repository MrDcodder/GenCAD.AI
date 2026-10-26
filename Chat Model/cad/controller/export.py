"""
Export Controller for CAD operations
Handles exporting CAD files in various formats.
Uses CAD platform abstraction for software independence.
"""

import os
from typing import Optional, Dict, Any, List
from cad.controller.cad_platform import get_cad_detector, CADPlatform


class ExportController:
    """
    Controls CAD export operations.
    Provides methods for exporting to various CAD formats.
    Uses CAD platform abstraction for software independence.
    """
    
    def __init__(self, document_controller, cad_platform: Optional[CADPlatform] = None):
        """
        Initialize the export controller.
        
        Args:
            document_controller: DocumentController instance
            cad_platform: Optional CAD platform to use (auto-detected if not provided)
        """
        self.doc_ctrl = document_controller
        self.cad_platform = cad_platform or get_cad_detector().get_default_platform()
    
    def export_step(self, object_name: Optional[str] = None,
                    file_path: str = "output.step") -> Dict[str, Any]:
        """
        Export object to STEP format.
        
        Args:
            object_name: Name of object to export (exports all if None)
            file_path: Path for the exported file
            
        Returns:
            Dict with status and file info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'export_step'):
                success = self.cad_platform.export_step(object_name, file_path)
                if success:
                    return {
                        "status": "success",
                        "format": "STEP",
                        "file_path": file_path,
                        "object": object_name
                    }
                else:
                    return {"status": "error", "message": "Failed to export STEP"}
            else:
                return {"status": "error", "message": "STEP export not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def export_iges(self, object_name: Optional[str] = None,
                    file_path: str = "output.iges") -> Dict[str, Any]:
        """
        Export object to IGES format.
        
        Args:
            object_name: Name of object to export (exports all if None)
            file_path: Path for the exported file
            
        Returns:
            Dict with status and file info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'export_iges'):
                success = self.cad_platform.export_iges(object_name, file_path)
                if success:
                    return {
                        "status": "success",
                        "format": "IGES",
                        "file_path": file_path,
                        "object": object_name
                    }
                else:
                    return {"status": "error", "message": "Failed to export IGES"}
            else:
                return {"status": "error", "message": "IGES export not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def export_stl(self, object_name: Optional[str] = None,
                   file_path: str = "output.stl",
                   linear_deflection: float = 0.1,
                   angular_deflection: float = 5.0) -> Dict[str, Any]:
        """
        Export object to STL format.
        
        Args:
            object_name: Name of object to export (exports all if None)
            file_path: Path for the exported file
            linear_deflection: Linear deflection for mesh
            angular_deflection: Angular deflection for mesh
            
        Returns:
            Dict with status and file info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'export_stl'):
                success = self.cad_platform.export_stl(object_name, file_path, linear_deflection, angular_deflection)
                if success:
                    return {
                        "status": "success",
                        "format": "STL",
                        "file_path": file_path,
                        "object": object_name
                    }
                else:
                    return {"status": "error", "message": "Failed to export STL"}
            else:
                return {"status": "error", "message": "STL export not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def export_fcstd(self, file_path: str) -> Dict[str, Any]:
        """
        Save document as FCStd (FreeCAD native format).
        
        Args:
            file_path: Path for the exported file
            
        Returns:
            Dict with status and file info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'export_fcstd'):
                success = self.cad_platform.export_fcstd(file_path)
                if success:
                    return {
                        "status": "success",
                        "format": "FCStd",
                        "file_path": file_path
                    }
                else:
                    return {"status": "error", "message": "Failed to export FCStd"}
            else:
                return {"status": "error", "message": "FCStd export not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def export_dxf(self, object_name: Optional[str] = None,
                   file_path: str = "output.dxf") -> Dict[str, Any]:
        """
        Export 2D sketch to DXF format.
        
        Args:
            object_name: Name of sketch to export
            file_path: Path for the exported file
            
        Returns:
            Dict with status and file info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'export_dxf'):
                success = self.cad_platform.export_dxf(object_name, file_path)
                if success:
                    return {
                        "status": "success",
                        "format": "DXF",
                        "file_path": file_path,
                        "object": object_name
                    }
                else:
                    return {"status": "error", "message": "Failed to export DXF"}
            else:
                return {"status": "error", "message": "DXF export not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def batch_export(self, exports: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Perform multiple exports in one call.
        
        Args:
            exports: List of export configurations
            
        Returns:
            Dict with status and results
        """
        results = []
        all_success = True
        
        for export_config in exports:
            format_type = export_config.get("format", "step")
            file_path = export_config.get("file_path")
            object_name = export_config.get("object_name")
            
            if format_type.lower() == "step":
                result = self.export_step(object_name, file_path)
            elif format_type.lower() == "iges":
                result = self.export_iges(object_name, file_path)
            elif format_type.lower() == "stl":
                result = self.export_stl(object_name, file_path)
            elif format_type.lower() == "fcstd":
                result = self.export_fcstd(file_path)
            elif format_type.lower() == "dxf":
                result = self.export_dxf(object_name, file_path)
            else:
                result = {
                    "status": "error",
                    "message": f"Unknown format: {format_type}"
                }
            
            results.append(result)
            if result.get("status") != "success":
                all_success = False
        
        return {
            "status": "success" if all_success else "error",
            "results": results
        }