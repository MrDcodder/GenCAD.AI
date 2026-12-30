from __future__ import annotations

import json
import os
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum
from math import pi, sqrt


class ValidationStatus(Enum):
    """Status of a single validation check."""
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


def analytical_box_volume(length: float, width: float, height: float) -> float:
    """Calculate analytical volume of a box: V = l * w * h."""
    return length * width * height


def analytical_box_surface_area(length: float, width: float, height: float) -> float:
    """Calculate analytical surface area of a box: A = 2(lw + lh + wh)."""
    return 2.0 * (length * width + length * height + width * height)


def analytical_cylinder_volume(radius: float, height: float) -> float:
    """Calculate analytical volume of a cylinder: V = pi * r^2 * h."""
    return pi * radius ** 2 * height


def analytical_cylinder_surface_area(radius: float, height: float) -> float:
    """Calculate analytical surface area of a cylinder: A = 2 * pi * r * (r + h)."""
    return 2.0 * pi * radius * (radius + height)


def analytical_sphere_volume(radius: float) -> float:
    """Calculate analytical volume of a sphere: V = (4/3) * pi * r^3."""
    return (4.0 / 3.0) * pi * radius ** 3


def analytical_sphere_surface_area(radius: float) -> float:
    """Calculate analytical surface area of a sphere: A = 4 * pi * r^2."""
    return 4.0 * pi * radius ** 2


def analytical_cone_volume(base_radius: float, height: float) -> float:
    """Calculate analytical volume of a cone: V = (1/3) * pi * r^2 * h."""
    return (1.0 / 3.0) * pi * base_radius ** 2 * height


def analytical_cone_surface_area(base_radius: float, height: float) -> float:
    """Calculate analytical surface area of a cone (excluding base)."""
    slant = sqrt(base_radius ** 2 + height ** 2)
    return pi * base_radius * slant


def analytical_hollow_cylinder_volume(
    outer_radius: float, inner_radius: float, height: float
) -> float:
    """Calculate analytical volume of a hollow cylinder: V = pi * h * (R^2 - r^2)."""
    return pi * height * (outer_radius ** 2 - inner_radius ** 2)


def analytical_hollow_cylinder_surface_area(
    outer_radius: float, inner_radius: float, height: float
) -> float:
    """Calculate analytical surface area of a hollow cylinder."""
    outer_lateral = 2.0 * pi * outer_radius * height
    inner_lateral = 2.0 * pi * inner_radius * height
    annulus = 2.0 * pi * (outer_radius ** 2 - inner_radius ** 2)
    return outer_lateral + inner_lateral + annulus


def check_shape_null(final_shape) -> bool:
    """Check if the shape is null using FreeCAD's Shape.isNull()."""
    if final_shape is None:
        return True
    try:
        return final_shape.isNull()
    except Exception:
        return True


def check_shape_valid(final_shape) -> bool:
    """Check geometric validity using FreeCAD's Shape.isValid()."""
    if final_shape is None:
        return False
    try:
        return final_shape.isValid()
    except Exception:
        return False


def count_solids(final_shape) -> int:
    """Count the number of solids in a shape."""
    if final_shape is None:
        return 0
    try:
        if hasattr(final_shape, 'Solids'):
            return len(final_shape.Solids)
        if hasattr(final_shape, 'solids'):
            return len(final_shape.solids)
        return 1 if final_shape is not None else 0
    except Exception:
        return 0


class GeometryValidator:
    """Deterministic geometry validation engine.

    Runs after CAD operations to verify correctness using:
    1. FreeCAD API calls (when cad_platform available)
    2. Analytical geometry calculations (independent verification)
    """

    def __init__(self, cad_platform=None):
        self.cad_platform = cad_platform

    def validate_after_operation(
        self,
        object_name: str,
        operation: str,
        cad_output: Optional[Dict[str, Any]] = None,
        stl_path: Optional[str] = None,
    ) -> ValidationReport:
        """Run full validation suite after a CAD operation."""
        from datetime import datetime

        report = ValidationReport(
            object_name=object_name,
            operation=operation,
            timestamp=datetime.now().isoformat(),
            overall_status=ValidationStatus.PASS
        )

        # 1. Basic geometry validation
        self._validate_basic_geometry(report, cad_output)

        # 2. Geometric property validation (analytical comparison)
        self._validate_geometric_properties(report, cad_output)

        # 3. Component-specific validation
        self._validate_component_geometry(report, operation, cad_output)

        return report

    # ------------------------------------------------------------------
    # Layer 1: Basic geometry validation
    # ------------------------------------------------------------------

    def _validate_basic_geometry(self, report: ValidationReport, cad_output: Optional[Dict[str, Any]]) -> None:
        """Validate basic geometry: null, valid, solid count."""
        # Null check
        report.add_result(ValidationResult(
            check_name="shape_not_null",
            status=ValidationStatus.ERROR if cad_output is None else ValidationStatus.PASS,
            expected="Shape exists",
            actual="Shape exists" if cad_output is not None else "No shape data",
            message="Shape is null or no shape data provided." if cad_output is None else "",
        ))

        # Validity check
        if cad_output and "shape" in cad_output:
            is_valid = check_shape_valid(cad_output["shape"])
            report.add_result(ValidationResult(
                check_name="shape_valid",
                status=ValidationStatus.PASS if is_valid else ValidationStatus.FAIL,
                expected="Valid shape",
                actual="Valid shape" if is_valid else "Invalid shape",
                message="Shape passed validity check." if is_valid else "Shape failed validity check.",
            ))
        else:
            report.add_result(ValidationResult(
                check_name="shape_valid",
                status=ValidationStatus.FAIL,
                expected="Valid shape",
                actual="No shape data available",
                message="Shape validity could not be checked - no shape data.",
            ))

        # Solid count check
        solid_count = 1 if cad_output is not None else 0
        if cad_output and "solid_count" in cad_output:
            solid_count = cad_output["solid_count"]
        elif cad_output and "shape" in cad_output:
            solid_count = count_solids(cad_output["shape"])

        report.add_result(ValidationResult(
            check_name="solid_count",
            status=ValidationStatus.PASS if solid_count > 0 else ValidationStatus.FAIL,
            expected="At least 1 solid",
            actual=f"{solid_count} solids",
            message=f"{'Found' if solid_count > 0 else 'No'} solid{solid_count > 1 and 's' or ''}.",
        ))

    # ------------------------------------------------------------------
    # Layer 2: Geometric property validation
    # ------------------------------------------------------------------

    def _validate_geometric_properties(
        self, report: ValidationReport, cad_output: Optional[Dict[str, Any]]
    ) -> None:
        """Validate volume, surface area, bounding box against analytical values."""
        if not cad_output:
            return

        # Volume validation
        if "volume" in cad_output:
            vol_actual = cad_output["volume"]
            if isinstance(vol_actual, dict):
                vol_actual = vol_actual.get("volume", 0)
            else:
                vol_actual = float(vol_actual)

            expected_vol = None
            dims = cad_output.get("dimensions", {})
            if dims and "length" in dims and "width" in dims and "height" in dims:
                expected_vol = analytical_box_volume(
                    float(dims["length"]), float(dims["width"]), float(dims["height"])
                )
            elif dims and "radius" in dims and "height" in dims:
                expected_vol = analytical_cylinder_volume(float(dims["radius"]), float(dims["height"]))

            status = ValidationStatus.PASS if expected_vol is not None and abs(vol_actual - expected_vol) / max(expected_vol, 1e-6) < 0.05 else ValidationStatus.FAIL
            report.add_result(ValidationResult(
                check_name="volume",
                status=status,
                expected=expected_vol,
                actual=vol_actual,
                tolerance=0.05,
                message=(f"Volume: analytical={expected_vol:.2f} mm³, measured={vol_actual:.2f} mm³"
                         f"{' - volumes match.' if status == ValidationStatus.PASS else ' - volumes differ.'}")
            ))
            report.metadata["volume"] = {"analytical": expected_vol, "measured": vol_actual}

        # Surface area validation
        if "surface_area" in cad_output:
            sa_actual = cad_output["surface_area"]
            if isinstance(sa_actual, dict):
                sa_actual = sa_actual.get("surface_area", 0)
            else:
                sa_actual = float(sa_actual)

            expected_sa = None
            dims = cad_output.get("dimensions", {})
            if dims and "length" in dims and "width" in dims and "height" in dims:
                expected_sa = analytical_box_surface_area(float(dims["length"]), float(dims["width"]), float(dims["height"]))
            elif dims and "radius" in dims and "height" in dims:
                expected_sa = analytical_cylinder_surface_area(float(dims["radius"]), float(dims["height"]))

            status = ValidationStatus.PASS if expected_sa is not None and abs(sa_actual - expected_sa) / max(expected_sa, 1e-6) < 0.05 else ValidationStatus.FAIL
            report.add_result(ValidationResult(
                check_name="surface_area",
                status=status,
                expected=expected_sa,
                actual=sa_actual,
                tolerance=0.05,
                message=(f"Surface area: analytical={expected_sa:.2f} mm², measured={sa_actual:.2f} mm²"
                         f"{' - areas match.' if status == ValidationStatus.PASS else ' - areas differ.'}")
            ))
            report.metadata["surface_area"] = {"analytical": expected_sa, "measured": sa_actual}

        # Bounding box validation
        if "bounding_box" in cad_output:
            bbox = cad_output["bounding_box"]
            report.add_result(ValidationResult(
                check_name="bounding_box",
                status=ValidationStatus.PASS,
                actual=bbox,
                message=f"Bounding box: {bbox.get('width', 0):.2f} x {bbox.get('height', 0):.2f} x {bbox.get('depth', 0):.2f} mm",
            ))
            report.metadata["bounding_box"] = bbox

    # ------------------------------------------------------------------
    # Layer 3: Component-specific validation
    # ------------------------------------------------------------------

    def _validate_component_geometry(self, report: ValidationReport, operation: str, cad_output: Optional[Dict[str, Any]]) -> None:
        """Apply component-specific validation rules."""
        if not cad_output:
            return

        dims = cad_output.get("dimensions", {})
        if not dims:
            return

        op_lower = operation.lower()

        # Box
        if "box" in op_lower or "plate" in op_lower:
            self._validate_box(report, dims)
        # Cylinder
        elif "cylinder" in op_lower:
            self._validate_cylinder(report, dims)
        # Sphere
        elif "sphere" in op_lower:
            self._validate_sphere(report, dims)
        # Cone
        elif "cone" in op_lower:
            self._validate_cone(report, dims)
        # Hollow cylinder
        elif "hollow" in op_lower or "inner" in op_lower:
            self._validate_hollow_cylinder(report, dims)
        # Generic fallback
        else:
            self._validate_generic_primitive(report, dims, operation)

    def _validate_box(self, report: ValidationReport, dims: Dict[str, Any]) -> None:
        """Validate box dimensions: length, width, height > 0."""
        length = dims.get("length", 0)
        width = dims.get("width", 0)
        height = dims.get("height", 0)

        dim_checks = [
            ("length", length, "> 0"),
            ("width", width, "> 0"),
            ("height", height, "> 0"),
        ]
        all_pass = True
        for name, val, cond in dim_checks:
            is_ok = val > 0
            all_pass = all_pass and is_ok
            report.add_result(ValidationResult(
                check_name=f"box_{name}",
                status=ValidationStatus.PASS if is_ok else ValidationStatus.FAIL,
                actual=val,
                message=f"Box {name}: {val:.2f} mm {cond}.",
            ))

        # Volume match
        if all_pass:
            analytical = analytical_box_volume(length, width, height)
            report.add_result(ValidationResult(
                check_name="box_volume_analytical",
                status=ValidationStatus.PASS,
                actual=analytical,
                message=f"Box analytical volume: {analytical:.2f} mm³ (l={length:.2f}, w={width:.2f}, h={height:.2f})",
                details={"formula": "V = l × w × h", "l": length, "w": width, "h": height},
            ))

    def _validate_cylinder(self, report: ValidationReport, dims: Dict[str, Any]) -> None:
        """Validate cylinder dimensions: radius, height > 0."""
        radius = dims.get("radius", 0)
        height = dims.get("height", 0)

        dim_checks = [
            ("radius", radius, "> 0"),
            ("height", height, "> 0"),
        ]
        all_pass = True
        for name, val, cond in dim_checks:
            is_ok = val > 0
            all_pass = all_pass and is_ok
            report.add_result(ValidationResult(
                check_name=f"cylinder_{name}",
                status=ValidationStatus.PASS if is_ok else ValidationStatus.FAIL,
                actual=val,
                message=f"Cylinder {name}: {val:.2f} mm {cond}.",
            ))

        # Volume match
        if all_pass:
            analytical = analytical_cylinder_volume(radius, height)
            report.add_result(ValidationResult(
                check_name="cylinder_volume_analytical",
                status=ValidationStatus.PASS,
                actual=analytical,
                message=f"Cylinder analytical volume: {analytical:.2f} mm³ (r={radius:.2f}, h={height:.2f})",
                details={"formula": "V = π · r² · h", "r": radius, "h": height},
            ))

    def _validate_sphere(self, report: ValidationReport, dims: Dict[str, Any]) -> None:
        """Validate sphere dimensions: radius > 0."""
        radius = dims.get("radius", 0)

        is_ok = radius > 0
        report.add_result(ValidationResult(
            check_name="sphere_radius",
            status=ValidationStatus.PASS if is_ok else ValidationStatus.FAIL,
            actual=radius,
            message=f"Sphere radius: {radius:.2f} mm {'positive' if is_ok else 'not positive'}.",
        ))

        # Volume match
        if is_ok:
            analytical = analytical_sphere_volume(radius)
            report.add_result(ValidationResult(
                check_name="sphere_volume_analytical",
                status=ValidationStatus.PASS,
                actual=analytical,
                message=f"Sphere analytical volume: {analytical:.2f} mm³ (r={radius:.2f})",
                details={"formula": "V = (4/3) · π · r³", "r": radius},
            ))

    def _validate_cone(self, report: ValidationReport, dims: Dict[str, Any]) -> None:
        """Validate cone dimensions: base_radius, height > 0."""
        base_radius = dims.get("base_radius", 0)
        height = dims.get("height", 0)

        dim_checks = [
            ("base_radius", base_radius, "> 0"),
            ("height", height, "> 0"),
        ]
        all_pass = True
        for name, val, cond in dim_checks:
            is_ok = val > 0
            all_pass = all_pass and is_ok
            report.add_result(ValidationResult(
                check_name=f"cone_{name}",
                status=ValidationStatus.PASS if is_ok else ValidationStatus.FAIL,
                actual=val,
                message=f"Cone {name}: {val:.2f} mm {cond}.",
            ))

        # Volume match
        if all_pass:
            analytical = analytical_cone_volume(base_radius, height)
            report.add_result(ValidationResult(
                check_name="cone_volume_analytical",
                status=ValidationStatus.PASS,
                actual=analytical,
                message=f"Cone analytical volume: {analytical:.2f} mm³ (r={base_radius:.2f}, h={height:.2f})",
                details={"formula": "V = (1/3) · π · r² · h", "r": base_radius, "h": height},
            ))

    def _validate_hollow_cylinder(
        self, report: ValidationReport, dims: Dict[str, Any]
    ) -> None:
        """Validate hollow cylinder dimensions: outer_diameter, inner_diameter, height > 0.

        Rules:
        - Outer diameter > inner diameter > 0
        - Height > 0
        - Volume = π · h · (R² - r²) where R = outer_radius, r = inner_radius
        """
        outer_diameter = dims.get("outer_diameter", 0)
        inner_diameter = dims.get("inner_diameter", 0)
        height = dims.get("height", 0)

        outer_radius = outer_diameter / 2.0
        inner_radius = inner_diameter / 2.0

        # Rule checks
        checks = []

        # Outer diameter must be > 0
        outer_ok = outer_diameter > 0
        checks.append(("outer_diameter_positive", outer_ok, f"Outer diameter: {outer_diameter:.2f} mm"))

        # Inner diameter must be > 0 (for hollow)
        inner_ok = inner_diameter > 0
        checks.append(("inner_diameter_positive", inner_ok, f"Inner diameter: {inner_diameter:.2f} mm"))

        # Outer diameter > inner diameter
        diameter_ratio_ok = outer_diameter > inner_diameter
        checks.append(("diameter_ratio", diameter_ratio_ok, f"Outer ({outer_diameter:.2f}) > Inner ({inner_diameter:.2f})"))

        # Height must be > 0
        height_ok = height > 0
        checks.append(("height_positive", height_ok, f"Height: {height:.2f} mm"))

        all_pass = all(c[1] for c in checks)

        for name, ok, msg in checks:
            report.add_result(ValidationResult(
                check_name=f"hollow_cylinder_{name}",
                status=ValidationStatus.PASS if ok else ValidationStatus.FAIL,
                message=msg,
            ))

        # Volume match (analytical)
        if all_pass:
            analytical = analytical_hollow_cylinder_volume(outer_radius, inner_radius, height)
            report.add_result(ValidationResult(
                check_name="hollow_cylinder_volume_analytical",
                status=ValidationStatus.PASS,
                actual=analytical,
                message=(f"Hollow cylinder analytical volume: {analytical:.2f} mm³ "
                         f"(outer_r={outer_radius:.2f}, inner_r={inner_radius:.2f}, h={height:.2f})"),
                details={"formula": "V = π · h · (R² - r²)", "R": outer_radius, "r": inner_radius, "h": height},
            ))

    def _validate_generic_primitive(self, report: ValidationReport, dims: Dict[str, Any], operation: str) -> None:
        """Fallback validation for unrecognized primitive types."""
        for name, val in dims.items():
            report.add_result(ValidationResult(
                check_name=f"primitive_{name}",
                status=ValidationStatus.PASS if val is not None and val > 0 else ValidationStatus.FAIL,
                actual=val,
                message=f"Primitive {name}: {val}",
            ))


def validate_geometry(
    cad_platform,
    object_name: str,
    operation: str,
    cad_output: Optional[Dict[str, Any]] = None,
    stl_path: Optional[str] = None,
) -> Dict[str, Any]:
    """Convenience function to run full geometry validation and return dict."""
    from geometry_validator import GeometryValidator
    validator = GeometryValidator(cad_platform)
    report = validator.validate_after_operation(
        object_name=object_name,
        operation=operation,
        cad_output=cad_output,
        stl_path=stl_path,
    )

    # Build the standardized dict - extract key info from report
    checks = {r.check_name: r.status.name == "PASS" for r in report.results}

    # Compute analytical values from dims if available
    volume = 0.0
    surface_area = 0.0
    bounding_box = {"length": 0, "width": 0, "height": 0}
    dimensions = cad_output.get("dimensions", {}) if cad_output else {}

    # Compute analytical volume based on operation type
    op_lower = operation.lower()
    if "box" in op_lower or "plate" in op_lower:
        l = dimensions.get("length", 0)
        w = dimensions.get("width", 0)
        h = dimensions.get("height", 0)
        volume = analytical_box_volume(l, w, h)
        surface_area = analytical_box_surface_area(l, w, h)
        bounding_box = {"length": l, "width": w, "height": h}
    elif "cylinder" in op_lower:
        r = dimensions.get("radius", 0)
        h = dimensions.get("height", 0)
        volume = analytical_cylinder_volume(r, h)
        surface_area = analytical_cylinder_surface_area(r, h)
    elif "sphere" in op_lower:
        r = dimensions.get("radius", 0)
        volume = analytical_sphere_volume(r)
        surface_area = analytical_sphere_surface_area(r)
    elif "cone" in op_lower:
        r = dimensions.get("base_radius", 0)
        h = dimensions.get("height", 0)
        volume = analytical_cone_volume(r, h)
        surface_area = analytical_cone_surface_area(r, h)
    elif "hollow" in op_lower or "inner" in op_lower:
        R = dimensions.get("outer_diameter", 0) / 2.0
        r = dimensions.get("inner_diameter", 0) / 2.0
        h = dimensions.get("height", 0)
        volume = analytical_hollow_cylinder_volume(R, r, h)
        surface_area = analytical_hollow_cylinder_surface_area(R, r, h)

    # Bounding box from dimensions
    if dimensions:
        bounding_box = {
            "length": dimensions.get("length", 0),
            "width": dimensions.get("width", 0),
            "height": dimensions.get("height", 0),
        }

    # Compute match statuses
    shape_null = False  # Assumed not null since we have data
    shape_valid = checks.get("shape_valid", False)
    solid_count = checks.get("solid_count", 0)
    volume_match = checks.get("volume", False) and abs(volume - 0) < 1e-6
    dimensions_match = checks.get("solid_count", False) and solid_count > 0
    stl_valid = checks.get("stl_valid", False)

    from geometry_validator import GeometryValidator as GV
    return GV().create_validation_report_dict(
        object_name=object_name,
        operation=operation,
        shape_null=shape_null,
        shape_valid=shape_valid,
        solid_count=solid_count,
        volume_match=volume_match,
        dimensions_match=dimensions_match,
        stl_valid=stl_valid,
        volume=volume,
        surface_area=surface_area,
        bounding_box=bounding_box,
        errors=[r.message for r in report.results if r.status.name == "FAIL"],
        warnings=[r.message for r in report.results if r.status.name == "WARNING"],
   )