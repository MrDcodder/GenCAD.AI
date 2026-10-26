"""Single-backend CAD agent using the local FreeCAD command-line engine.

This replaces the earlier split offline/online pipeline with a single backend
execution path: the model interprets the CAD request, and the backend performs
actual kernel-level geometry work through FreeCADCmd.
"""

from __future__ import annotations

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
        candidates = [
            r"C:\Program Files\FreeCAD 1.1\bin\FreeCADCmd.exe",
            r"C:\Program Files\FreeCAD 1.1\bin\FreeCADCmd",
            r"C:\Program Files\FreeCAD 1.0\bin\FreeCADCmd.exe",
            r"C:\Program Files\FreeCAD 0.21\bin\FreeCADCmd.exe",
            r"C:\Program Files\FreeCAD\bin\FreeCADCmd.exe",
        ]

        for path in candidates:
            candidate = Path(path)
            if candidate.exists():
                return str(candidate)

        for match in Path(r"C:\Program Files").glob("**\FreeCADCmd.exe"):
            return str(match)

        return None

    def _slugify(self, text: str) -> str:
        slug = re.sub(r"[^a-zA-Z0-9]+", "_", text.strip().lower()).strip("_")
        return slug or "cad_part"

    def _build_script(self, prompt: str, model_name: str) -> str:
        normalized = prompt.lower()

        if "screw" in normalized or "bolt" in normalized:
            return self._build_screw_script(model_name)
        if "plate" in normalized:
            return self._build_plate_script(model_name)
        if "hole" in normalized and "pattern" in normalized:
            return self._build_hole_pattern_script(model_name)
        if "shaft" in normalized:
            return self._build_shaft_script(model_name)
        return self._build_generic_block_script(model_name)

    def _build_screw_script(self, model_name: str) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")

head_diameter = 12.0
head_height = 3.0
shaft_diameter = 4.0
shaft_length = 22.0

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

    def _build_plate_script(self, model_name: str) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")
plate = Part.makeBox(60.0, 60.0, 3.0)
obj = doc.addObject("Part::Feature", "GeneratedPlate")
obj.Shape = plate
doc.recompute()

out_path = r"{str(self.output_dir / f'{model_name}.stl')}"
Mesh.export([obj], out_path)
print(out_path)
'''
        return script

    def _build_hole_pattern_script(self, model_name: str) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")
plate = Part.makeBox(80.0, 80.0, 3.0)
for x in [20.0, 60.0]:
    for y in [20.0, 60.0]:
        hole = Part.makeCylinder(6.0, 10.0)
        hole.Placement.Base = FreeCAD.Vector(x, y, 0.0)
        plate = plate.cut(hole)

obj = doc.addObject("Part::Feature", "GeneratedPattern")
obj.Shape = plate
doc.recompute()

out_path = r"{str(self.output_dir / f'{model_name}.stl')}"
Mesh.export([obj], out_path)
print(out_path)
'''
        return script

    def _build_shaft_script(self, model_name: str) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")
shaft = Part.makeCylinder(12.0, 60.0)
obj = doc.addObject("Part::Feature", "GeneratedShaft")
obj.Shape = shaft
doc.recompute()

out_path = r"{str(self.output_dir / f'{model_name}.stl')}"
Mesh.export([obj], out_path)
print(out_path)
'''
        return script

    def _build_generic_block_script(self, model_name: str) -> str:
        script = f'''
import FreeCAD, Part, Mesh

doc = FreeCAD.newDocument("{model_name}")
block = Part.makeBox(30.0, 20.0, 10.0)
obj = doc.addObject("Part::Feature", "GeneratedBlock")
obj.Shape = block
doc.recompute()

out_path = r"{str(self.output_dir / f'{model_name}.stl')}"
Mesh.export([obj], out_path)
print(out_path)
'''
        return script

    def execute(self, prompt: str, name: Optional[str] = None) -> Dict[str, Any]:
        if not prompt or not prompt.strip():
            return {"status": "error", "message": "A CAD prompt is required."}

        if not self.freecad_exe:
            return {"status": "error", "message": "FreeCADCmd was not found on this machine."}

        target_name = self._slugify(name or prompt[:40] or "cad_part")
        script = self._build_script(prompt, target_name)
        script_path = self.output_dir / f"{target_name}.py"
        script_path.write_text(script, encoding="utf-8")

        result = subprocess.run(
            [self.freecad_exe, "-c", str(script_path)],
            capture_output=True,
            text=True,
            shell=False,
        )

        stl_path = self.output_dir / f"{target_name}.stl"
        if result.returncode == 0 and stl_path.exists():
            return {
                "status": "success",
                "message": "FreeCAD executed the requested CAD operation successfully.",
                "prompt": prompt,
                "model_name": target_name,
                "stl_path": str(stl_path),
                "stdout": result.stdout.strip(),
                "stderr": result.stderr.strip(),
            }

        return {
            "status": "error",
            "message": "FreeCAD failed to execute the CAD task.",
            "prompt": prompt,
            "model_name": target_name,
            "stl_path": str(stl_path),
            "stdout": result.stdout.strip(),
            "stderr": result.stderr.strip(),
            "returncode": result.returncode,
        }
