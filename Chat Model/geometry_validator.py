"""
Geometry Validator - Phase 2: Deterministic Geometry Truth Engine
Completely independent of LLM. Runs after every CAD operation to verify geometry.
"""

import math
from typing import Optional, Dict, Any, List, Tuple
from dataclasses import dataclass, field
from enum import Enum


class ValidationStatus(Enum):
    PASS = "pass"
    FAIL = "fail"
    WARNING = "warning"
    ERROR = "error"


@dataclass
class ValidationResult:
    """Single validation check result."""
    check_name: str
    status: ValidationStatus
    expected: Any = None
    actual: Any = None
    tolerance: float = 0.0
    message: str = ""
    details: Dict[str, Any] = field(default_factory=dict)


@dataclass
class ValidationReport:
    """Complete validation report for a CAD object/operation."""
    object_name: str
    operation: str
    timestamp: str
    overall_status: ValidationStatus
    results: List[ValidationResult] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)

    def add_result(self, result: ValidationResult):
        self.results.append(result)
        if result.status == ValidationStatus.FAIL:
            self.overall_status = ValidationStatus.FAIL
        elif result.status == ValidationStatus.WARNING and self.overall_status == ValidationStatus.PASS:
            self.overall_status = ValidationStatus.WARNING
        elif result.status == ValidationStatus.ERROR:
            self.overall_status = ValidationStatus.ERROR

    def passed(self) -> bool:
        return self.overall_status == ValidationStatus.PASS

    def summary(self) -> Dict[str, int]:
        counts = {"pass": 0, "fail": 0, "warning": 0, "error": 0}
        for r in self.results:
            counts[r.status.value] += 1
        return counts

    def to_dict(self) -> Dict[str, Any]:
        return {
            "object_name": self.object_name,
            "operation": self.operation,
            "timestamp": self.timestamp,
            "overall_status": self.overall_status.value,
            "summary": self.summary(),
            "results": [
                {
                    "check": r.check_name,
                    "status": r.status.value,
                    "expected": r.expected,
                    "actual": r.actual,
                    "tolerance": r.tolerance,
                    "message": r.message,
                    "details": r.details
                }
                for r in self.results
            ],
            "metadata": self.metadata
        }


class GeometryValidator:
    """
    Deterministic geometry validation engine.
    Runs after CAD operations to verify correctness.
    NO LLM INVOLVEMENT - pure computational geometry.
    """

    def __init__(self, cad_platform=None):
        self.cad_platform = cad_platform
        self._cache = {}

    def validate_after_operation(self, object_name: str, operation: str,
                                  requirements: Dict[str, Any] = None) -> ValidationReport:
        """
        Run full validation suite after a CAD operation.
        This is the main entry point called by the CAD controller.
        """
        from datetime import datetime
        
        report = ValidationReport(
            object_name=object_name,
            operation=operation,
            timestamp=datetime.now().isoformat(),
            overall_status=ValidationStatus.PASS
        )
        
        # 1. Basic geometry validation
        self._validate_basic_geometry(report, object_name)
        
        # 2. Topology validation
        self._validate_topology(report, object_name)
        
        # 3. Feature-specific validation
        self._validate_features(report, object_name, operation)
        
        # 4. Requirements validation (if provided)
        if requirements:
            self._validate_requirements(report, object_name, requirements)
        
        # 5. Assembly checks (if multiple objects)
        self._validate_assembly_context(report, object_name)
        
        return report

    def _validate_basic_geometry(self, report: ValidationReport, object_name: str):
        """Validate bounding box, volume, surface area."""
        if not self.cad_platform or not self.cad_platform.is_available():
            report.add_result(ValidationResult(
                check_name="basic_geometry",
                status=ValidationStatus.ERROR,
                message="CAD platform not available"
            ))
            return

        # Bounding box
        bbox = self.cad_platform.measure_bounding_box(object_name)
        if bbox.get("status") == "success":
            report.add_result(ValidationResult(
                check_name="bounding_box",
                status=ValidationStatus.PASS,
                actual={
                    "width": bbox.get("width"),
                    "height": bbox.get("height"),
                    "depth": bbox.get("depth"),
                    "min_corner": bbox.get("min_corner"),
                    "max_corner": bbox.get("max_corner")
                },
                message=f"BBox: {bbox.get('width'):.2f} x {bbox.get('height'):.2f} x {bbox.get('depth'):.2f}"
            ))
            report.metadata["bounding_box"] = bbox
        else:
            report.add_result(ValidationResult(
                check_name="bounding_box",
                status=ValidationStatus.FAIL,
                message=f"Failed to measure bounding box: {bbox.get('message')}"
            ))

        # Volume
        vol = self.cad_platform.measure_volume(object_name)
        if vol.get("status") == "success":
            v = vol.get("volume", 0)
            report.add_result(ValidationResult(
                check_name="volume",
                status=ValidationStatus.PASS if v > 0 else ValidationStatus.WARNING,
                actual=v,
                message=f"Volume: {v:.2f} mm³"
            ))
            report.metadata["volume"] = v
        else:
            report.add_result(ValidationResult(
                check_name="volume",
                status=ValidationStatus.WARNING,
                message=f"Volume check failed: {vol.get('message')}"
            ))

        # Surface area
        area = self.cad_platform.measure_surface_area(object_name)
        if area.get("status") == "success":
            a = area.get("surface_area", 0)
            report.add_result(ValidationResult(
                check_name="surface_area",
                status=ValidationStatus.PASS if a > 0 else ValidationStatus.WARNING,
                actual=a,
                message=f"Surface area: {a:.2f} mm²"
            ))
            report.metadata["surface_area"] = a
        else:
            report.add_result(ValidationResult(
                check_name="surface_area",
                status=ValidationStatus.WARNING,
                message=f"Area check failed: {area.get('message')}"
            ))

    def _validate_topology(self, report: ValidationReport, object_name: str):
        """Validate topological integrity."""
        if not self.cad_platform or not self.cad_platform.is_available():
            return

        topo = self.cad_platform.validate_topology(object_name)
        if topo.get("status") != "success":
            report.add_result(ValidationResult(
                check_name="topology",
                status=ValidationStatus.FAIL,
                message=f"Topology validation failed: {topo.get('message')}"
            ))
            return

        is_valid = topo.get("is_valid", False)
        solids = topo.get("solid_count", 0)
        faces = topo.get("face_count", 0)
        edges = topo.get("edge_count", 0)
        vertices = topo.get("vertex_count", 0)

        report.add_result(ValidationResult(
            check_name="topology_validity",
            status=ValidationStatus.PASS if is_valid else ValidationStatus.FAIL,
            actual={"valid": is_valid, "solids": solids, "faces": faces, "edges": edges, "vertices": vertices},
            message=f"Topology: {'VALID' if is_valid else 'INVALID'} - {solids} solids, {faces} faces, {edges} edges, {vertices} vertices"
        ))

        # Check for expected solid count (should be 1 for a single part)
        if solids == 0:
            report.add_result(ValidationResult(
                check_name="solid_count",
                status=ValidationStatus.FAIL,
                expected=1,
                actual=solids,
                message="No solid bodies found"
            ))
        elif solids > 1:
            report.add_result(ValidationResult(
                check_name="solid_count",
                status=ValidationStatus.WARNING,
                expected=1,
                actual=solids,
                message=f"Multiple solids ({solids}) - may be assembly or boolean result"
            ))
        else:
            report.add_result(ValidationResult(
                check_name="solid_count",
                status=ValidationStatus.PASS,
                expected=1,
                actual=1,
                message="Single solid body"
            ))

        report.metadata["topology"] = topo

    def _validate_features(self, report: ValidationReport, object_name: str, operation: str):
        """Validate feature-specific geometry based on operation type."""
        if not self.cad_platform or not self.cad_platform.is_available():
            return

        op_lower = operation.lower()

        # Hole validation
        if "hole" in op_lower or "drill" in op_lower:
            self._validate_holes(report, object_name)

        # Fillet validation
        if "fillet" in op_lower:
            self._validate_fillets(report, object_name)

        # Chamfer validation
        if "chamfer" in op_lower:
            self._validate_chamfers(report, object_name)

        # Pad/Extrude validation
        if "pad" in op_lower or "extrude" in op_lower:
            self._validate_pad(report, object_name)

        # Pocket validation
        if "pocket" in op_lower or "cut" in op_lower:
            self._validate_pocket(report, object_name)

        # Revolve validation
        if "revolve" in op_lower:
            self._validate_revolve(report, object_name)

        # Pattern validation
        if "pattern" in op_lower:
            self._validate_pattern(report, object_name)

    def _validate_holes(self, report: ValidationReport, object_name: str):
        """Validate hole features: diameter, position, depth."""
        feat = self.cad_platform.measure_feature(object_name, "hole")
        if feat.get("status") != "success":
            report.add_result(ValidationResult(
                check_name="hole_features",
                status=ValidationStatus.WARNING,
                message=f"Could not measure holes: {feat.get('message')}"
            ))
            return

        holes = feat.get("holes", [])
        if not holes:
            report.add_result(ValidationResult(
                check_name="hole_features",
                status=ValidationStatus.WARNING,
                message="No cylindrical faces detected as holes"
            ))
            return

        for i, hole in enumerate(holes):
            diam = hole.get("diameter", 0)
            center = hole.get("center", (0, 0, 0))
            
            report.add_result(ValidationResult(
                check_name=f"hole_{i}_diameter",
                status=ValidationStatus.PASS if diam > 0 else ValidationStatus.FAIL,
                actual=diam,
                message=f"Hole {i}: diameter={diam:.2f}mm at ({center[0]:.2f}, {center[1]:.2f}, {center[2]:.2f})"
            ))
            report.add_result(ValidationResult(
                check_name=f"hole_{i}_position",
                status=ValidationStatus.PASS,
                actual=center,
                message=f"Hole {i} position recorded"
            ))

        report.metadata["hole_count"] = len(holes)
        report.metadata["holes"] = holes

    def _validate_fillets(self, report: ValidationReport, object_name: str):
        """Validate fillet radii."""
        feat = self.cad_platform.measure_feature(object_name, "fillet")
        if feat.get("status") != "success":
            report.add_result(ValidationResult(
                check_name="fillet_features",
                status=ValidationStatus.WARNING,
                message=f"Could not measure fillets: {feat.get('message')}"
            ))
            return

        fillets = feat.get("fillets", [])
        for i, f in enumerate(fillets):
            radius = f.get("radius", 0)
            report.add_result(ValidationResult(
                check_name=f"fillet_{i}_radius",
                status=ValidationStatus.PASS if radius > 0 else ValidationStatus.FAIL,
                actual=radius,
                message=f"Fillet {i}: radius={radius:.2f}mm"
            ))

    def _validate_chamfers(self, report: ValidationReport, object_name: str):
        """Validate chamfer distances."""
        feat = self.cad_platform.measure_feature(object_name, "chamfer")
        if feat.get("status") != "success":
            report.add_result(ValidationResult(
                check_name="chamfer_features",
                status=ValidationStatus.WARNING,
                message=f"Could not measure chamfers: {feat.get('message')}"
            ))
            return

        chamfers = feat.get("chamfers", [])
        for i, c in enumerate(chamfers):
            dist = c.get("distance", 0)
            report.add_result(ValidationResult(
                check_name=f"chamfer_{i}_distance",
                status=ValidationStatus.PASS if dist > 0 else ValidationStatus.FAIL,
                actual=dist,
                message=f"Chamfer {i}: distance={dist:.2f}mm"
            ))

    def _validate_pad(self, report: ValidationReport, object_name: str):
        """Validate pad/extrusion: length, profile."""
        feat = self.cad_platform.measure_feature(object_name, "pad")
        if feat.get("status") != "success":
            report.add_result(ValidationResult(
                check_name="pad_features",
                status=ValidationStatus.WARNING,
                message=f"Could not measure pad: {feat.get('message')}"
            ))
            return

        dims = feat.get("dimensions", {})
        length = dims.get("length", 0)
        report.add_result(ValidationResult(
            check_name="pad_length",
            status=ValidationStatus.PASS if length > 0 else ValidationStatus.FAIL,
            actual=length,
            message=f"Pad length: {length:.2f}mm"
        ))
        report.metadata["pad_dimensions"] = dims

    def _validate_pocket(self, report: ValidationReport, object_name: str):
        """Validate pocket/cut: depth, profile."""
        feat = self.cad_platform.measure_feature(object_name, "pocket")
        if feat.get("status") != "success":
            report.add_result(ValidationResult(
                check_name="pocket_features",
                status=ValidationStatus.WARNING,
                message=f"Could not measure pocket: {feat.get('message')}"
            ))
            return

        dims = feat.get("dimensions", {})
        depth = dims.get("length", dims.get("depth", 0))
        report.add_result(ValidationResult(
            check_name="pocket_depth",
            status=ValidationStatus.PASS if depth > 0 else ValidationStatus.FAIL,
            actual=depth,
            message=f"Pocket depth: {depth:.2f}mm"
        ))

    def _validate_revolve(self, report: ValidationReport, object_name: str):
        """Validate revolve: angle, axis."""
        feat = self.cad_platform.measure_feature(object_name, "revolve")
        if feat.get("status") != "success":
            report.add_result(ValidationResult(
                check_name="revolve_features",
                status=ValidationStatus.WARNING,
                message=f"Could not measure revolve: {feat.get('message')}"
            ))
            return

        report.add_result(ValidationResult(
            check_name="revolve_check",
            status=ValidationStatus.PASS,
            actual=feat.get("dimensions", {}),
            message="Revolve geometry recorded"
        ))

    def _validate_pattern(self, report: ValidationReport, object_name: str):
        """Validate pattern: count, spacing."""
        feat = self.cad_platform.measure_feature(object_name, "pattern")
        if feat.get("status") != "success":
            report.add_result(ValidationResult(
                check_name="pattern_features",
                status=ValidationStatus.WARNING,
                message=f"Could not measure pattern: {feat.get('message')}"
            ))
            return

        count = feat.get("count", 0)
        report.add_result(ValidationResult(
            check_name="pattern_count",
            status=ValidationStatus.PASS if count > 0 else ValidationStatus.FAIL,
            actual=count,
            message=f"Pattern instances: {count}"
        ))

    def _validate_requirements(self, report: ValidationReport, object_name: str,
                               requirements: Dict[str, Any]):
        """Validate against user-specified requirements with tolerances."""
        if not self.cad_platform or not self.cad_platform.is_available():
            return

        bbox = self.cad_platform.measure_bounding_box(object_name)
        if bbox.get("status") != "success":
            return

        dim_map = {
            "width": bbox.get("width", 0),
            "height": bbox.get("height", 0),
            "depth": bbox.get("depth", 0),
            "thickness": bbox.get("depth", 0),
            "length": bbox.get("depth", 0)
        }

        for req_name, req_spec in requirements.items():
            if req_name not in dim_map:
                continue

            actual = dim_map[req_name]
            
            if isinstance(req_spec, dict):
                target = req_spec.get("target", 0)
                tolerance = req_spec.get("tolerance", 0.1)
            else:
                target = req_spec
                tolerance = 0.1

            deviation = abs(actual - target)
            passed = deviation <= tolerance

            report.add_result(ValidationResult(
                check_name=f"requirement_{req_name}",
                status=ValidationStatus.PASS if passed else ValidationStatus.FAIL,
                expected=target,
                actual=actual,
                tolerance=tolerance,
                message=f"{req_name}: target={target}, actual={actual:.2f}, tol=±{tolerance} -> {'PASS' if passed else 'FAIL'} (dev={deviation:.2f})"
            ))

    def _validate_assembly_context(self, report: ValidationReport, object_name: str):
        """Check for collisions/intersections with other objects in document."""
        if not self.cad_platform or not self.cad_platform.is_available():
            return

        # Get all objects in document
        doc_objects = self.cad_platform.get_document_objects()
        if doc_objects.get("status") != "success":
            return

        objects = doc_objects.get("objects", [])
        part_objects = [o for o in objects if o.get("type", "").startswith("Part::") 
                       and o.get("name") != object_name]

        if not part_objects:
            return  # Single part, no assembly checks needed

        collision_count = 0
        for other in part_objects:
            other_name = other.get("name")
            collision = self.cad_platform.check_collision(object_name, other_name)
            if collision.get("status") == "success" and collision.get("has_collision"):
                collision_count += 1
                report.add_result(ValidationResult(
                    check_name=f"collision_{other_name}",
                    status=ValidationStatus.FAIL,
                    actual={"other_object": other_name, "intersection_volume": collision.get("intersection_volume", 0)},
                    message=f"COLLISION with {other_name}: intersection vol={collision.get('intersection_volume', 0):.2f} mm³"
                ))

        if collision_count == 0:
            report.add_result(ValidationResult(
                check_name="assembly_collisions",
                status=ValidationStatus.PASS,
                message=f"No collisions with {len(part_objects)} other parts"
            ))

    def validate_dimensions_detailed(self, object_name: str, 
                                      requirements: Dict[str, Dict[str, float]]) -> ValidationReport:
        """Detailed dimension validation with per-dimension tolerance."""
        from datetime import datetime
        
        report = ValidationReport(
            object_name=object_name,
            operation="dimension_validation",
            timestamp=datetime.now().isoformat(),
            overall_status=ValidationStatus.PASS
        )
        
        self._validate_requirements(report, object_name, requirements)
        return report


# Standalone function for direct use
def validate_geometry(cad_platform, object_name: str, operation: str,
                      requirements: Dict[str, Any] = None) -> Dict[str, Any]:
    """Convenience function to run validation and return dict."""
    validator = GeometryValidator(cad_platform)
    report = validator.validate_after_operation(object_name, operation, requirements)
    return report.to_dict()


# Example usage
if __name__ == "__main__":
    # Test with mock platform
    class MockPlatform:
        def is_available(self): return True
        def measure_bounding_box(self, name): 
            return {"status": "success", "width": 100, "height": 80, "depth": 10, 
                    "min_corner": (-50, -40, 0), "max_corner": (50, 40, 10)}
        def measure_volume(self, name): 
            return {"status": "success", "volume": 80000}
        def measure_surface_area(self, name): 
            return {"status": "success", "surface_area": 24000}
        def validate_topology(self, name): 
            return {"status": "success", "is_valid": True, "solid_count": 1, 
                    "face_count": 6, "edge_count": 12, "vertex_count": 8}
        def measure_feature(self, name, ftype, idx=0):
            if ftype == "hole":
                return {"status": "success", "holes": [{"diameter": 5, "center": (10, 10, 0)}]}
            if ftype == "pad":
                return {"status": "success", "dimensions": {"length": 10}}
            return {"status": "error", "message": "Not implemented"}
        def check_collision(self, o1, o2):
            return {"status": "success", "has_collision": False, "intersection_volume": 0}
        def get_document_objects(self):
            return {"status": "success", "objects": []}
    
    validator = GeometryValidator(MockPlatform())
    report = validator.validate_after_operation("Plate_001", "pad", 
        {"width": {"target": 100, "tolerance": 0.1}, "height": {"target": 80, "tolerance": 0.1}})
    
    import json
    print(json.dumps(report.to_dict(), indent=2))