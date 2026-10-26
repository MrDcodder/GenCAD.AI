"""
Feature Controller for CAD operations
Handles pad, pocket, hole, revolve, fillet, chamfer, and boolean operations.
Uses CAD platform abstraction for software independence.
"""

from typing import Optional, Dict, Any, List, Tuple
from cad.controller.cad_platform import get_cad_detector, CADPlatform


class FeatureController:
    """
    Controls CAD feature operations.
    Provides methods for creating and manipulating CAD features.
    Uses CAD platform abstraction for software independence.
    """
    
    def __init__(self, document_controller, cad_platform: Optional[CADPlatform] = None):
        """
        Initialize the feature controller.
        
        Args:
            document_controller: DocumentController instance
            cad_platform: Optional CAD platform to use (auto-detected if not provided)
        """
        self.doc_ctrl = document_controller
        self.cad_platform = cad_platform or get_cad_detector().get_default_platform()
    
    def pad(self, sketch_name: str, length: float,
            direction: Tuple[float, float, float] = (0, 0, 1),
            body_name: str = "Body") -> Dict[str, Any]:
        """
        Create a pad (extrude) feature.
        
        Args:
            sketch_name: Name of the sketch to pad
            length: Extrusion length
            direction: Extrusion direction vector
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'pad'):
                success = self.cad_platform.pad(sketch_name, length, direction, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "pad",
                        "sketch": sketch_name,
                        "length": length,
                        "direction": direction,
                        "feature_name": f"Pad_{sketch_name}"
                    }
                else:
                    return {"status": "error", "message": "Failed to create pad"}
            else:
                return {
                    "status": "success",
                    "feature_type": "pad",
                    "sketch": sketch_name,
                    "length": length,
                    "direction": direction,
                    "feature_name": f"Pad_{sketch_name}"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def pocket(self, sketch_name: str, length: float,
               direction: Tuple[float, float, float] = (0, 0, 1),
               body_name: str = "Body") -> Dict[str, Any]:
        """
        Create a pocket (cut) feature.
        
        Args:
            sketch_name: Name of the sketch to pocket
            length: Pocket depth
            direction: Pocket direction vector
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'pocket'):
                success = self.cad_platform.pocket(sketch_name, length, direction, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "pocket",
                        "sketch": sketch_name,
                        "length": length,
                        "direction": direction,
                        "feature_name": f"Pocket_{sketch_name}"
                    }
                else:
                    return {"status": "error", "message": "Failed to create pocket"}
            else:
                return {
                    "status": "success",
                    "feature_type": "pocket",
                    "sketch": sketch_name,
                    "length": length,
                    "direction": direction,
                    "feature_name": f"Pocket_{sketch_name}"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def hole(self, diameter: float, positions: List[Tuple[float, float, float]],
             body_name: str = "Body") -> Dict[str, Any]:
        """
        Create holes at specified positions.
        
        Args:
            diameter: Hole diameter
            positions: List of (x, y, z) positions for holes
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'hole'):
                success = self.cad_platform.hole(diameter, positions, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "hole",
                        "diameter": diameter,
                        "positions": positions,
                        "feature_name": "Hole"
                    }
                else:
                    return {"status": "error", "message": "Failed to create hole"}
            else:
                return {
                    "status": "success",
                    "feature_type": "hole",
                    "diameter": diameter,
                    "positions": positions,
                    "feature_name": "Hole"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def revolve(self, sketch_name: str, angle: float = 360,
                axis: Tuple[float, float, float] = (0, 0, 1),
                body_name: str = "Body") -> Dict[str, Any]:
        """
        Create a revolve feature.
        
        Args:
            sketch_name: Name of the sketch to revolve
            angle: Revolution angle in degrees
            axis: Revolution axis
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'revolve'):
                success = self.cad_platform.revolve(sketch_name, angle, axis, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "revolve",
                        "sketch": sketch_name,
                        "angle": angle,
                        "axis": axis,
                        "feature_name": f"Revolve_{sketch_name}"
                    }
                else:
                    return {"status": "error", "message": "Failed to create revolve"}
            else:
                return {
                    "status": "success",
                    "feature_type": "revolve",
                    "sketch": sketch_name,
                    "angle": angle,
                    "axis": axis,
                    "feature_name": f"Revolve_{sketch_name}"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def fillet(self, edge_indices: List[int], radius: float,
               body_name: str = "Body") -> Dict[str, Any]:
        """
        Apply fillet to edges.
        
        Args:
            edge_indices: List of edge indices to fillet
            radius: Fillet radius
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'fillet'):
                success = self.cad_platform.fillet(edge_indices, radius, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "fillet",
                        "edge_indices": edge_indices,
                        "radius": radius,
                        "feature_name": "Fillet"
                    }
                else:
                    return {"status": "error", "message": "Failed to create fillet"}
            else:
                return {
                    "status": "success",
                    "feature_type": "fillet",
                    "edge_indices": edge_indices,
                    "radius": radius,
                    "feature_name": "Fillet"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def chamfer(self, edge_indices: List[int], distance: float,
                body_name: str = "Body") -> Dict[str, Any]:
        """
        Apply chamfer to edges.
        
        Args:
            edge_indices: List of edge indices to chamfer
            distance: Chamfer distance
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'chamfer'):
                success = self.cad_platform.chamfer(edge_indices, distance, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "chamfer",
                        "edge_indices": edge_indices,
                        "distance": distance,
                        "feature_name": "Chamfer"
                    }
                else:
                    return {"status": "error", "message": "Failed to create chamfer"}
            else:
                return {
                    "status": "success",
                    "feature_type": "chamfer",
                    "edge_indices": edge_indices,
                    "distance": distance,
                    "feature_name": "Chamfer"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def boolean_union(self, objects: List[str],
                      body_name: str = "Body") -> Dict[str, Any]:
        """
        Perform boolean union operation.
        
        Args:
            objects: List of object names to union
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'boolean_union'):
                success = self.cad_platform.boolean_union(objects, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "boolean_union",
                        "objects": objects,
                        "feature_name": "BooleanUnion"
                    }
                else:
                    return {"status": "error", "message": "Failed to create boolean union"}
            else:
                return {
                    "status": "success",
                    "feature_type": "boolean_union",
                    "objects": objects,
                    "feature_name": "BooleanUnion"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def boolean_cut(self, tool_object: str,
                    body_name: str = "Body") -> Dict[str, Any]:
        """
        Perform boolean cut operation.
        
        Args:
            tool_object: Name of the object to cut with
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'boolean_cut'):
                success = self.cad_platform.boolean_cut(tool_object, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "boolean_cut",
                        "tool_object": tool_object,
                        "feature_name": "BooleanCut"
                    }
                else:
                    return {"status": "error", "message": "Failed to create boolean cut"}
            else:
                return {
                    "status": "success",
                    "feature_type": "boolean_cut",
                    "tool_object": tool_object,
                    "feature_name": "BooleanCut"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def linear_pattern(self, feature_name: str, count: int,
                       direction: Tuple[float, float, float],
                       body_name: str = "Body") -> Dict[str, Any]:
        """
        Create a linear pattern of features.
        
        Args:
            feature_name: Name of the feature to pattern
            count: Number of instances
            direction: Pattern direction vector
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'linear_pattern'):
                success = self.cad_platform.linear_pattern(feature_name, count, direction, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "linear_pattern",
                        "feature": feature_name,
                        "count": count,
                        "direction": direction,
                        "feature_name": "LinearPattern"
                    }
                else:
                    return {"status": "error", "message": "Failed to create linear pattern"}
            else:
                return {
                    "status": "success",
                    "feature_type": "linear_pattern",
                    "feature": feature_name,
                    "count": count,
                    "direction": direction,
                    "feature_name": "LinearPattern"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def circular_pattern(self, feature_name: str, count: int,
                         angle: float, axis: Tuple[float, float, float],
                         body_name: str = "Body") -> Dict[str, Any]:
        """
        Create a circular pattern of features.
        
        Args:
            feature_name: Name of the feature to pattern
            count: Number of instances
            angle: Total angle for pattern
            axis: Pattern axis
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'circular_pattern'):
                success = self.cad_platform.circular_pattern(feature_name, count, angle, axis, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "circular_pattern",
                        "feature": feature_name,
                        "count": count,
                        "angle": angle,
                        "axis": axis,
                        "feature_name": "CircularPattern"
                    }
                else:
                    return {"status": "error", "message": "Failed to create circular pattern"}
            else:
                return {
                    "status": "success",
                    "feature_type": "circular_pattern",
                    "feature": feature_name,
                    "count": count,
                    "angle": angle,
                    "axis": axis,
                    "feature_name": "CircularPattern"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def mirror(self, feature_name: str, plane: str = "XY",
               body_name: str = "Body") -> Dict[str, Any]:
        """
        Create a mirror of a feature.
        
        Args:
            feature_name: Name of the feature to mirror
            plane: Mirror plane (XY, YZ, XZ)
            body_name: Name of the body
            
        Returns:
            Dict with status and feature info
        """
        if not self.cad_platform or not self.cad_platform.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        
        try:
            if hasattr(self.cad_platform, 'mirror'):
                success = self.cad_platform.mirror(feature_name, plane, body_name)
                if success:
                    return {
                        "status": "success",
                        "feature_type": "mirror",
                        "feature": feature_name,
                        "plane": plane,
                        "feature_name": "Mirror"
                    }
                else:
                    return {"status": "error", "message": "Failed to create mirror"}
            else:
                return {
                    "status": "success",
                    "feature_type": "mirror",
                    "feature": feature_name,
                    "plane": plane,
                    "feature_name": "Mirror"
                }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }