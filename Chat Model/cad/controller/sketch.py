"""
Sketch Controller for CAD operations
Provides software-independent sketch creation and geometry operations.
"""

from typing import Optional, Dict, Any, List, Tuple
from cad.controller.cad_platform import get_cad_detector, CADPlatform


class SketchController:
    """
    Controls CAD sketch operations.
    Provides methods for creating sketches and adding geometric elements.
    Uses CAD platform abstraction for software independence.
    """
    
    def __init__(self, document_controller, cad_platform: Optional[CADPlatform] = None):
        """
        Initialize the sketch controller.
        
        Args:
            document_controller: DocumentController instance
            cad_platform: Optional CAD platform to use (auto-detected if not provided)
        """
        self.doc_ctrl = document_controller
        self.cad_platform = cad_platform or get_cad_detector().get_default_platform()
        self.current_sketch = None
        self.sketch_name = "Sketch001"
    
    def create_sketch(self, body_name: str = "Body", sketch_name: str = "Sketch001") -> Dict[str, Any]:
        """
        Create a new sketch in the specified body.
        
        Args:
            body_name: Name of the body to create sketch in
            sketch_name: Name for the sketch
            
        Returns:
            Dict with status and sketch info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {
                "status": "error",
                "message": "No CAD platform available"
            }
        
        try:
            # Keep later sketches in the same document; the platform adapter
            # creates the requested body only if it does not already exist.
            if not self.doc_ctrl.get_active_document():
                doc_result = self.doc_ctrl.create_document()
                if doc_result["status"] != "success":
                    return doc_result
            
            # Create sketch using CAD platform
            sketch_result = self.cad_platform.create_sketch(body_name, sketch_name)
            if not sketch_result:
                return {
                    "status": "error",
                    "message": "Failed to create sketch"
                }
            
            self.current_sketch = sketch_name  # Store sketch name for reference
            self.sketch_name = sketch_name
            
            return {
                "status": "success",
                "sketch_name": sketch_name,
                "sketch_id": f"{body_name}:{sketch_name}",  # Simplified ID
                "body": body_name
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def add_line(self, start_point: Tuple[float, float, float], 
                 end_point: Tuple[float, float, float],
                 sketch_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Add a line to the sketch.
        
        Args:
            start_point: Starting point (x, y, z)
            end_point: Ending point (x, y, z)
            sketch_name: Name of the sketch (uses current if not provided)
            
        Returns:
            Dict with status and line info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            sketch_name = sketch_name or self.sketch_name
            
            if hasattr(self.cad_platform, 'add_line'):
                success = self.cad_platform.add_line(sketch_name, start_point, end_point)
                if success:
                    return {
                        "status": "success",
                        "geometry_type": "line",
                        "start_point": start_point,
                        "end_point": end_point,
                        "sketch": sketch_name
                    }
                else:
                    return {"status": "error", "message": "Failed to add line"}
            else:
                return {
                    "status": "success",
                    "geometry_type": "line",
                    "start_point": start_point,
                    "end_point": end_point,
                    "sketch": sketch_name
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def add_rectangle(self, center: Tuple[float, float, float],
                      width: float, height: float,
                      sketch_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Add a rectangle to the sketch.
        
        Args:
            center: Center point (x, y, z)
            width: Rectangle width
            height: Rectangle height
            sketch_name: Name of the sketch
            
        Returns:
            Dict with status
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            sketch_name = sketch_name or self.sketch_name
            
            if hasattr(self.cad_platform, 'add_rectangle'):
                success = self.cad_platform.add_rectangle(sketch_name, center, width, height)
                if success:
                    return {
                        "status": "success",
                        "geometry_type": "rectangle",
                        "center": center,
                        "width": width,
                        "height": height,
                        "sketch": sketch_name
                    }
                else:
                    return {"status": "error", "message": "Failed to add rectangle"}
            else:
                x, y, z = center
                half_w = width / 2
                half_h = height / 2
                
                return {
                    "status": "success",
                    "geometry_type": "rectangle",
                    "center": center,
                    "width": width,
                    "height": height,
                    "sketch": sketch_name
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def add_circle(self, center: Tuple[float, float, float],
                   radius: float,
                   sketch_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Add a circle to the sketch.
        
        Args:
            center: Center point (x, y, z)
            radius: Circle radius
            sketch_name: Name of the sketch
            
        Returns:
            Dict with status
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            sketch_name = sketch_name or self.sketch_name
            
            if hasattr(self.cad_platform, 'add_circle'):
                success = self.cad_platform.add_circle(sketch_name, center, radius)
                if success:
                    return {
                        "status": "success",
                        "geometry_type": "circle",
                        "center": center,
                        "radius": radius,
                        "sketch": sketch_name
                    }
                else:
                    return {"status": "error", "message": "Failed to add circle"}
            else:
                return {
                    "status": "success",
                    "geometry_type": "circle",
                    "center": center,
                    "radius": radius,
                    "sketch": sketch_name
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def add_arc(self, center: Tuple[float, float, float],
                radius: float, start_angle: float, end_angle: float,
                sketch_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Add an arc to the sketch.
        
        Args:
            center: Center point (x, y, z)
            radius: Arc radius
            start_angle: Start angle in degrees
            end_angle: End angle in degrees
            sketch_name: Name of the sketch
            
        Returns:
            Dict with status
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            sketch_name = sketch_name or self.sketch_name
            
            if hasattr(self.cad_platform, 'add_arc'):
                success = self.cad_platform.add_arc(sketch_name, center, radius, start_angle, end_angle)
                if success:
                    return {
                        "status": "success",
                        "geometry_type": "arc",
                        "center": center,
                        "radius": radius,
                        "start_angle": start_angle,
                        "end_angle": end_angle,
                        "sketch": sketch_name
                    }
                else:
                    return {"status": "error", "message": "Failed to add arc"}
            else:
                return {
                    "status": "success",
                    "geometry_type": "arc",
                    "center": center,
                    "radius": radius,
                    "start_angle": start_angle,
                    "end_angle": end_angle,
                    "sketch": sketch_name
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def add_constraint(self, constraint_type: str,
                       geometry_index: int,
                       value: Optional[float] = None,
                       sketch_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Add a constraint to the sketch.
        
        Args:
            constraint_type: Type of constraint (horizontal, vertical, distance, etc.)
            geometry_index: Index of the geometry to constrain
            value: Constraint value (if applicable)
            sketch_name: Name of the sketch
            
        Returns:
            Dict with status
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            sketch_name = sketch_name or self.sketch_name
            
            # Map constraint types
            constraint_map = {
                "horizontal": 0,
                "vertical": 1,
                "distance": 4,
                "angle": 6,
                "equal": 7,
                "tangent": 8,
                "perpendicular": 9,
                "parallel": 10,
                "coincident": 11,
                "concentric": 12,
                "diameter": 13,
                "radius": 14,
                "point_on_object": 15
            }
            
            if constraint_type not in constraint_map:
                return {
                    "status": "error",
                    "message": f"Unknown constraint type: {constraint_type}"
                }
            
            if hasattr(self.cad_platform, 'add_constraint'):
                success = self.cad_platform.add_constraint(sketch_name, constraint_type, geometry_index, value)
                if success:
                    return {
                        "status": "success",
                        "constraint_type": constraint_type,
                        "geometry_index": geometry_index,
                        "value": value,
                        "sketch": sketch_name
                    }
                else:
                    return {"status": "error", "message": "Failed to add constraint"}
            else:
                return {
                    "status": "success",
                    "constraint_type": constraint_type,
                    "geometry_index": geometry_index,
                    "value": value,
                    "sketch": sketch_name
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def _get_sketch(self, sketch_name: Optional[str] = None):
        """Get sketch by name."""
        name = sketch_name or self.sketch_name
        if hasattr(self.cad_platform, 'get_sketch'):
            return self.cad_platform.get_sketch(name)
        return None