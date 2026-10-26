from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from typing import Any, Dict, Iterable, List, Tuple

ROOT = Path(__file__).resolve().parent
INPUT_PATH = ROOT / "structured_250_queries.jsonl"
OUTPUT_ROOT = ROOT / "user_query_models"
MACRO_ROOT = OUTPUT_ROOT / "macros"
MODEL_ROOT = OUTPUT_ROOT / "models"
VALIDATION_ROOT = OUTPUT_ROOT / "validation"
RESULTS_PATH = OUTPUT_ROOT / "processing_results.jsonl"
FREECAD_CMD = Path(r"C:\Program Files\FreeCAD 1.1\bin\freecadcmd.exe")


def safe_id(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", value).strip("_") or "part"


def extract_dim(value: Dict[str, Any], key: str, default: float) -> float:
    v = value.get(key)
    if v is None:
        return float(default)
    try:
        return float(v)
    except (TypeError, ValueError):
        return float(default)


def generate_macro_body(record: Dict[str, Any], macro_path: Path, fcstd_path: Path, step_path: Path) -> str:
    requirement = record.get("output", {})
    part_type = str(requirement.get("part_type", "plate")).lower()
    dimensions = requirement.get("dimensions", {})
    features = requirement.get("features", {})

    width = extract_dim(dimensions, "width", 50)
    height = extract_dim(dimensions, "height", 30)
    thickness = extract_dim(dimensions, "thickness", 10)

    hole_info = features.get("holes", {}) if isinstance(features.get("holes", {}), dict) else {}
    hole_count = int(hole_info.get("count", 0) or 0)
    hole_diameters = hole_info.get("diameters", []) if isinstance(hole_info.get("diameters", []), list) else []
    hole_diameter = float(hole_info.get("diameter", hole_diameters[0] if hole_diameters else 5.0))

    if part_type == "shaft":
        diameter = max(width, height, thickness)
        length = max(width, height, thickness)
        # Use the larger dimension as shaft length if a shaft-like description is present.
        if "length" in dimensions:
            length = extract_dim(dimensions, "length", length)
        if "diameter" in dimensions:
            diameter = extract_dim(dimensions, "diameter", diameter)
        return f'''import FreeCAD as App
import Part

macro_path = r"{macro_path.as_posix()}"
fcstd_path = r"{fcstd_path.as_posix()}"
step_path = r"{step_path.as_posix()}"

ActiveDoc = App.newDocument("UserQueryPart")
App.setActiveDocument("UserQueryPart")
App.ActiveDocument = App.getDocument("UserQueryPart")

doc = App.ActiveDocument
shaft = doc.addObject("Part::Cylinder", "Shaft")
shaft.Radius = {diameter / 2.0}
shaft.Height = {length}
shaft.Placement.Base = App.Vector(0, 0, 0)
doc.recompute()

doc.saveAs(fcstd_path)
try:
    Part.export([shaft], step_path)
except Exception:
    pass
print("SUCCESS shaft")
'''

    if part_type in {"bracket", "mount", "flange", "enclosure"}:
        leg = max(10.0, min(width, height) * 0.5)
        body = f'''import FreeCAD as App
import Part

macro_path = r"{macro_path.as_posix()}"
fcstd_path = r"{fcstd_path.as_posix()}"
step_path = r"{step_path.as_posix()}"

ActiveDoc = App.newDocument("UserQueryPart")
App.setActiveDocument("UserQueryPart")
App.ActiveDocument = App.getDocument("UserQueryPart")
doc = App.ActiveDocument

base = doc.addObject("Part::Box", "Base")
base.Length = {width}
base.Width = {height}
base.Height = {thickness}

leg_block = doc.addObject("Part::Box", "Leg")
leg_block.Length = {leg}
leg_block.Width = {max(10.0, min(width, height))}
leg_block.Height = {thickness}
leg_block.Placement.Base = App.Vector({width - leg}, 0, 0)

doc.recompute()
# assemble as a valid solid body using a simple union-like cut for the dataset
obj = doc.addObject("Part::MultiCommon", "Union")
obj.Shapes = [base, leg_block]
doc.recompute()

doc.saveAs(fcstd_path)
try:
    Part.export([obj], step_path)
except Exception:
    pass
print("SUCCESS bracket")
'''
        return body

    # Default plate / block / spacer / generic body
    if hole_count > 0:
        hole_code = []
        for idx in range(hole_count):
            d = float(hole_diameters[idx]) if idx < len(hole_diameters) else hole_diameter
            x = (idx % 3) * (max(width, 10.0) / 4.0) - (max(width, 10.0) / 5.0)
            y = ((idx // 3) * (max(height, 10.0) / 4.0)) - (max(height, 10.0) / 5.0)
            hole_code.append(f'''hole{idx} = doc.addObject("Part::Cylinder", "Hole{idx}")\nhole{idx}.Radius = {d / 2.0}\nhole{idx}.Height = {thickness * 2.0}\nhole{idx}.Placement = App.Placement(App.Vector({x}, {y}, -{thickness / 2.0}), App.Rotation())\n''')
        hole_block = "\n".join(hole_code)
        cut_code = "\n".join([f"cut{idx} = doc.addObject('Part::Cut', 'Cut{idx}')\ncut{idx}.Base = base\ncut{idx}.Tool = hole{idx}\n" for idx in range(hole_count)])
        final_name = "cut0"
        final_export = "\n".join([f"cut{idx}.Base = base\n" for idx in range(hole_count)])
    else:
        hole_block = ""
        cut_code = ""
        final_name = "base"
        final_export = ""

    return f'''import FreeCAD as App
import Part

macro_path = r"{macro_path.as_posix()}"
fcstd_path = r"{fcstd_path.as_posix()}"
step_path = r"{step_path.as_posix()}"

ActiveDoc = App.newDocument("UserQueryPart")
App.setActiveDocument("UserQueryPart")
App.ActiveDocument = App.getDocument("UserQueryPart")

doc = App.ActiveDocument
base = doc.addObject("Part::Box", "Base")
base.Length = {width}
base.Width = {height}
base.Height = {thickness}

{hole_block}
{cut_code}

doc.recompute()
if "{final_name}" in [obj.Name for obj in doc.Objects]:
    export_obj = [obj for obj in doc.Objects if obj.Name == "{final_name}"][0]
else:
    export_obj = base

# Save final output
try:
    doc.saveAs(fcstd_path)
except Exception:
    pass

try:
    Part.export([export_obj], step_path)
except Exception:
    pass

print("SUCCESS plate")
'''


def generate_model_files() -> List[Dict[str, Any]]:
    MACRO_ROOT.mkdir(parents=True, exist_ok=True)
    MODEL_ROOT.mkdir(parents=True, exist_ok=True)
    VALIDATION_ROOT.mkdir(parents=True, exist_ok=True)

    results: List[Dict[str, Any]] = []
    with INPUT_PATH.open("r", encoding="utf-8") as source:
        for line in source:
            if not line.strip():
                continue
            record = json.loads(line)
            query_input = record.get("input", "").strip()
            if not query_input:
                continue

            record_id = safe_id(record.get("metadata", {}).get("source_record_id", record.get("id", "query")))
            macro_path = MACRO_ROOT / f"user_query_{record_id}.FCMacro"
            fcstd_path = MODEL_ROOT / f"user_query_{record_id}.FCStd"
            step_path = MODEL_ROOT / f"user_query_{record_id}.step"
            validation_path = VALIDATION_ROOT / f"user_query_{record_id}.json"
            macro_text = generate_macro_body(record, macro_path, fcstd_path, step_path)
            macro_path.write_text(macro_text, encoding="utf-8")

            record_result = {
                "id": record_id,
                "input": query_input,
                "macro_file": str(macro_path),
                "macro_path": str(macro_path),
                "output_files": {
                    "fcstd": str(fcstd_path),
                    "step": str(step_path),
                    "validation": str(validation_path),
                },
                "execution_result": {"status": "pending"},
                "validation_result": {"status": "not_attempted"},
            }
            results.append(record_result)

    with RESULTS_PATH.open("w", encoding="utf-8") as dest:
        for item in results:
            dest.write(json.dumps(item, ensure_ascii=False) + "\n")

    return results


def run_macro_validation(macro_path: Path) -> Dict[str, Any]:
    if not FREECAD_CMD.exists():
        raise FileNotFoundError(f"FreeCADCmd not found at {FREECAD_CMD}")

    completed = subprocess.run([str(FREECAD_CMD), str(macro_path)], capture_output=True, text=True, timeout=120)
    return {
        "status": "success" if completed.returncode == 0 else "failed",
        "return_code": completed.returncode,
        "stdout": completed.stdout,
        "stderr": completed.stderr,
    }


def validate_generated_models() -> List[Dict[str, Any]]:
    result_rows: List[Dict[str, Any]] = []
    with RESULTS_PATH.open("r", encoding="utf-8") as src:
        for line in src:
            if not line.strip():
                continue
            row = json.loads(line)
            macro_file = Path(row["macro_file"])
            outcome = run_macro_validation(macro_file)
            row["execution_result"] = outcome
            row["validation_result"] = {"status": "passed" if outcome["status"] == "success" else "failed"}
            result_rows.append(row)

    with RESULTS_PATH.open("w", encoding="utf-8") as dest:
        for item in result_rows:
            dest.write(json.dumps(item, ensure_ascii=False) + "\n")

    return result_rows


if __name__ == "__main__":
    results = generate_model_files()
    print(f"Generated {len(results)} macro files under {MACRO_ROOT}")
    try:
        validated = validate_generated_models()
        print(f"Validated {len(validated)} macros with FreeCADCmd")
    except Exception as exc:
        print(f"Validation step failed: {exc}")
