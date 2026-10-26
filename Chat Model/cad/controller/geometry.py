"""
Geometry Controller for CAD operations
Handles measurements, validation, and geometric analysis.
Uses CAD platform abstraction for software independence.
"""

import math
from typing import Optional, Dict, Any, List, Tuple
from cad.controller.cad_platform import get_cad_detector, CADPlatform


class GeometryController:
    """
    Controls CAD geometry operations.
    Provides methods for measuring and validating geometry.
    Uses CAD platform abstraction for software independence.
    """
    
    def __init__(self, document_controller, cad_platform: Optional[CADPlatform] = None):
        """
        Initialize the geometry controller.
        
        Args:
            document_controller: DocumentController instance
            cad_platform: Optional CAD platform to use (auto-detected if not provided)
        """
        self.doc_ctrl = document_controller
        self.cad_platform = cad_platform or get_cad_detector().get_default_platform()
    
    def measure_bounding_box(self, object_name: str) -> Dict[str, Any]:
        """
        Calculate bounding box of an object.
        
        Args:
            object_name: Name of the object
            
        Returns:
            Dict with bounding box dimensions
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'measure_bounding_box'):
                return self.cad_platform.measure_bounding_box(object_name)
            else:
                return {"status": "error", "message": "Bounding box measurement not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def measure_volume(self, object_name: str) -> Dict[str, Any]:
        """
        Calculate volume of an object.
        
        Args:
            object_name: Name of the object
            
        Returns:
            Dict with volume
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'measure_volume'):
                return self.cad_platform.measure_volume(object_name)
            else:
                return {"status": "error", "message": "Volume measurement not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def measure_surface_area(self, object_name: str) -> Dict[str, Any]:
        """
        Calculate surface area of an object.
        
        Args:
            object_name: Name of the object
            
        Returns:
            Dict with surface area
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'measure_surface_area'):
                return self.cad_platform.measure_surface_area(object_name)
            else:
                return {"status": "error", "message": "Surface area measurement not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def validate_topology(self, object_name: str) -> Dict[str, Any]:
        """
        Validate topology of an object.
        
        Args:
            object_name: Name of the object
            
        Returns:
            Dict with topology validation results
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'validate_topology'):
                return self.cad_platform.validate_topology(object_name)
            else:
                return {"status": "error", "message": "Topology validation not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def measure_feature(self, object_name: str, feature_type: str,
                        feature_index: int = 0) -> Dict[str, Any]:
        """
        Measure specific feature properties.
        
        Args:
            object_name: Name of the object
            feature_type: Type of feature (hole, pad, etc.)
            feature_index: Index of the feature
            
        Returns:
            Dict with feature measurements
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'measure_feature'):
                return self.cad_platform.measure_feature(object_name, feature_type, feature_index)
            else:
                return {"status": "error", "message": "Feature measurement not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def check_collision(self, object1: str, object2: str) -> Dict[str, Any]:
        """
        Check for collision between two objects.
        
        Args:
            object1: Name of first object
            object2: Name of second object
            
        Returns:
            Dict with collision check results
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'check_collision'):
                return self.cad_platform.check_collision(object1, object2)
            else:
                return {"status": "error", "message": "Collision check not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def check_clearance(self, object1: str, object2: str,
                        min_clearance: float) -> Dict[str, Any]:
        """
        Check minimum clearance between two objects.
        
        Args:
            object1: Name of first object
            object2: Name of second object
            min_clearance: Minimum required clearance
            
        Returns:
            Dict with clearance check results
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'check_clearance'):
                return self.cad_platform.check_clearance(object1, object2, min_clearance)
            else:
                return {"status": "error", "message": "Clearance check not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def validate_dimensions(self, object_name: str,
                            requirements: Dict[str, float]) -> Dict[str, Any]:
        """
        Validate object dimensions against requirements.
        
        Args:
            object_name: Name of the object
            requirements: Dict with dimension requirements and tolerances
            
        Returns:
            Dict with validation results
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'validate_dimensions'):
                return self.cad_platform.validate_dimensions(object_name, requirements)
            else:
                return {"status": "error", "message": "Dimension validation not implemented"}
        except Exception as e:
            return {"status": "error", "message": str(e)}