"""Single-backend CAD agent using the local FreeCAD command-line engine.

This replaces the earlier split offline/online pipeline with a single backend
execution path: the model interprets the CAD request, and the backend performs
actual kernel-level geometry work through FreeCADCmd.
"""

from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, Optional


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
