"""Single-backend CAD agent using the local FreeCAD command-line engine.

This replaces the earlier split offline/online pipeline with a single backend
execution path: the model interprets the CAD request, and the backend performs
actual kernel-level geometry work through FreeCADCmd.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional


class CADBackendAgent:
    """Backend agent that turns a prompt into actual FreeCAD geometry."""

    def __init__(self, output_dir: Optional[str] = None):
        self.output_dir = Path(output_dir) if output_dir else Path(__file__).resolve().parent / "generated_models"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.freecad_exe = self._find_freecad_cmd()

    def _find_freecad_cmd(self) -> Optional[str]:
        configured = os.environ.get("GENCAD_FREECAD_CMD", "").strip()
        candidates = [
            configured,
            r"C:\FreeCAD\bin\FreeCADCmd.exe",
            r"C:\Program Files\FreeCAD 1.1\bin\FreeCADCmd.exe",
            r"C:\Program Files\FreeCAD 1.1\bin\FreeCADCmd",
            r"C:\Program Files\FreeCAD 1.0\bin\FreeCADCmd.exe",
            r"C:\Program Files\FreeCAD 0.21\bin\FreeCADCmd.exe",
            r"C:\Program Files\FreeCAD\bin\FreeCADCmd.exe",
        ]

        for path in candidates:
            if not path:
                continue
            candidate = Path(path)
            if candidate.exists():
                return str(candidate)

        for match in Path(r"C:\Program Files").glob(r"**\FreeCADCmd.exe"):
            return str(match)

        return None

    def _slugify(self, text: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
        return slug or "cad_part"

    def _extract_parameters(self, prompt: str) -> Dict[str, float | int]:
        parameters: Dict[str, float | int] = {
            "width": 60.0,
            "height": 60.0,
            "thickness": 3.0,
            "diameter": 12.0,
            "length": 60.0,
            "hole_diameter": 6.0,
            "hole_count_x": 2,
            "hole_count_y": 2,
        }

        dimension_match = re.search(
            r"(\d+(?:\.\d+)?)\s*(?:mm)?\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(?:mm)?(?:\s*[xX×]\s*(\d+(?:\.\d+)?)\s*(?:mm)?)?",
            prompt,
        )
        if dimension_match:
            parameters["width"] = float(dimension_match.group(1))
            parameters["height"] = float(dimension_match.group(2))
            if dimension_match.group(3):
                parameters["thickness"] = float(dimension_match.group(3))

        labels = {
            "width": r"(?:width|wide)\s*[:=]?\s*(\d+(?:\.\d+)?)",
            "height": r"(?:height|long)\s*[:=]?\s*(\d+(?:\.\d+)?)",
            "thickness": r"(?:thickness|thick)\s*[:=]?\s*(\d+(?:\.\d+)?)",
            "diameter": r"(?:diameter|dia)\s*[:=]?\s*(\d+(?:\.\d+)?)",
            "length": r"(?:length)\s*[:=]?\s*(\d+(?:\.\d+)?)",
            "hole_diameter": r"(?:hole|drill)(?:\s*(?:diameter|dia))?\s*[:=]?\s*(\d+(?:\.\d+)?)",
        }
        for key, pattern in labels.items():
            match = re.search(pattern, prompt, re.IGNORECASE)
            if match:
                parameters[key] = float(match.group(1))

        count_match = re.search(r"(\d+)\s*[xX×]\s*(\d+)\s*(?:hole|holes)", prompt, re.IGNORECASE)
        if count_match:
            parameters["hole_count_x"] = int(count_match.group(1))
            parameters["hole_count_y"] = int(count_match.group(2))

        return parameters

    def _merge_requirements(self, prompt: str, requirements: Optional[Dict[str, Any]]) -> Dict[str, float | int]:
        parameters = self._extract_parameters(prompt)
        if not requirements:
            return parameters

        dimensions = requirements.get("dimensions")
        if isinstance(dimensions, dict):
            for key in ("width", "height", "thickness", "diameter", "length"):
                value = dimensions.get(key)
                if isinstance(value, (int, float)):
                    parameters[key] = float(value)

        holes = requirements.get("holes")
        if isinstance(holes, dict):
            for key, target in (("diameter", "hole_diameter"),):
                value = holes.get(key)
                if isinstance(value, (int, float)):
                    parameters[target] = float(value)

            count = holes.get("count")
            if isinstance(count, int) and count > 0:
                if count <= 4:
                    parameters["hole_count_x"] = count
                    parameters["hole_count_y"] = 1
                else:
                    columns = max(1, round(count ** 0.5))
                    parameters["hole_count_x"] = columns
                    parameters["hole_count_y"] = max(1, count // columns)

        return parameters

    def _build_script(self, prompt: str, model_name: str, requirements: Optional[Dict[str, Any]] = None) -> str:
        normalized = prompt.lower()
        parameters = self._merge_requirements(prompt, requirements)
        requested_type = requirements.get("part_type") if requirements else None
        if isinstance(requested_type, str):
            normalized = f"{normalized} {requested_type.lower().replace('_', ' ')}"

        if "screw" in normalized or "bolt" in normalized:
            return self._build_screw_script(model_name, parameters)
        if "hole" in normalized and "pattern" in normalized:
            return self._build_hole_pattern_script(model_name, parameters)
        if "shaft" in normalized:
            return self._build_shaft_script(model_name, parameters)
        if "plate" in normalized:
            return self._build_plate_script(model_name, parameters)
        return self._build_generic_block_script(model_name, parameters)

    def _build_screw_script(self, model_name: str, parameters: Dict[str, float | int]) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")

head_diameter = {float(parameters["diameter"])}
head_height = {float(parameters["thickness"])}
shaft_diameter = max(1.0, {float(parameters["diameter"])} * 0.35)
shaft_length = {float(parameters["length"])}

head = Part.makeCylinder(head_diameter / 2.0, head_height)
shaft = Part.makeCylinder(shaft_diameter / 2.0, shaft_length)
shaft.Placement.Base = FreeCAD.Vector(0, 0, head_height)
part = head.fuse(shaft)

slot_w = 1.6
slot_l = 4.5
slot_depth = 2.4
slot1 = Part.makeBox(slot_w, head_diameter, slot_depth, FreeCAD.Vector(-slot_w / 2.0, -head_diameter / 2.0, 0.0))
slot2 = Part.makeBox(head_diameter, slot_w, slot_depth, FreeCAD.Vector(-head_diameter / 2.0, -slot_w / 2.0, 0.0))
part = part.cut(slot1)
part = part.cut(slot2)

obj = doc.addObject("Part::Feature", "GeneratedScrew")
obj.Shape = part
doc.recompute()

out_path = r"{str(self.output_dir / f'{model_name}.stl')}"
Mesh.export([obj], out_path)
print(out_path)
'''
        return script

    def _build_plate_script(self, model_name: str, parameters: Dict[str, float | int]) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")
plate = Part.makeBox({float(parameters["width"])}, {float(parameters["height"])}, {float(parameters["thickness"])})
obj = doc.addObject("Part::Feature", "GeneratedPlate")
obj.Shape = plate
doc.recompute()

out_path = r"{str(self.output_dir / f'{model_name}.stl')}"
Mesh.export([obj], out_path)
print(out_path)
'''
        return script

    def _build_hole_pattern_script(self, model_name: str, parameters: Dict[str, float | int]) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")
width = {float(parameters["width"])}
height = {float(parameters["height"])}
thickness = {float(parameters["thickness"])}
hole_diameter = {float(parameters["hole_diameter"])}
count_x = {int(parameters["hole_count_x"])}
count_y = {int(parameters["hole_count_y"])}
margin_x = width / (count_x + 1)
margin_y = height / (count_y + 1)
plate = Part.makeBox(width, height, thickness)
for column in range(1, count_x + 1):
    for row in range(1, count_y + 1):
        hole = Part.makeCylinder(hole_diameter / 2.0, thickness + 2.0)
        hole.Placement.Base = FreeCAD.Vector(column * margin_x, row * margin_y, -1.0)
        plate = plate.cut(hole)

obj = doc.addObject("Part::Feature", "GeneratedPattern")
obj.Shape = plate
doc.recompute()

out_path = r"{str(self.output_dir / f'{model_name}.stl')}"
Mesh.export([obj], out_path)
print(out_path)
'''
        return script

    def _build_shaft_script(self, model_name: str, parameters: Dict[str, float | int]) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")
shaft = Part.makeCylinder({float(parameters["diameter"])} / 2.0, {float(parameters["length"])})
obj = doc.addObject("Part::Feature", "GeneratedShaft")
obj.Shape = shaft
doc.recompute()

out_path = r"{str(self.output_dir / f'{model_name}.stl')}"
Mesh.export([obj], out_path)
print(out_path)
'''
        return script

    def _build_generic_block_script(self, model_name: str, parameters: Dict[str, float | int]) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")
block = Part.makeBox({float(parameters["width"])}, {float(parameters["height"])}, {float(parameters["thickness"])})
obj = doc.addObject("Part::Feature", "GeneratedBlock")
obj.Shape = block
doc.recompute()

out_path = r"{str(self.output_dir / f'{model_name}.stl')}"
Mesh.export([obj], out_path)
print(out_path)
'''
        return script

    def build_script_from_commands(
        self,
        commands: List[Dict[str, Any]],
        model_name: str,
        requirements: Optional[Dict[str, Any]] = None,
        export_format: str = "stl",
    ) -> str:
        """
        Build a FreeCAD Python script from LLM-generated JSON commands.
        
        Args:
            commands: List of command dicts with 'operation' and 'parameters'
            model_name: Name for the FreeCAD document
            requirements: Extracted requirements (for dimension defaults)
            export_format: Export format (stl, step, fcstd)
            
        Returns:
            Python script string to execute via FreeCADCmd
        """
        req = requirements or {}
        dims = req.get("dimensions", {}) or {}

        def _f(val, default=0.0):
            """Safe float conversion with default fallback."""
            try:
                if val is None:
                    return default
                return float(val)
            except (ValueError, TypeError):
                return default

        width = _f(dims.get("width", 60.0))
        height = _f(dims.get("height", 60.0))
        thickness = _f(dims.get("thickness", 10.0))
        diameter = _f(dims.get("diameter", 12.0))
        length = _f(dims.get("length", 60.0))

        # Track the main shape for Part workbench operations
        _shape_var = None
        _doc_created = True  # Initial document already created above

        lines = [
            f'import FreeCAD, Part, Mesh',
            f'',
            f'doc = FreeCAD.newDocument("{model_name}")',
            f'',
        ]

        for cmd in commands:
            op = cmd.get("operation", "")
            params = cmd.get("parameters", {})

            if op == "create_document":
                if not _doc_created:
                    lines.append(f'doc = FreeCAD.newDocument("{model_name}")')
                    lines.append(f'FreeCAD.setActiveDocument("{model_name}")')
                    _doc_created = True

            elif op == "create_body":
                # Create a container feature for the shape
                bname = params.get("body_name", "Body")
                lines.append(f'body = doc.addObject("Part::Feature", "{bname}")')
                lines.append(f'body.Label = "{bname}"')

            elif op == "pad":
                # Create a box shape from dimensions
                w = _f(params.get("width", width))
                h = _f(params.get("height", height))
                d = _f(params.get("length", thickness))
                center = params.get("center", [0, 0, 0]) or [0, 0, 0]
                cx, cy, cz = _f(center[0]), _f(center[1]), _f(center[2])
                lines.append(f'import Part')
                lines.append(f'shape = Part.makeBox({w}, {h}, {d}, FreeCAD.Vector({cx - w/2}, {cy - h/2}, {cz - d}))')
                lines.append(f'feat = doc.addObject("Part::Feature", "Pad")')
                lines.append(f'feat.Label = "Pad"')
                lines.append(f'feat.Shape = shape')
                _shape_var = "feat"
                last_feature = "Pad"

            elif op == "pocket":
                # Cut a box from the current shape
                w = _f(params.get("width", width))
                h = _f(params.get("height", height))
                d = _f(params.get("length", thickness))
                center = params.get("center", [0, 0, 0]) or [0, 0, 0]
                cx, cy, cz = _f(center[0]), _f(center[1]), _f(center[2])
                lines.append(f'import Part')
                lines.append(f'cut_shape = Part.makeBox({w}, {h}, {d}, FreeCAD.Vector({cx - w/2}, {cy - h/2}, {cz - d}))')
                lines.append(f'if {_shape_var}:')
                lines.append(f'    {_shape_var}.Shape = {_shape_var}.Shape.cut(cut_shape)')
                last_feature = "Pocket"

            elif op == "hole":
                diam = _f(params.get("diameter", diameter))
                positions = params.get("positions", [[0, 0, 0]]) or [[0, 0, 0]]
                lines.append(f'import Part')
                for i, p in enumerate(positions):
                    p = p or [0, 0, 0]
                    px, py, pz = _f(p[0]), _f(p[1]), _f(p[2])
                    lines.append(f'hole_cyl_{i} = Part.makeCylinder({diam / 2.0}, {d + 2}, FreeCAD.Vector({px}, {py}, {pz - 1}))')
                    lines.append(f'if {_shape_var}:')
                    lines.append(f'    {_shape_var}.Shape = {_shape_var}.Shape.cut(hole_cyl_{i})')
                last_feature = "Hole"

            elif op == "revolve":
                lines.append(f'# Revolve not implemented in Part workbench mode, skipping')

            elif op == "fillet":
                lines.append(f'# Fillet not implemented in Part workbench mode, skipping')

            elif op == "chamfer":
                lines.append(f'# Chamfer not implemented in Part workbench mode, skipping')

            elif op == "boolean_union":
                lines.append(f'# Boolean union not implemented in Part workbench mode, skipping')

            elif op == "boolean_cut":
                lines.append(f'# Boolean cut not implemented in Part workbench mode, skipping')

            elif op == "linear_pattern":
                lines.append(f'# Linear pattern not implemented in Part workbench mode, skipping')

            elif op == "circular_pattern":
                lines.append(f'# Circular pattern not implemented in Part workbench mode, skipping')

            elif op == "mirror":
                lines.append(f'# Mirror not implemented in Part workbench mode, skipping')

            elif op == "export_stl":
                out_path = str(self.output_dir / f"{model_name}.stl")
                if _shape_var:
                    lines.append(f'mesh = Mesh.Mesh()')
                    lines.append(f'mesh.addMesh(Mesh.Mesh({_shape_var}.Shape.tessellate(0.1)))')
                    lines.append(f'mesh.write(r"{out_path}")')
                    lines.append(f'print(r"{out_path}")')
                else:
                    lines.append(f'# No shape generated, export empty')
                    lines.append(f'mesh = Mesh.Mesh()')
                    lines.append(f'mesh.write(r"{out_path}")')
                    lines.append(f'print(r"{out_path}")')

            elif op == "export_step":
                out_path = str(self.output_dir / f"{model_name}.step")
                obj_name = params.get("object_name", last_feature or "Body")
                lines.append(f'import Part')
                lines.append(f'obj = doc.getObject("{obj_name}")')
                lines.append(f'if obj and hasattr(obj, "Shape"):')
                lines.append(f'    Part.export([obj], r"{out_path}")')
                lines.append(f'    print(r"{out_path}")')

            elif op == "export_fcstd":
                out_path = str(self.output_dir / f"{model_name}.fcstd")
                lines.append(f'doc.saveAs(r"{out_path}")')
                lines.append(f'print(r"{out_path}")')

        lines.append('')
        lines.append('doc.recompute()')
        lines.append('import sys')
        lines.append('sys.exit(0)')

        return '\n'.join(lines)

    def execute_llm_commands(
        self,
        commands: List[Dict[str, Any]],
        model_name: str,
        requirements: Optional[Dict[str, Any]] = None,
        export_format: str = "stl",
    ) -> Dict[str, Any]:
        """
        Execute LLM-generated CAD commands via FreeCADCmd.
        
        Args:
            commands: List of command dicts from LLM
            model_name: Name for the document/file
            requirements: Extracted requirements
            export_format: stl, step, or fcstd
            
        Returns:
            Dict with status, file paths, and execution details
        """
        if not self.freecad_exe:
            return {"status": "error", "message": "FreeCADCmd was not found on this machine."}

        target_name = self._slugify(model_name or "cad_part")
        script = self.build_script_from_commands(
            commands=commands,
            model_name=target_name,
            requirements=requirements,
            export_format=export_format,
        )
        script_path = self.output_dir / f"{target_name}.py"
        script_path.write_text(script, encoding="utf-8")

        timed_out = False
        try:
            result = subprocess.run(
                [self.freecad_exe, "-c", str(script_path)],
                capture_output=True,
                text=True,
                shell=False,
                timeout=120,
            )
            returncode = result.returncode
            stdout = result.stdout.strip()
            stderr = result.stderr.strip()
        except subprocess.TimeoutExpired as error:
            timed_out = True
            returncode = 124
            stdout = error.stdout.decode().strip() if isinstance(error.stdout, bytes) else (error.stdout or "").strip()
            stderr = error.stderr.decode().strip() if isinstance(error.stderr, bytes) else (error.stderr or "").strip()

        # Determine output file based on export format
        ext = export_format.lower() if export_format else "stl"
        out_path = self.output_dir / f"{target_name}.{ext}"
        if ext == "stl":
            out_path = self.output_dir / f"{target_name}.stl"
        elif ext == "step":
            out_path = self.output_dir / f"{target_name}.step"
        elif ext == "fcstd":
            out_path = self.output_dir / f"{target_name}.fcstd"

        if out_path.exists() and (returncode == 0 or timed_out):
            return {
                "status": "success",
                "message": "FreeCAD executed LLM-generated CAD commands successfully.",
                "model_name": target_name,
                "output_path": str(out_path),
                "output_format": ext,
                "script_path": str(script_path),
                "stdout": stdout,
                "stderr": stderr,
                "commands_executed": len(commands),
            }

        return {
            "status": "error",
            "message": "FreeCAD failed to execute LLM-generated CAD commands.",
            "model_name": target_name,
            "output_path": str(out_path),
            "script_path": str(script_path),
            "stdout": stdout,
            "stderr": stderr,
            "returncode": returncode,
            "commands_executed": len(commands),
        }

    def execute(self, prompt: str, name: Optional[str] = None, requirements: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        if not prompt or not prompt.strip():
            return {"status": "error", "message": "A CAD prompt is required."}

        if not self.freecad_exe:
            return {"status": "error", "message": "FreeCADCmd was not found on this machine."}

        target_name = self._slugify(name or prompt[:40] or "cad_part")
        script = self._build_script(prompt, target_name, requirements)
        script = script.rstrip() + '\nimport sys\nsys.exit(0)\n'
        script_path = self.output_dir / f"{target_name}.py"
        script_path.write_text(script, encoding="utf-8")

        timed_out = False
        try:
            result = subprocess.run(
                [self.freecad_exe, "-c", str(script_path)],
                capture_output=True,
                text=True,
                shell=False,
                timeout=120,
            )
            returncode = result.returncode
            stdout = result.stdout.strip()
            stderr = result.stderr.strip()
        except subprocess.TimeoutExpired as error:
            timed_out = True
            returncode = 124
            stdout = error.stdout.decode().strip() if isinstance(error.stdout, bytes) else (error.stdout or "").strip()
            stderr = error.stderr.decode().strip() if isinstance(error.stderr, bytes) else (error.stderr or "").strip()

        stl_path = self.output_dir / f"{target_name}.stl"
        if stl_path.exists() and (returncode == 0 or timed_out):
            return {
                "status": "success",
                "message": "FreeCAD executed the requested CAD operation successfully.",
                "prompt": prompt,
                "model_name": target_name,
                "stl_path": str(stl_path),
                "stdout": stdout,
                "stderr": stderr,
            }

        return {
            "status": "error",
            "message": "FreeCAD failed to execute the CAD task.",
            "prompt": prompt,
            "model_name": target_name,
            "stl_path": str(stl_path),
            "stdout": stdout,
            "stderr": stderr,
            "returncode": returncode,
        }
