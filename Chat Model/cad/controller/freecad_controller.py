"""
FreeCADController - Main controller for CAD operations
Provides a unified interface for all CAD operations with automatic validation.
"""

import json
from typing import Dict, Any, Optional, List, Tuple

from cad.controller.document import DocumentController
from cad.controller.sketch import SketchController
from cad.controller.features import FeatureController
from cad.controller.geometry import GeometryController
from cad.controller.export import ExportController
from cad.controller.cad_platform import get_cad_detector
from geometry_validator import GeometryValidator, ValidationStatus
from sketch_analyzer import SketchAnalyzer


class FreeCADController:
    """
    Main controller for CAD operations.
    Provides a clean interface for AI-driven CAD operations.
    Automatically runs geometry validation after feature operations.
    """
    
    def __init__(self, document_name: str = "AI_Document", auto_validate: bool = True):
        """
        Initialize the FreeCAD controller.
        
        Args:
            document_name: Name for the new document
            auto_validate: If True, run geometry validation after feature operations
        """
        self.cad_platform = get_cad_detector().get_default_platform()
        self.auto_validate = auto_validate
        self.document_ctrl = DocumentController(document_name, self.cad_platform)
        self.sketch_ctrl = SketchController(self.document_ctrl, self.cad_platform)
        self.feature_ctrl = FeatureController(self.document_ctrl, self.cad_platform)
        self.geometry_ctrl = GeometryController(self.document_ctrl, self.cad_platform)
        self.export_ctrl = ExportController(self.document_ctrl, self.cad_platform)
        self.validator = GeometryValidator(self.cad_platform)
        self._last_object_name = None
    
    def execute_command(self, command: Dict[str, Any]) -> Dict[str, Any]:
        """
        Execute a single CAD command.
        
        Args:
            command: Command dictionary with operation and parameters
            
        Returns:
            Dict with status and results
        """
        operation = command.get("operation")
        params = command.get("parameters", {})
        
        if not operation:
            return {
                "status": "error",
                "message": "Command must have an 'operation' field"
            }
        
        # Route to appropriate controller
        if operation == "create_document":
            return self.document_ctrl.create_document(params.get("name"))
        
        elif operation == "create_body":
            return self.document_ctrl.create_body(params.get("body_name", "Body"))
        
        elif operation == "create_sketch":
            result = self.sketch_ctrl.create_sketch(
                body_name=params.get("body_name", "Body"),
                sketch_name=params.get("id", "Sketch001")
            )
            self._last_object_name = params.get("id", "Sketch001")
            return result
        
        elif operation == "add_line":
            return self.sketch_ctrl.add_line(
                start_point=tuple(params["start_point"]),
                end_point=tuple(params["end_point"]),
                sketch_name=params.get("sketch_name")
            )
        
        elif operation == "add_rectangle":
            return self.sketch_ctrl.add_rectangle(
                center=tuple(params["center"]),
                width=params["width"],
                height=params["height"],
                sketch_name=params.get("sketch_name")
            )
        
        elif operation == "add_circle":
            return self.sketch_ctrl.add_circle(
                center=tuple(params["center"]),
                radius=params["radius"],
                sketch_name=params.get("sketch_name")
            )
        
        elif operation == "add_arc":
            return self.sketch_ctrl.add_arc(
                center=tuple(params["center"]),
                radius=params["radius"],
                start_angle=params["start_angle"],
                end_angle=params["end_angle"],
                sketch_name=params.get("sketch_name")
            )
        
        elif operation == "add_constraint":
            return self.sketch_ctrl.add_constraint(
                constraint_type=params["constraint_type"],
                geometry_index=params["geometry_index"],
                value=params.get("value"),
                sketch_name=params.get("sketch_name")
            )
        
        elif operation == "pad":
            result = self.feature_ctrl.pad(
                sketch_name=params["sketch"],
                length=params["length"],
                direction=tuple(params.get("direction", [0, 0, 1])),
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = f"Pad_{params['sketch']}"
            return self._maybe_validate(result, "pad", params)

        elif operation == "pocket":
            result = self.feature_ctrl.pocket(
                sketch_name=params["sketch"],
                length=params["length"],
                direction=tuple(params.get("direction", [0, 0, 1])),
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = f"Pocket_{params['sketch']}"
            return self._maybe_validate(result, "pocket", params)

        elif operation == "hole":
            result = self.feature_ctrl.hole(
                diameter=params["diameter"],
                positions=[tuple(p) for p in params.get("positions", [[0, 0, 0]])],
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = "Hole"
            return self._maybe_validate(result, "hole", params)

        elif operation == "revolve":
            result = self.feature_ctrl.revolve(
                sketch_name=params["sketch"],
                angle=params.get("angle", 360),
                axis=tuple(params.get("axis", [0, 0, 1])),
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = f"Revolve_{params['sketch']}"
            return self._maybe_validate(result, "revolve", params)

        elif operation == "fillet":
            result = self.feature_ctrl.fillet(
                edge_indices=params["edge_indices"],
                radius=params["radius"],
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = "Fillet"
            return self._maybe_validate(result, "fillet", params)

        elif operation == "chamfer":
            result = self.feature_ctrl.chamfer(
                edge_indices=params["edge_indices"],
                distance=params["distance"],
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = "Chamfer"
            return self._maybe_validate(result, "chamfer", params)

        elif operation == "boolean_union":
            result = self.feature_ctrl.boolean_union(
                objects=params["objects"],
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = "BooleanUnion"
            return self._maybe_validate(result, "boolean_union", params)

        elif operation == "boolean_cut":
            result = self.feature_ctrl.boolean_cut(
                tool_object=params["tool_object"],
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = "BooleanCut"
            return self._maybe_validate(result, "boolean_cut", params)

        elif operation == "linear_pattern":
            result = self.feature_ctrl.linear_pattern(
                feature_name=params["feature"],
                count=params["count"],
                direction=tuple(params["direction"]),
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = "LinearPattern"
            return self._maybe_validate(result, "linear_pattern", params)

        elif operation == "circular_pattern":
            result = self.feature_ctrl.circular_pattern(
                feature_name=params["feature"],
                count=params["count"],
                angle=params["angle"],
                axis=tuple(params["axis"]),
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = "CircularPattern"
            return self._maybe_validate(result, "circular_pattern", params)

        elif operation == "mirror":
            result = self.feature_ctrl.mirror(
                feature_name=params["feature"],
                plane=params.get("plane", "XY"),
                body_name=params.get("body_name", "Body")
            )
            self._last_object_name = "Mirror"
            return self._maybe_validate(result, "mirror", params)
        
        # Validation operations (explicit)
        elif operation == "validate_geometry":
            return self._run_validation(params.get("object_name", self._last_object_name), 
                                         params.get("operation", "unknown"),
                                         params.get("requirements"))
        
        elif operation == "measure_bounding_box":
            return self.geometry_ctrl.measure_bounding_box(params["object_name"])
        
        elif operation == "measure_volume":
            return self.geometry_ctrl.measure_volume(params["object_name"])
        
        elif operation == "measure_surface_area":
            return self.geometry_ctrl.measure_surface_area(params["object_name"])
        
        elif operation == "validate_topology":
            return self.geometry_ctrl.validate_topology(params["object_name"])
        
        elif operation == "check_collision":
            return self.geometry_ctrl.check_collision(
                params["object1"], params["object2"]
            )
        
        elif operation == "check_clearance":
            return self.geometry_ctrl.check_clearance(
                params["object1"], params["object2"], params["min_clearance"]
            )
        
        elif operation == "validate_dimensions":
            return self.geometry_ctrl.validate_dimensions(
                params["object_name"], params["requirements"]
            )
        
        # Analysis operations
        elif operation == "analyze_cad_file":
            from cad_analyzer import CadFileAnalyzer
            analyzer = CadFileAnalyzer(self.cad_platform)
            return analyzer.analyze(params["file_path"])
        
        elif operation == "analyze_step":
            from cad_analyzer import StepAnalyzer
            analyzer = StepAnalyzer(self.cad_platform)
            return analyzer.analyze(params["file_path"]).to_dict()
        
        elif operation == "analyze_stl":
            from cad_analyzer import StlAnalyzer
            analyzer = StlAnalyzer(self.cad_platform)
            return analyzer.analyze(params["file_path"]).to_dict()
        
        elif operation == "analyze_fcstd":
            from cad_analyzer import FCStdAnalyzer
            analyzer = FCStdAnalyzer(self.cad_platform)
            return analyzer.analyze(params["file_path"]).to_dict()
        
        elif operation == "export_step":
            return self.export_ctrl.export_step(
                object_name=params.get("object_name"),
                file_path=params.get("file_path", "output.step")
            )
        
        elif operation == "export_iges":
            return self.export_ctrl.export_iges(
                object_name=params.get("object_name"),
                file_path=params.get("file_path", "output.iges")
            )
        
        elif operation == "export_stl":
            return self.export_ctrl.export_stl(
                object_name=params.get("object_name"),
                file_path=params.get("file_path", "output.stl"),
                linear_deflection=params.get("linear_deflection", 0.1),
                angular_deflection=params.get("angular_deflection", 5.0)
            )
        
        elif operation == "export_fcstd":
            return self.export_ctrl.export_fcstd(params.get("file_path", "output.fcstd"))
        
        elif operation == "export_dxf":
            return self.export_ctrl.export_dxf(
                object_name=params.get("object_name"),
                file_path=params.get("file_path", "output.dxf")
            )
        
        # Sketch analysis operations
        elif operation == "analyze_sketch_image":
            analyzer = SketchAnalyzer(self.cad_platform)
            if params.get("backend", "internal") == "sketch-to-cad":
                return analyzer.analyze_with_opensource_vectorizer(
                    params["file_path"],
                    auto_crop=params.get("auto_crop", True),
                    reference_points=params.get("reference_points"),
                    reference_length_mm=params.get("reference_length_mm"),
                    width_mm=params.get("width_mm"),
                    ortho_snap=params.get("ortho_snap", 0.0),
                )
            return analyzer.analyze(params["file_path"])
        
        elif operation == "sketch_to_freecad":
            analyzer = SketchAnalyzer(self.cad_platform)
            return analyzer.analyze_and_convert(
                params["file_path"],
                scale=params.get("scale", 1.0),
                backend=params.get("backend", "internal"),
                auto_crop=params.get("auto_crop", True),
                reference_points=params.get("reference_points"),
                reference_length_mm=params.get("reference_length_mm"),
                width_mm=params.get("width_mm"),
                ortho_snap=params.get("ortho_snap", 0.0),
            )
        
        else:
            return {
                "status": "error",
                "message": f"Unknown operation: {operation}"
            }
    
    def _maybe_validate(self, result: Dict[str, Any], operation: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """Run geometry validation after feature operations if auto_validate is enabled."""
        if not self.auto_validate or result.get("status") != "success":
            return result
        
        obj_name = params.get("body_name", "Body")
        # For features, the result might have a feature_name
        if "feature_name" in result:
            obj_name = result["feature_name"]
        
        validation_report = self.validator.validate_after_operation(obj_name, operation, params.get("requirements"))
        
        # Merge validation into result
        result["validation"] = validation_report.to_dict()
        if not validation_report.passed():
            result["validation_status"] = "failed"
            result["status"] = "validation_failed"
        else:
            result["validation_status"] = "passed"
        
        return result
    
    def _run_validation(self, object_name: str, operation: str, requirements: Dict[str, Any] = None) -> Dict[str, Any]:
        """Explicit validation command."""
        if not object_name:
            return {"status": "error", "message": "No object to validate"}
        
        report = self.validator.validate_after_operation(object_name, operation, requirements)
        return {
            "status": "success" if report.passed() else "validation_failed",
            "validation": report.to_dict()
        }

    def execute_commands(self, commands: List[Dict[str, Any]]) -> Dict[str, Any]:
        """
        Execute multiple CAD commands.
        
        Args:
            commands: List of command dictionaries
            
        Returns:
            Dict with status and results for each command
        """
        results = []
        for i, command in enumerate(commands):
            result = self.execute_command(command)
            result["command_index"] = i
            results.append(result)
        
        all_success = all(r.get("status") == "success" for r in results)
        
        return {
            "status": "success" if all_success else "error",
            "results": results
        }
    
    def execute_from_json(self, json_str: str) -> Dict[str, Any]:
        """
        Execute commands from a JSON string.
        
        Args:
            json_str: JSON string with commands
            
        Returns:
            Dict with status and results
        """
        try:
            data = json.loads(json_str)
            
            if "commands" in data:
                return self.execute_commands(data["commands"])
            elif "operation" in data:
                return self.execute_command(data)
            else:
                return {
                    "status": "error",
                    "message": "Invalid JSON format. Expected 'commands' array or single command object"
                }
        except json.JSONDecodeError as e:
            return {
                "status": "error",
                "message": f"Invalid JSON: {str(e)}"
            }
    
    def get_document_info(self) -> Dict[str, Any]:
        """Get information about the current document."""
        return self.document_ctrl.get_active_document()
    
    def get_objects(self) -> Dict[str, Any]:
        """Get all objects in the current document."""
        return self.document_ctrl.get_document_objects()
    
    def save_document(self, file_path: str) -> Dict[str, Any]:
        """Save the current document."""
        return self.document_ctrl.save_document(file_path)
    
    def close_document(self) -> Dict[str, Any]:
        """Close the current document."""
        return self.document_ctrl.close_document()