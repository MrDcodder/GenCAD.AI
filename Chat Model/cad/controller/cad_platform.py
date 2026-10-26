"""
CAD Platform Detection and Abstraction Layer
Provides software-independent CAD operations by detecting available CAD software.
"""

import glob
import os
import sys
import subprocess
from typing import Optional, Dict, Any, List, Tuple
from abc import ABC, abstractmethod


class CADPlatform(ABC):
    """Abstract base class for CAD platform implementations."""
    
    @abstractmethod
    def is_available(self) -> bool:
        """Check if this CAD platform is available on the system."""
        pass
    
    @abstractmethod
    def create_document(self, document_name: str) -> bool:
        """Create a new document."""
        pass
    
    @abstractmethod
    def create_body(self, body_name: str) -> bool:
        """Create a new body."""
        pass
    
    @abstractmethod
    def create_sketch(self, body_name: str, sketch_name: str) -> bool:
        """Create a new sketch."""
        pass
    
    @abstractmethod
    def add_line(self, sketch_name: str, start_point: Tuple[float, float, float], 
                 end_point: Tuple[float, float, float]) -> bool:
        """Add a line to the sketch."""
        pass
    
    def add_rectangle(self, sketch_name: str, center: Tuple[float, float, float],
                      width: float, height: float) -> bool:
        """Add a rectangle to the sketch. Default implementation uses 4 lines."""
        return False
    
    def add_circle(self, sketch_name: str, center: Tuple[float, float, float],
                   radius: float) -> bool:
        """Add a circle to the sketch."""
        return False
    
    def add_arc(self, sketch_name: str, center: Tuple[float, float, float],
                radius: float, start_angle: float, end_angle: float) -> bool:
        """Add an arc to the sketch."""
        return False
    
    def add_constraint(self, sketch_name: str, constraint_type: str,
                       geometry_index: int, value: Optional[float] = None) -> bool:
        """Add a constraint to the sketch."""
        return False
    
    def save_document(self, file_path: str) -> bool:
        """Save the document to a file."""
        return False
    
    def get_document_objects(self) -> Dict[str, Any]:
        """Get all objects in the current document."""
        return {"status": "success", "objects": []}
    
    def get_sketch(self, sketch_name: str):
        """Get sketch by name."""
        return None


class FreeCADPlatform(CADPlatform):
    """FreeCAD CAD platform implementation."""
    
    def __init__(self):
        self.freecad_available = False
        self._try_import_freecad()
    
    def _try_import_freecad(self):
        """Try to import FreeCAD from any compatible local installation."""
        # Try standard import first
        try:
            import FreeCAD
            import Draft
            self.freecad_available = True
            self.FreeCAD = FreeCAD
            self.Draft = Draft
            return
        except ImportError:
            pass

        # Try common FreeCAD installation locations, including any version folder.
        freecad_roots = []
        for base in [
            r"C:\Program Files",
            r"C:\Program Files (x86)",
            os.environ.get("ProgramFiles", ""),
            os.environ.get("ProgramFiles(x86)", ""),
        ]:
            if base:
                freecad_roots.append(base)

        for base in freecad_roots:
            matches = glob.glob(os.path.join(base, "FreeCAD*"))
            for candidate in matches:
                bin_dir = os.path.join(candidate, "bin")
                if os.path.isdir(bin_dir):
                    freecad_roots.append(bin_dir)

        # Also support direct environment overrides such as an installed FreeCAD binary path.
        env_paths = [
            os.environ.get("FREECAD_PATH"),
            os.environ.get("FREECAD_BIN"),
        ]
        for env_path in env_paths:
            if env_path:
                freecad_roots.append(env_path)

        seen = set()
        for path in freecad_roots:
            normalized = os.path.normcase(os.path.normpath(path))
            if not path or normalized in seen:
                continue
            seen.add(normalized)
            if not os.path.isdir(path):
                continue
            try:
                sys.path.insert(0, path)
                import FreeCAD
                import Draft
                self.freecad_available = True
                self.FreeCAD = FreeCAD
                self.Draft = Draft
                return
            except ImportError:
                pass
    
    def is_available(self) -> bool:
        return self.freecad_available
    
    def create_document(self, document_name: str) -> bool:
        if not self.is_available():
            return False
        try:
            self.FreeCAD.closeAllDocuments()
            self.FreeCAD.newDocument(document_name)
            self.FreeCAD.setActiveDocument(document_name)
            return True
        except Exception:
            return False
    
    def create_body(self, body_name: str) -> bool:
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = doc.addObject('PartDesign::Body', body_name)
            if body:
                body.Label = body_name
                return True
            return False
        except Exception:
            return False
    
    def create_sketch(self, body_name: str, sketch_name: str) -> bool:
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = None
            for obj in doc.Objects:
                if obj.TypeId == 'PartDesign::Body' and obj.Name == body_name:
                    body = obj
                    break
            
            if not body:
                body = doc.addObject('PartDesign::Body', body_name)
                if body:
                    body.Label = body_name
            
            sketch = doc.addObject('Sketcher::SketchObject', sketch_name)
            if sketch:
                sketch.Label = sketch_name
                if body:
                    sketch.Support = [body, "BaseFeature"]
                sketch.MapMode = "FlatFace"
                return True
            return False
        except Exception:
            return False
    
    def add_line(self, sketch_name: str, start_point: Tuple[float, float, float], 
                 end_point: Tuple[float, float, float]) -> bool:
        if not self.is_available():
            return False
        try:
            import Part
            doc = self.FreeCAD.ActiveDocument
            sketch = None
            for obj in doc.Objects:
                if obj.TypeId == 'Sketcher::SketchObject' and obj.Name == sketch_name:
                    sketch = obj
                    break
            if sketch:
                sketch.addGeometry(Part.LineSegment(
                    self.FreeCAD.Vector(start_point),
                    self.FreeCAD.Vector(end_point)
                ))
                return True
            return False
        except Exception:
            return False
    
    def add_rectangle(self, sketch_name: str, center: Tuple[float, float, float],
                      width: float, height: float) -> bool:
        if not self.is_available():
            return False
        try:
            import Part
            doc = self.FreeCAD.ActiveDocument
            sketch = None
            for obj in doc.Objects:
                if obj.TypeId == 'Sketcher::SketchObject' and obj.Name == sketch_name:
                    sketch = obj
                    break
            if sketch:
                x, y, z = center
                half_w = width / 2
                half_h = height / 2
                p1 = self.FreeCAD.Vector(x - half_w, y - half_h, z)
                p2 = self.FreeCAD.Vector(x + half_w, y - half_h, z)
                p3 = self.FreeCAD.Vector(x + half_w, y + half_h, z)
                p4 = self.FreeCAD.Vector(x - half_w, y + half_h, z)
                sketch.addGeometry(Part.LineSegment(p1, p2))
                sketch.addGeometry(Part.LineSegment(p2, p3))
                sketch.addGeometry(Part.LineSegment(p3, p4))
                sketch.addGeometry(Part.LineSegment(p4, p1))
                return True
            return False
        except Exception:
            return False
    
    def add_circle(self, sketch_name: str, center: Tuple[float, float, float],
                   radius: float) -> bool:
        if not self.is_available():
            return False
        try:
            import Part
            doc = self.FreeCAD.ActiveDocument
            sketch = None
            for obj in doc.Objects:
                if obj.TypeId == 'Sketcher::SketchObject' and obj.Name == sketch_name:
                    sketch = obj
                    break
            if sketch:
                sketch.addGeometry(Part.Circle(
                    self.FreeCAD.Vector(center),
                    self.FreeCAD.Vector(0, 0, 1),
                    radius
                ))
                return True
            return False
        except Exception:
            return False
    
    def add_arc(self, sketch_name: str, center: Tuple[float, float, float],
                radius: float, start_angle: float, end_angle: float) -> bool:
        if not self.is_available():
            return False
        try:
            import Part
            doc = self.FreeCAD.ActiveDocument
            sketch = None
            for obj in doc.Objects:
                if obj.TypeId == 'Sketcher::SketchObject' and obj.Name == sketch_name:
                    sketch = obj
                    break
            if sketch:
                import math
                start_rad = math.radians(start_angle)
                end_rad = math.radians(end_angle)
                sketch.addGeometry(Part.ArcOfCircle(
                    Part.Circle(
                        self.FreeCAD.Vector(center),
                        self.FreeCAD.Vector(0, 0, 1),
                        radius
                    ),
                    start_rad,
                    end_rad
                ))
                return True
            return False
        except Exception:
            return False
    
    def add_constraint(self, sketch_name: str, constraint_type: str,
                       geometry_index: int, value: Optional[float] = None) -> bool:
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            sketch = None
            for obj in doc.Objects:
                if obj.TypeId == 'Sketcher::SketchObject' and obj.Name == sketch_name:
                    sketch = obj
                    break
            if not sketch:
                return False
            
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
                return False
            
            constraint_type_id = constraint_map[constraint_type]
            if value is not None:
                sketch.addConstraint(self.FreeCAD.Constraint(constraint_type_id, geometry_index, value))
            else:
                sketch.addConstraint(self.FreeCAD.Constraint(constraint_type_id, geometry_index))
            return True
        except Exception:
            return False
    
    def save_document(self, file_path: str) -> bool:
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            if doc:
                doc.saveAs(file_path)
                return True
            return False
        except Exception:
            return False
    
    def get_document_objects(self) -> Dict[str, Any]:
        if not self.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        try:
            doc = self.FreeCAD.ActiveDocument
            objects = []
            for obj in doc.Objects:
                objects.append({
                    "name": obj.Name,
                    "label": obj.Label,
                    "type": obj.TypeId
                })
            return {
                "status": "success",
                "objects": objects
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e)
            }
    
    def get_sketch(self, sketch_name: str):
        if not self.is_available():
            return None
        try:
            doc = self.FreeCAD.ActiveDocument
            for obj in doc.Objects:
                if obj.TypeId == 'Sketcher::SketchObject' and obj.Name == sketch_name:
                    return obj
            return None
        except Exception:
            return None
    
    def _find_object(self, type_id: str, name: str):
        """Find an object by type and name."""
        doc = self.FreeCAD.ActiveDocument
        if not doc:
            return None
        for obj in doc.Objects:
            if obj.TypeId == type_id and obj.Name == name:
                return obj
        return None
    
    def _find_body(self, body_name: str):
        """Find a body by name."""
        return self._find_object('PartDesign::Body', body_name)
    
    def _find_sketch(self, sketch_name: str):
        """Find a sketch by name."""
        return self._find_object('Sketcher::SketchObject', sketch_name)
    
    def _find_feature(self, feature_name: str):
        """Find a feature by name."""
        return self._find_object('Part::Feature', feature_name)
    
    # Feature operations
    def pad(self, sketch_name: str, length: float,
            direction: Tuple[float, float, float] = (0, 0, 1),
            body_name: str = "Body") -> bool:
        """Create a pad (extrude) feature."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            sketch = self._find_sketch(sketch_name)
            body = self._find_body(body_name)
            
            if not sketch:
                return False
            if not body:
                return False
            
            pad = doc.addObject('PartDesign::Pad', f"Pad_{sketch_name}")
            pad.Label = f"Pad_{sketch_name}"
            pad.Base = sketch
            pad.Length = length
            pad.Direction = self.FreeCAD.Vector(direction)
            return True
        except Exception:
            return False
    
    def pocket(self, sketch_name: str, length: float,
               direction: Tuple[float, float, float] = (0, 0, 1),
               body_name: str = "Body") -> bool:
        """Create a pocket (cut) feature."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            sketch = self._find_sketch(sketch_name)
            body = self._find_body(body_name)
            
            if not sketch:
                return False
            if not body:
                return False
            
            pocket = doc.addObject('PartDesign::Pocket', f"Pocket_{sketch_name}")
            pocket.Label = f"Pocket_{sketch_name}"
            pocket.Base = sketch
            pocket.Length = length
            pocket.Direction = self.FreeCAD.Vector(direction)
            return True
        except Exception:
            return False
    
    def hole(self, diameter: float, positions: List[Tuple[float, float, float]],
             body_name: str = "Body") -> bool:
        """Create holes at specified positions."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = self._find_body(body_name)
            
            if not body:
                return False
            
            hole = doc.addObject('PartDesign::Hole', "Hole")
            hole.Label = "Hole"
            hole.Diameter = diameter
            if positions:
                hole.Position = self.FreeCAD.Vector(positions[0])
            return True
        except Exception:
            return False
    
    def revolve(self, sketch_name: str, angle: float = 360,
                axis: Tuple[float, float, float] = (0, 0, 1),
                body_name: str = "Body") -> bool:
        """Create a revolve feature."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            sketch = self._find_sketch(sketch_name)
            body = self._find_body(body_name)
            
            if not sketch:
                return False
            if not body:
                return False
            
            revolve = doc.addObject('PartDesign::Revolution', f"Revolve_{sketch_name}")
            revolve.Label = f"Revolve_{sketch_name}"
            revolve.Base = sketch
            revolve.Angle = angle
            revolve.Axis = self.FreeCAD.Vector(axis)
            return True
        except Exception:
            return False
    
    def fillet(self, edge_indices: List[int], radius: float,
               body_name: str = "Body") -> bool:
        """Apply fillet to edges."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = self._find_body(body_name)
            
            if not body:
                return False
            
            fillet = doc.addObject('PartDesign::Fillet', "Fillet")
            fillet.Label = "Fillet"
            fillet.Radius = radius
            # Note: Edge selection would need more complex handling
            return True
        except Exception:
            return False
    
    def chamfer(self, edge_indices: List[int], distance: float,
                body_name: str = "Body") -> bool:
        """Apply chamfer to edges."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = self._find_body(body_name)
            
            if not body:
                return False
            
            chamfer = doc.addObject('PartDesign::Chamfer', "Chamfer")
            chamfer.Label = "Chamfer"
            chamfer.Distance = distance
            return True
        except Exception:
            return False
    
    def boolean_union(self, objects: List[str],
                      body_name: str = "Body") -> bool:
        """Perform boolean union operation."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = self._find_body(body_name)
            
            if not body:
                return False
            
            boolean = doc.addObject('Part::MultiFuse', "BooleanUnion")
            boolean.Label = "BooleanUnion"
            boolean.Base = body
            tool_objects = [self._find_feature(obj) for obj in objects]
            boolean.ToolObjects = [obj for obj in tool_objects if obj is not None]
            return True
        except Exception:
            return False
    
    def boolean_cut(self, tool_object: str,
                    body_name: str = "Body") -> bool:
        """Perform boolean cut operation."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = self._find_body(body_name)
            tool = self._find_feature(tool_object)
            
            if not body or not tool:
                return False
            
            cut = doc.addObject('Part::Cut', "BooleanCut")
            cut.Label = "BooleanCut"
            cut.Base = body
            cut.Tool = tool
            return True
        except Exception:
            return False
    
    def linear_pattern(self, feature_name: str, count: int,
                       direction: Tuple[float, float, float],
                       body_name: str = "Body") -> bool:
        """Create a linear pattern of features."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = self._find_body(body_name)
            feature = self._find_feature(feature_name)
            
            if not body or not feature:
                return False
            
            pattern = doc.addObject('PartDesign::LinearPattern', "LinearPattern")
            pattern.Label = "LinearPattern"
            pattern.Object = feature
            pattern.Count = count
            pattern.Direction = self.FreeCAD.Vector(direction)
            return True
        except Exception:
            return False
    
    def circular_pattern(self, feature_name: str, count: int,
                         angle: float, axis: Tuple[float, float, float],
                         body_name: str = "Body") -> bool:
        """Create a circular pattern of features."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = self._find_body(body_name)
            feature = self._find_feature(feature_name)
            
            if not body or not feature:
                return False
            
            pattern = doc.addObject('PartDesign::PolarPattern', "CircularPattern")
            pattern.Label = "CircularPattern"
            pattern.Object = feature
            pattern.Count = count
            pattern.Angle = angle
            pattern.Axis = self.FreeCAD.Vector(axis)
            return True
        except Exception:
            return False
    
    def mirror(self, feature_name: str, plane: str = "XY",
               body_name: str = "Body") -> bool:
        """Create a mirror of a feature."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            body = self._find_body(body_name)
            feature = self._find_feature(feature_name)
            
            if not body or not feature:
                return False
            
            mirror = doc.addObject('PartDesign::Mirror', "Mirror")
            mirror.Label = "Mirror"
            mirror.Object = feature
            # Plane handling would be more complex
            return True
        except Exception:
            return False
    
    # Geometry operations
    def measure_bounding_box(self, object_name: str) -> Dict[str, Any]:
        """Calculate bounding box of an object."""
        if not self.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        try:
            obj = self._find_feature(object_name)
            if not obj:
                return {"status": "error", "message": f"Object '{object_name}' not found"}
            
            bbox = obj.Shape.BoundBox
            return {
                "status": "success",
                "object": object_name,
                "min_corner": (bbox.MinX, bbox.MinY, bbox.MinZ),
                "max_corner": (bbox.MaxX, bbox.MaxY, bbox.MaxZ),
                "width": bbox.MaxX - bbox.MinX,
                "height": bbox.MaxY - bbox.MinY,
                "depth": bbox.MaxZ - bbox.MinZ
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def measure_volume(self, object_name: str) -> Dict[str, Any]:
        """Calculate volume of an object."""
        if not self.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        try:
            obj = self._find_feature(object_name)
            if not obj:
                return {"status": "error", "message": f"Object '{object_name}' not found"}
            
            volume = obj.Shape.Volume
            return {
                "status": "success",
                "object": object_name,
                "volume": volume
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def measure_surface_area(self, object_name: str) -> Dict[str, Any]:
        """Calculate surface area of an object."""
        if not self.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        try:
            obj = self._find_feature(object_name)
            if not obj:
                return {"status": "error", "message": f"Object '{object_name}' not found"}
            
            area = obj.Shape.Area
            return {
                "status": "success",
                "object": object_name,
                "surface_area": area
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def validate_topology(self, object_name: str) -> Dict[str, Any]:
        """Validate topology of an object."""
        if not self.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        try:
            obj = self._find_feature(object_name)
            if not obj:
                return {"status": "error", "message": f"Object '{object_name}' not found"}
            
            shape = obj.Shape
            return {
                "status": "success",
                "object": object_name,
                "is_valid": shape.isValid(),
                "solid_count": len(shape.Solids),
                "face_count": len(shape.Faces),
                "edge_count": len(shape.Edges),
                "vertex_count": len(shape.Vertexes),
                "wires": len(shape.Wires),
                "shells": len(shape.Shells)
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def measure_feature(self, object_name: str, feature_type: str,
                        feature_index: int = 0) -> Dict[str, Any]:
        """Measure specific feature properties."""
        if not self.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        try:
            obj = self._find_feature(object_name)
            if not obj:
                return {"status": "error", "message": f"Object '{object_name}' not found"}
            
            shape = obj.Shape
            
            if feature_type == "hole":
                holes = []
                for face in shape.Faces:
                    if face.ShapeType == 'Cylinder':
                        holes.append({
                            "diameter": face.Radius * 2,
                            "center": (face.CenterOfMass.x, face.CenterOfMass.y, face.CenterOfMass.z),
                            "normal": (face.NormalAt(face.BoundBox.Center).x, 
                                      face.NormalAt(face.BoundBox.Center).y,
                                      face.NormalAt(face.BoundBox.Center).z)
                        })
                return {
                    "status": "success",
                    "object": object_name,
                    "feature_type": "hole",
                    "holes": holes
                }
            
            elif feature_type == "pad":
                return {
                    "status": "success",
                    "object": object_name,
                    "feature_type": "pad",
                    "dimensions": {
                        "length": shape.BoundBox.MaxZ - shape.BoundBox.MinZ,
                        "width": shape.BoundBox.MaxX - shape.BoundBox.MinX,
                        "height": shape.BoundBox.MaxY - shape.BoundBox.MinY
                    }
                }
            
            return {"status": "error", "message": f"Unknown feature type: {feature_type}"}
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def check_collision(self, object1: str, object2: str) -> Dict[str, Any]:
        """Check for collision between two objects."""
        if not self.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        try:
            obj1 = self._find_feature(object1)
            obj2 = self._find_feature(object2)
            
            if not obj1:
                return {"status": "error", "message": f"Object '{object1}' not found"}
            if not obj2:
                return {"status": "error", "message": f"Object '{object2}' not found"}
            
            intersection = obj1.Shape.intersect(obj2.Shape)
            has_collision = len(intersection.Edges) > 0 or len(intersection.Faces) > 0
            
            return {
                "status": "success",
                "objects": [object1, object2],
                "has_collision": has_collision,
                "intersection_volume": intersection.Volume if has_collision else 0
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def check_clearance(self, object1: str, object2: str,
                        min_clearance: float) -> Dict[str, Any]:
        """Check minimum clearance between two objects."""
        if not self.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        try:
            obj1 = self._find_feature(object1)
            obj2 = self._find_feature(object2)
            
            if not obj1:
                return {"status": "error", "message": f"Object '{object1}' not found"}
            if not obj2:
                return {"status": "error", "message": f"Object '{object2}' not found"}
            
            min_dist = obj1.Shape.distance(obj2.Shape)
            
            return {
                "status": "success",
                "objects": [object1, object2],
                "minimum_distance": min_dist,
                "required_clearance": min_clearance,
                "meets_requirement": min_dist >= min_clearance
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    def validate_dimensions(self, object_name: str,
                            requirements: Dict[str, float]) -> Dict[str, Any]:
        """Validate object dimensions against requirements."""
        if not self.is_available():
            return {"status": "error", "message": "No CAD platform available"}
        try:
            bbox = self.measure_bounding_box(object_name)
            if bbox.get("status") != "success":
                return bbox
            
            results = []
            all_pass = True
            
            for dim, req in requirements.items():
                if isinstance(req, dict):
                    target = req.get("target", 0)
                    tolerance = req.get("tolerance", 0)
                    actual = bbox.get(dim, 0)
                    
                    within_tolerance = abs(actual - target) <= tolerance
                    if not within_tolerance:
                        all_pass = False
                    
                    results.append({
                        "dimension": dim,
                        "target": target,
                        "actual": actual,
                        "tolerance": tolerance,
                        "pass": within_tolerance
                    })
                else:
                    actual = bbox.get(dim, 0)
                    within_tolerance = abs(actual - req) <= 0.1
                    if not within_tolerance:
                        all_pass = False
                    
                    results.append({
                        "dimension": dim,
                        "target": req,
                        "actual": actual,
                        "pass": within_tolerance
                    })
            
            return {
                "status": "success",
                "object": object_name,
                "all_pass": all_pass,
                "results": results
            }
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    # Export operations
    def export_step(self, object_name: Optional[str] = None,
                    file_path: str = "output.step") -> bool:
        """Export object to STEP format."""
        if not self.is_available():
            return False
        try:
            import Part
            doc = self.FreeCAD.ActiveDocument
            
            if object_name:
                obj = self._find_feature(object_name)
                if not obj:
                    return False
                Part.export([obj], file_path)
            else:
                objects = [obj for obj in doc.Objects if obj.TypeId.startswith('Part::')]
                Part.export(objects, file_path)
            return True
        except Exception:
            return False
    
    def export_iges(self, object_name: Optional[str] = None,
                    file_path: str = "output.iges") -> bool:
        """Export object to IGES format."""
        if not self.is_available():
            return False
        try:
            import Part
            doc = self.FreeCAD.ActiveDocument
            
            if object_name:
                obj = self._find_feature(object_name)
                if not obj:
                    return False
                Part.export([obj], file_path)
            else:
                objects = [obj for obj in doc.Objects if obj.TypeId.startswith('Part::')]
                Part.export(objects, file_path)
            return True
        except Exception:
            return False
    
    def export_stl(self, object_name: Optional[str] = None,
                   file_path: str = "output.stl",
                   linear_deflection: float = 0.1,
                   angular_deflection: float = 5.0) -> bool:
        """Export object to STL format."""
        if not self.is_available():
            return False
        try:
            import Part
            import Mesh
            doc = self.FreeCAD.ActiveDocument
            
            if object_name:
                obj = self._find_feature(object_name)
                if not obj:
                    return False
                mesh = Mesh.Mesh()
                mesh.addMesh(Mesh.Mesh(obj.Shape.tessellate(linear_deflection)))
                mesh.write(file_path)
            else:
                objects = [obj for obj in doc.Objects if obj.TypeId.startswith('Part::')]
                mesh = Mesh.Mesh()
                for obj in objects:
                    mesh.addMesh(Mesh.Mesh(obj.Shape.tessellate(linear_deflection)))
                mesh.write(file_path)
            return True
        except Exception:
            return False
    
    def export_fcstd(self, file_path: str) -> bool:
        """Save document as FCStd (FreeCAD native format)."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            if doc:
                doc.saveAs(file_path)
                return True
            return False
        except Exception:
            return False
    
    def export_dxf(self, object_name: Optional[str] = None,
                   file_path: str = "output.dxf") -> bool:
        """Export 2D sketch to DXF format."""
        if not self.is_available():
            return False
        try:
            doc = self.FreeCAD.ActiveDocument
            
            if object_name:
                obj = self._find_sketch(object_name)
                if not obj:
                    return False
                import Import
                Import.export([obj], file_path)
                return True
            return False
        except Exception:
            return False
    
    # Feature operations
    def pad(self, sketch_name: str, length: float,
            direction: Tuple[float, float, float] = (0, 0, 1),
            body_name: str = "Body") -> bool:
        """Create a pad (extrude) feature."""
        return False
    
    def pocket(self, sketch_name: str, length: float,
               direction: Tuple[float, float, float] = (0, 0, 1),
               body_name: str = "Body") -> bool:
        """Create a pocket (cut) feature."""
        return False
    
    def hole(self, diameter: float, positions: List[Tuple[float, float, float]],
             body_name: str = "Body") -> bool:
        """Create holes at specified positions."""
        return False
    
    def revolve(self, sketch_name: str, angle: float = 360,
                axis: Tuple[float, float, float] = (0, 0, 1),
                body_name: str = "Body") -> bool:
        """Create a revolve feature."""
        return False
    
    def fillet(self, edge_indices: List[int], radius: float,
               body_name: str = "Body") -> bool:
        """Apply fillet to edges."""
        return False
    
    def chamfer(self, edge_indices: List[int], distance: float,
                body_name: str = "Body") -> bool:
        """Apply chamfer to edges."""
        return False
    
    def boolean_union(self, objects: List[str],
                      body_name: str = "Body") -> bool:
        """Perform boolean union operation."""
        return False
    
    def boolean_cut(self, tool_object: str,
                    body_name: str = "Body") -> bool:
        """Perform boolean cut operation."""
        return False
    
    def linear_pattern(self, feature_name: str, count: int,
                       direction: Tuple[float, float, float],
                       body_name: str = "Body") -> bool:
        """Create a linear pattern of features."""
        return False
    
    def circular_pattern(self, feature_name: str, count: int,
                         angle: float, axis: Tuple[float, float, float],
                         body_name: str = "Body") -> bool:
        """Create a circular pattern of features."""
        return False
    
    def mirror(self, feature_name: str, plane: str = "XY",
               body_name: str = "Body") -> bool:
        """Create a mirror of a feature."""
        return False
    
    # Geometry operations
    def measure_bounding_box(self, object_name: str) -> Dict[str, Any]:
        """Calculate bounding box of an object."""
        return {"status": "error", "message": "Not implemented"}
    
    def measure_volume(self, object_name: str) -> Dict[str, Any]:
        """Calculate volume of an object."""
        return {"status": "error", "message": "Not implemented"}
    
    def measure_surface_area(self, object_name: str) -> Dict[str, Any]:
        """Calculate surface area of an object."""
        return {"status": "error", "message": "Not implemented"}
    
    def validate_topology(self, object_name: str) -> Dict[str, Any]:
        """Validate topology of an object."""
        return {"status": "error", "message": "Not implemented"}
    
    def measure_feature(self, object_name: str, feature_type: str,
                        feature_index: int = 0) -> Dict[str, Any]:
        """Measure specific feature properties."""
        return {"status": "error", "message": "Not implemented"}
    
    def check_collision(self, object1: str, object2: str) -> Dict[str, Any]:
        """Check for collision between two objects."""
        return {"status": "error", "message": "Not implemented"}
    
    def check_clearance(self, object1: str, object2: str,
                        min_clearance: float) -> Dict[str, Any]:
        """Check minimum clearance between two objects."""
        return {"status": "error", "message": "Not implemented"}
    
    def validate_dimensions(self, object_name: str,
                            requirements: Dict[str, float]) -> Dict[str, Any]:
        """Validate object dimensions against requirements."""
        return {"status": "error", "message": "Not implemented"}
    
    # Export operations
    def export_step(self, object_name: Optional[str] = None,
                    file_path: str = "output.step") -> bool:
        """Export object to STEP format."""
        return False
    
    def export_iges(self, object_name: Optional[str] = None,
                    file_path: str = "output.iges") -> bool:
        """Export object to IGES format."""
        return False
    
    def export_stl(self, object_name: Optional[str] = None,
                   file_path: str = "output.stl",
                   linear_deflection: float = 0.1,
                   angular_deflection: float = 5.0) -> bool:
        """Export object to STL format."""
        return False
    
    def export_fcstd(self, file_path: str) -> bool:
        """Save document as FCStd (FreeCAD native format)."""
        return False
    
    def export_dxf(self, object_name: Optional[str] = None,
                   file_path: str = "output.dxf") -> bool:
        """Export 2D sketch to DXF format."""
        return False


class CADPlatformDetector:
    """Detects available CAD platforms on the system."""
    
    def __init__(self):
        self.platforms: Dict[str, CADPlatform] = {
            'freecad': FreeCADPlatform(),
        }
        self.selected_platform: Optional[str] = None
    
    def _supports_interactive_prompt(self) -> bool:
        """Return True when we can safely prompt the user for a CAD selection."""
        try:
            return hasattr(sys.stdin, "isatty") and sys.stdin.isatty()
        except Exception:
            return False
    
    def detect_available_platforms(self) -> List[str]:
        """Detect which CAD platforms are available."""
        available = []
        for name, platform in self.platforms.items():
            if platform.is_available():
                available.append(name)
        return available
    
    def get_platform(self, name: str) -> Optional[CADPlatform]:
        """Get a specific CAD platform by name."""
        platform = self.platforms.get(name.lower())
        if platform and platform.is_available():
            return platform
        return None
    
    def get_selected_platform(self) -> Optional[str]:
        """Return the currently selected CAD platform name."""
        return self.selected_platform
    
    def select_platform(self, prompt_for_input: bool = True) -> Optional[str]:
        """Select a CAD platform with an optional user prompt."""
        available = self.detect_available_platforms()
        if not available:
            self.selected_platform = None
            print("No CAD software detected on this system.")
            print("Please install one of the supported CAD platforms:")
            for name in self.platforms.keys():
                print(f"  - {name}")
            return None

        if len(available) == 1:
            self.selected_platform = available[0]
            return available[0]

        if prompt_for_input and self._supports_interactive_prompt():
            print("Available CAD platforms:")
            for i, name in enumerate(available, 1):
                print(f"  {i}. {name}")

            try:
                choice = input(f"Select CAD platform (1-{len(available)}): ")
                index = int(choice) - 1
                if 0 <= index < len(available):
                    self.selected_platform = available[index]
                    return self.selected_platform
            except (ValueError, EOFError):
                pass

        self.selected_platform = available[0]
        return available[0]
    
    def ensure_selected_platform(self, prompt_for_input: bool = True) -> Optional[str]:
        """Ensure a platform is selected and return the chosen name."""
        if self.selected_platform:
            platform = self.get_platform(self.selected_platform)
            if platform is not None:
                return self.selected_platform
            self.selected_platform = None

        return self.select_platform(prompt_for_input=prompt_for_input)
    
    def get_default_platform(self) -> Optional[CADPlatform]:
        """Get the active CAD platform, prompting the user when interactive input is available."""
        selected_name = self.ensure_selected_platform(prompt_for_input=self._supports_interactive_prompt())
        if not selected_name:
            return None
        return self.get_platform(selected_name)
    
    def prompt_user_selection(self) -> Optional[str]:
        """Prompt user to select which CAD software is installed."""
        return self.ensure_selected_platform(prompt_for_input=True)


# Global detector instance
_detector = None

def get_cad_detector() -> CADPlatformDetector:
    """Get the global CAD platform detector instance."""
    global _detector
    if _detector is None:
        _detector = CADPlatformDetector()
    return _detector