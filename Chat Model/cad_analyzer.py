"""
CAD File Analyzer - Phase 7: CAD File Analysis
Analyzes existing CAD files (STEP, IGES, FCStd, STL) and extracts
engineering information for AI consumption.
"""

import os
import json
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field, asdict
from pathlib import Path
from enum import Enum
import tempfile
import shutil


class FileFormat(Enum):
    STEP = "step"
    STP = "stp"
    IGES = "iges"
    IGS = "igs"
    FCSTD = "fcstd"
    STL = "stl"


@dataclass
class GeometryInfo:
    """Basic geometry information extracted from any CAD file."""
    file_path: str
    format: FileFormat
    units: str = "mm"
    
    # Bounding box
    bbox_min: Tuple[float, float, float] = (0, 0, 0)
    bbox_max: Tuple[float, float, float] = (0, 0, 0)
    width: float = 0
    height: float = 0
    depth: float = 0
    
    # Volume and area
    volume: float = 0
    surface_area: float = 0
    
    # Topology
    solid_count: int = 0
    face_count: int = 0
    edge_count: int = 0
    vertex_count: int = 0
    shell_count: int = 0
    wire_count: int = 0
    is_valid: bool = False
    
    # Assembly
    is_assembly: bool = False
    component_count: int = 0
    components: List[Dict[str, Any]] = field(default_factory=list)
    
    # Metadata
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class FeatureTreeNode:
    """Node in the FreeCAD feature tree."""
    name: str
    label: str
    type_id: str
    parent: Optional[str] = None
    children: List[str] = field(default_factory=list)
    properties: Dict[str, Any] = field(default_factory=dict)
    constraints: List[Dict[str, Any]] = field(default_factory=list)
    expressions: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)


@dataclass
class FCStdAnalysis:
    """Complete FCStd file analysis with feature tree."""
    file_path: str
    document_name: str
    feature_tree: Dict[str, FeatureTreeNode] = field(default_factory=dict)
    root_objects: List[str] = field(default_factory=list)
    bodies: List[str] = field(default_factory=list)
    sketches: List[str] = field(default_factory=list)
    parameters: Dict[str, Any] = field(default_factory=dict)
    geometry: Optional[GeometryInfo] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "file_path": self.file_path,
            "document_name": self.document_name,
            "feature_tree": {k: asdict(v) for k, v in self.feature_tree.items()},
            "root_objects": self.root_objects,
            "bodies": self.bodies,
            "sketches": self.sketches,
            "parameters": self.parameters,
            "geometry": self.geometry.to_dict() if self.geometry else None
        }


class StepAnalyzer:
    """Analyzes STEP/IGES files using OpenCascade via FreeCAD."""
    
    def __init__(self, cad_platform=None):
        self.cad_platform = cad_platform
    
    def analyze(self, file_path: str) -> GeometryInfo:
        """Analyze a STEP/IGES file and extract geometry info."""
        ext = Path(file_path).suffix.lower().lstrip('.')
        fmt = FileFormat(ext) if ext in [f.value for f in FileFormat] else FileFormat.STEP
        
        info = GeometryInfo(file_path=file_path, format=fmt)
        
        if not self.cad_platform or not self.cad_platform.is_available():
            info.metadata["error"] = "CAD platform not available"
            return info
        
        try:
            # Import the file into a new document
            doc_name = f"Analysis_{Path(file_path).stem}"
            self.cad_platform.create_document(doc_name)
            
            # Import STEP/IGES
            import Part
            shape = Part.read(file_path)
            
            # Analyze shape
            info = self._analyze_shape(shape, info)
            
            # Clean up
            self.cad_platform.FreeCAD.closeDocument(doc_name)
            
        except Exception as e:
            info.metadata["error"] = str(e)
        
        return info
    
    def _analyze_shape(self, shape, info: GeometryInfo) -> GeometryInfo:
        """Analyze a TopoDS_Shape and populate GeometryInfo."""
        try:
            # Bounding box
            bbox = shape.BoundBox
            info.bbox_min = (bbox.MinX, bbox.MinY, bbox.MinZ)
            info.bbox_max = (bbox.MaxX, bbox.MaxY, bbox.MaxZ)
            info.width = bbox.MaxX - bbox.MinX
            info.height = bbox.MaxY - bbox.MinY
            info.depth = bbox.MaxZ - bbox.MinZ
            
            # Volume and area
            info.volume = shape.Volume
            info.surface_area = shape.Area
            
            # Topology
            info.solid_count = len(shape.Solids)
            info.face_count = len(shape.Faces)
            info.edge_count = len(shape.Edges)
            info.vertex_count = len(shape.Vertexes)
            info.shell_count = len(shape.Shells)
            info.wire_count = len(shape.Wires)
            info.is_valid = shape.isValid()
            
            # Assembly detection
            if info.solid_count > 1:
                info.is_assembly = True
                info.component_count = info.solid_count
                for i, solid in enumerate(shape.Solids):
                    sbbox = solid.BoundBox
                    info.components.append({
                        "index": i,
                        "name": f"Component_{i}",
                        "bbox_min": (sbbox.MinX, sbbox.MinY, sbbox.MinZ),
                        "bbox_max": (sbbox.MaxX, sbbox.MaxY, sbbox.MaxZ),
                        "volume": solid.Volume
                    })
            
            # Extract units from STEP header if possible
            info.units = "mm"  # Default
            
        except Exception as e:
            info.metadata["analysis_error"] = str(e)
        
        return info


class StlAnalyzer:
    """Analyzes STL files (mesh-based)."""
    
    def __init__(self, cad_platform=None):
        self.cad_platform = cad_platform
    
    def analyze(self, file_path: str) -> GeometryInfo:
        """Analyze an STL file."""
        info = GeometryInfo(file_path=file_path, format=FileFormat.STL)
        
        if not self.cad_platform or not self.cad_platform.is_available():
            info.metadata["error"] = "CAD platform not available"
            return info
        
        try:
            import Mesh
            mesh = Mesh.Mesh(file_path)
            
            # Bounding box from mesh
            bbox = mesh.BoundBox
            info.bbox_min = (bbox.MinX, bbox.MinY, bbox.MinZ)
            info.bbox_max = (bbox.MaxX, bbox.MaxY, bbox.MaxZ)
            info.width = bbox.MaxX - bbox.MinX
            info.height = bbox.MaxY - bbox.MinY
            info.depth = bbox.MaxZ - bbox.MinZ
            
            # Volume and area from mesh
            info.volume = mesh.Volume
            info.surface_area = mesh.Area
            
            # Mesh topology
            info.face_count = len(mesh.Facets)
            info.vertex_count = len(mesh.Points)
            info.edge_count = info.face_count * 3 // 2  # Approximate
            info.solid_count = 1 if mesh.Volume > 0 else 0
            info.is_valid = True
            
        except Exception as e:
            info.metadata["error"] = str(e)
        
        return info


class FCStdAnalyzer:
    """Analyzes FreeCAD FCStd files - extracts feature tree and geometry."""
    
    def __init__(self, cad_platform=None):
        self.cad_platform = cad_platform
    
    def analyze(self, file_path: str) -> FCStdAnalysis:
        """Analyze an FCStd file completely."""
        analysis = FCStdAnalysis(file_path=file_path, document_name="")
        
        if not self.cad_platform or not self.cad_platform.is_available():
            analysis.parameters["error"] = "CAD platform not available"
            return analysis
        
        try:
            doc_name = f"Analysis_{Path(file_path).stem}"
            self.cad_platform.FreeCAD.open(file_path)
            doc = self.cad_platform.FreeCAD.getDocument(doc_name)
            analysis.document_name = doc.Name if doc else Path(file_path).stem
            
            # Build feature tree
            analysis.feature_tree = self._build_feature_tree(doc)
            analysis.root_objects = [obj.Name for obj in doc.Objects if not hasattr(obj, 'InList') or not obj.InList]
            analysis.bodies = [obj.Name for obj in doc.Objects if obj.TypeId == 'PartDesign::Body']
            analysis.sketches = [obj.Name for obj in doc.Objects if obj.TypeId == 'Sketcher::SketchObject']
            
            # Extract parameters
            analysis.parameters = self._extract_parameters(doc)
            
            # Also get geometry
            step_analyzer = StepAnalyzer(self.cad_platform)
            analysis.geometry = step_analyzer._analyze_from_document(doc)
            
            # Clean up
            self.cad_platform.FreeCAD.closeDocument(doc_name)
            
        except Exception as e:
            analysis.parameters["error"] = str(e)
        
        return analysis
    
    def _build_feature_tree(self, doc) -> Dict[str, FeatureTreeNode]:
        """Build the feature tree from document objects."""
        tree = {}
        
        # First pass: create all nodes
        for obj in doc.Objects:
            node = FeatureTreeNode(
                name=obj.Name,
                label=obj.Label,
                type_id=obj.TypeId,
                properties=self._extract_object_properties(obj)
            )
            tree[obj.Name] = node
        
        # Second pass: establish parent-child relationships
        for obj in doc.Objects:
            node = tree.get(obj.Name)
            if not node:
                continue
            
            # Find parent via InList or group membership
            parent_name = self._find_parent(obj, doc)
            if parent_name:
                node.parent = parent_name
                if parent_name in tree:
                    tree[parent_name].children.append(obj.Name)
            
            # Extract constraints for sketches
            if obj.TypeId == 'Sketcher::SketchObject':
                node.constraints = self._extract_sketch_constraints(obj)
            
            # Extract expressions
            node.expressions = self._extract_expressions(obj)
            
            # Extract dependencies
            node.dependencies = self._extract_dependencies(obj)
        
        return tree
    
    def _find_parent(self, obj, doc) -> Optional[str]:
        """Find the parent object in the feature tree."""
        # Check InList (PartDesign features)
        if hasattr(obj, 'InList'):
            for parent in obj.InList:
                if parent != obj:
                    return parent.Name
        
        # Check group membership
        for other in doc.Objects:
            if hasattr(other, 'Group') and obj in other.Group:
                return other.Name
            if hasattr(other, 'Components') and obj in other.Components:
                return other.Name
        
        return None
    
    def _extract_object_properties(self, obj) -> Dict[str, Any]:
        """Extract all properties from a FreeCAD object."""
        props = {}
        for prop_name in obj.PropertiesList:
            try:
                value = getattr(obj, prop_name)
                # Convert to serializable types
                if hasattr(value, '__iter__') and not isinstance(value, (str, bytes)):
                    props[prop_name] = list(value)
                else:
                    props[prop_name] = value
            except:
                props[prop_name] = str(type(value))
        return props
    
    def _extract_sketch_constraints(self, sketch) -> List[Dict[str, Any]]:
        """Extract constraints from a sketch."""
        constraints = []
        for c in sketch.Constraints:
            constraints.append({
                "type": c.Type,
                "first": c.First,
                "second": c.Second,
                "value": c.Value if hasattr(c, 'Value') else None,
                "driven": c.Driven
            })
        return constraints
    
    def _extract_expressions(self, obj) -> List[str]:
        """Extract expression bindings from an object."""
        expressions = []
        for prop_name in obj.PropertiesList:
            try:
                expr = obj.getExpression(prop_name)
                if expr:
                    expressions.append(f"{prop_name} = {expr}")
            except:
                pass
        return expressions
    
    def _extract_dependencies(self, obj) -> List[str]:
        """Extract object dependencies."""
        deps = []
        for prop_name in obj.PropertiesList:
            try:
                deps_list = obj.getDependencies(prop_name)
                if deps_list:
                    deps.extend([d.Name for d in deps_list])
            except:
                pass
        return list(set(deps))
    
    def _extract_parameters(self, doc) -> Dict[str, Any]:
        """Extract global parameters and spreadsheet data."""
        params = {}
        
        # Spreadsheet parameters
        for obj in doc.Objects:
            if obj.TypeId == 'Spreadsheet::Sheet':
                for cell in obj.PropertiesList:
                    if cell.startswith('<<') and cell.endswith('>>'):
                        try:
                            params[cell[2:-2]] = getattr(obj, cell)
                        except:
                            pass
        
        # Global document parameters
        try:
            params["document_properties"] = {
                "label": doc.Label,
                "comment": doc.Comment,
                "author": getattr(doc, 'Author', ''),
                "created": str(getattr(doc, 'Created', '')),
                "last_modified": str(getattr(doc, 'LastModified', '')),
            }
        except:
            pass
        
        return params
    
    def _analyze_from_document(self, doc) -> GeometryInfo:
        """Extract geometry from document without file I/O."""
        info = GeometryInfo(file_path="", format=FileFormat.FCSTD)
        
        # Find all Part::Feature objects
        parts = [obj for obj in doc.Objects if obj.TypeId.startswith('Part::')]
        
        if not parts:
            return info
        
        # For simplicity, analyze the first solid body
        bodies = [obj for obj in doc.Objects if obj.TypeId == 'PartDesign::Body']
        if bodies:
            body = bodies[0]
            if hasattr(body, 'Shape') and body.Shape:
                step_analyzer = StepAnalyzer(self.cad_platform)
                return step_analyzer._analyze_shape(body.Shape, info)
        
        return info


class CadFileAnalyzer:
    """Main entry point for analyzing CAD files of any supported format."""
    
    def __init__(self, cad_platform=None):
        self.cad_platform = cad_platform
        self.step_analyzer = StepAnalyzer(cad_platform)
        self.stl_analyzer = StlAnalyzer(cad_platform)
        self.fcstd_analyzer = FCStdAnalyzer(cad_platform)
    
    def analyze(self, file_path: str) -> Dict[str, Any]:
        """Analyze any supported CAD file."""
        if not os.path.exists(file_path):
            return {"error": f"File not found: {file_path}"}
        
        ext = Path(file_path).suffix.lower().lstrip('.')
        
        try:
            if ext in ['step', 'stp', 'iges', 'igs']:
                info = self.step_analyzer.analyze(file_path)
                return info.to_dict()
            
            elif ext == 'stl':
                info = self.stl_analyzer.analyze(file_path)
                return info.to_dict()
            
            elif ext == 'fcstd':
                analysis = self.fcstd_analyzer.analyze(file_path)
                return analysis.to_dict()
            
            else:
                return {"error": f"Unsupported format: {ext}"}
        
        except Exception as e:
            return {"error": f"Analysis failed: {str(e)}"}
    
    def analyze_batch(self, file_paths: List[str]) -> List[Dict[str, Any]]:
        """Analyze multiple files."""
        return [self.analyze(p) for p in file_paths]


# Integration with FreeCADController
ANALYSIS_OPERATIONS = {
    "analyze_step": {
        "description": "Analyze STEP/IGES file",
        "parameters": {"file_path": {"type": "string"}},
        "required": ["file_path"]
    },
    "analyze_stl": {
        "description": "Analyze STL file",
        "parameters": {"file_path": {"type": "string"}},
        "required": ["file_path"]
    },
    "analyze_fcstd": {
        "description": "Analyze FCStd file (feature tree + geometry)",
        "parameters": {"file_path": {"type": "string"}},
        "required": ["file_path"]
    },
    "analyze_cad_file": {
        "description": "Auto-detect format and analyze any CAD file",
        "parameters": {"file_path": {"type": "string"}},
        "required": ["file_path"]
    }
}


def add_analysis_to_controller(controller):
    """Add analysis operations to FreeCADController."""
    
    original_execute = controller.execute_command
    
    def execute_with_analysis(command: Dict[str, Any]) -> Dict[str, Any]:
        operation = command.get("operation")
        params = command.get("parameters", {})
        
        if operation == "analyze_cad_file":
            analyzer = CadFileAnalyzer(controller.cad_platform)
            return analyzer.analyze(params["file_path"])
        
        elif operation == "analyze_step":
            analyzer = StepAnalyzer(controller.cad_platform)
            return analyzer.analyze(params["file_path"]).to_dict()
        
        elif operation == "analyze_stl":
            analyzer = StlAnalyzer(controller.cad_platform)
            return analyzer.analyze(params["file_path"]).to_dict()
        
        elif operation == "analyze_fcstd":
            analyzer = FCStdAnalyzer(controller.cad_platform)
            return analyzer.analyze(params["file_path"]).to_dict()
        
        return original_execute(command)
    
    controller.execute_command = execute_with_analysis
    return controller


if __name__ == "__main__":
    # Demo with mock platform
    class MockPlatform:
        def is_available(self): return True
        def create_document(self, name): return True
        
        class FreeCAD:
            @staticmethod
            def open(path): pass
            @staticmethod
            def getDocument(name): return None
            @staticmethod
            def closeDocument(name): pass
    
    print("CAD File Analyzer - Phase 7")
    print("=" * 50)
    print("Supported formats:")
    for fmt in FileFormat:
        print(f"  .{fmt.value}")
    print()
    print("Operations:")
    for op, info in ANALYSIS_OPERATIONS.items():
        print(f"  {op}: {info['description']}")