"""Deterministic synthetic CAD dataset generation.

Initial templates cover plates, shafts, and L-brackets. Each includes analytic
ground truth, with optional FreeCADCmd kernel validation and SVG previews.
"""

from __future__ import annotations

import hashlib
import json
import math
import random
import argparse
import os
import shutil
import subprocess
from pathlib import Path
from typing import Any, Dict, List, Optional, Union


class SyntheticDatasetFactory:
    """Generate reproducible requirement-to-command examples for supported templates."""

    GENERATOR_VERSION = "0.2.0"

    def __init__(self, seed: int = 0):
        self.seed = seed

    def generate_records(self, count: int, part_type: str = "plate") -> List[Dict[str, Any]]:
        """Generate records deterministically from a seed and sequential index."""
        if count < 0:
            raise ValueError("count must be zero or greater")
        generators = {
            "plate": self._generate_plate,
            "shaft": self._generate_shaft,
            "bracket": self._generate_bracket,
        }
        generator = generators.get(part_type)
        if generator is None:
            raise ValueError(f"Unsupported synthetic template: {part_type}")

        rng = random.Random(self.seed)
        return [generator(index, rng) for index in range(count)]

    def write_jsonl(
        self,
        count: int,
        output_path: Union[str, Path],
        part_type: str = "plate",
    ) -> List[Dict[str, Any]]:
        """Generate records and write one JSON object per line."""
        records = self.generate_records(count, part_type=part_type)
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("w", encoding="utf-8", newline="\n") as stream:
            for record in records:
                stream.write(json.dumps(record, sort_keys=True, separators=(",", ":")))
                stream.write("\n")
        return records

    def run_freecad_worker(
        self,
        input_path: Union[str, Path],
        output_dir: Union[str, Path],
        freecad_command: Optional[Union[str, Path]] = None,
        timeout: int = 900,
    ) -> Dict[str, Any]:
        """Run generated records through the installed FreeCADCmd macro worker."""
        executable = self._find_freecad_command(freecad_command)
        macro_path = Path(__file__).resolve().parent / "cad" / "worker" / "dataset_worker.FCMacro"
        if not macro_path.is_file():
            raise FileNotFoundError(f"FreeCAD dataset worker macro not found: {macro_path}")

        output_path = Path(output_dir).expanduser().resolve()
        output_path.mkdir(parents=True, exist_ok=True)
        results_path = output_path / "validation-results.jsonl"
        environment = os.environ.copy()
        environment["CAD_DATASET_INPUT"] = str(Path(input_path).expanduser().resolve())
        environment["CAD_DATASET_OUTPUT"] = str(output_path)
        environment["CAD_DATASET_RESULTS"] = str(results_path)

        try:
            completed = subprocess.run(
                [str(executable), str(macro_path)],
                capture_output=True,
                text=True,
                timeout=timeout,
                env=environment,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise RuntimeError(f"Could not execute FreeCAD dataset worker: {exc}") from exc

        if completed.returncode != 0:
            details = completed.stderr.strip() or completed.stdout.strip() or "no diagnostic output"
            raise RuntimeError(f"FreeCAD dataset worker failed ({completed.returncode}): {details}")
        if not results_path.is_file():
            details = completed.stderr.strip() or completed.stdout.strip() or "no worker results"
            raise RuntimeError(f"FreeCAD dataset worker produced no results: {details}")

        results = [
            json.loads(line)
            for line in results_path.read_text(encoding="utf-8").splitlines()
            if line.strip()
        ]
        counts = {"pass": 0, "fail": 0}
        for result in results:
            key = "pass" if result.get("cad_kernel_validation") == "pass" else "fail"
            counts[key] += 1
        return {
            "results_path": str(results_path),
            "artifact_dir": str(output_path),
            "counts": counts,
            "results": results,
            "stdout": completed.stdout,
            "stderr": completed.stderr,
        }

    def generate_dataset(
        self,
        count: int,
        output_path: Union[str, Path],
        part_type: str = "plate",
        validate_with_freecad: bool = False,
        freecad_command: Optional[Union[str, Path]] = None,
        artifact_dir: Optional[Union[str, Path]] = None,
        include_failed: bool = False,
    ) -> Dict[str, Any]:
        """Write a dataset and optionally enrich it with real FreeCAD results."""
        records = self.write_jsonl(count, output_path, part_type=part_type)
        validation = None
        rejected_records: List[Dict[str, Any]] = []
        if validate_with_freecad:
            destination = Path(artifact_dir) if artifact_dir else Path(output_path).with_suffix(".artifacts")
            validation = self.run_freecad_worker(
                output_path,
                destination,
                freecad_command=freecad_command,
            )
            by_id = {item.get("id"): item for item in validation["results"]}
            accepted_records = []
            for record in records:
                result = by_id.get(record["id"])
                if result is None:
                    result = {
                        "id": record["id"],
                        "cad_kernel_validation": "failed",
                        "render_status": "unavailable",
                        "error": "No worker result for generated record",
                    }
                record_passed = (
                    result.get("cad_kernel_validation") == "pass"
                    and result.get("render_status") == "pass"
                )
                record["ground_truth"]["cad_kernel_validation"] = result.get("cad_kernel_validation", "failed")
                record["ground_truth"]["render_path"] = result.get("files", {}).get("preview_svg")
                record["cad_validation"] = result
                if record_passed or include_failed:
                    accepted_records.append(record)
                else:
                    rejected_records.append(record)
            records = accepted_records
            path = Path(output_path)
            with path.open("w", encoding="utf-8", newline="\n") as stream:
                for record in records:
                    stream.write(json.dumps(record, sort_keys=True, separators=(",", ":")))
                    stream.write("\n")
            if rejected_records:
                rejected_path = path.with_name(path.stem + ".rejected.jsonl")
                with rejected_path.open("w", encoding="utf-8", newline="\n") as stream:
                    for record in rejected_records:
                        stream.write(json.dumps(record, sort_keys=True, separators=(",", ":")))
                        stream.write("\n")
                validation["rejected_path"] = str(rejected_path)
        return {"records": records, "rejected_records": rejected_records, "validation": validation}

    @staticmethod
    def _find_freecad_command(command: Optional[Union[str, Path]]) -> Path:
        if command:
            path = Path(command).expanduser()
            if path.is_file():
                return path.resolve()
            raise FileNotFoundError(f"FreeCAD command-line executable not found: {path}")

        configured = os.environ.get("FREECAD_CMD")
        candidates = [configured] if configured else []
        candidates.extend([
            shutil.which("freecadcmd"),
            shutil.which("FreeCADCmd.exe"),
        ])
        for base in (os.environ.get("ProgramFiles"), os.environ.get("ProgramFiles(x86)"), r"C:\Program Files", r"C:\Program Files (x86)"):
            if base:
                candidates.extend(str(path) for path in Path(base).glob("FreeCAD*/bin/freecadcmd.exe"))
        for candidate in candidates:
            if candidate and Path(candidate).is_file():
                return Path(candidate).resolve()
        raise FileNotFoundError(
            "FreeCADCmd was not found; set FREECAD_CMD or pass freecad_command explicitly"
        )

    def _make_record(
        self,
        index: int,
        part_type: str,
        prompt: str,
        requirements: Dict[str, Any],
        commands: List[Dict[str, Any]],
        expected_geometry: Dict[str, Any],
        formula: str,
    ) -> Dict[str, Any]:
        record_id = hashlib.sha256(
            f"{self.seed}:{index}:{json.dumps(requirements, sort_keys=True)}".encode("utf-8")
        ).hexdigest()[:20]
        return {
            "id": record_id,
            "input": prompt,
            "requirements": requirements,
            "commands": commands,
            "expected_geometry": {
                **expected_geometry,
                "volume_mm3": round(expected_geometry["volume_mm3"], 6),
                "surface_area_mm2": round(expected_geometry["surface_area_mm2"], 6),
                "solid_count": 1,
            },
            "ground_truth": {
                "kind": "analytic",
                "valid_solid_expected": True,
                "cad_kernel_validation": "pending",
                "render_path": None,
            },
            "split": self._split_for_index(index),
            "source": "synthetic",
            "license": "CC0-1.0",
            "metadata": {
                "generator": "SyntheticDatasetFactory",
                "generator_version": self.GENERATOR_VERSION,
                "seed": self.seed,
                "index": index,
                "template": part_type,
                "ground_truth_formula": formula,
            },
        }

    def _generate_plate(self, index: int, rng: random.Random) -> Dict[str, Any]:
        width = float(rng.randint(60, 180))
        height = float(rng.randint(60, 180))
        thickness = float(rng.randint(3, 12))
        hole_count = rng.choice((0, 2, 4))
        hole_diameter = float(rng.choice((4, 5, 6, 8))) if hole_count else None
        hole_pattern = "none"
        positions: List[List[float]] = []

        if hole_count:
            margin = max(10.0, hole_diameter * 1.5)
            x_offset = width / 2 - margin
            y_offset = height / 2 - margin
            if hole_count == 2:
                hole_pattern = "linear"
                positions = [[-x_offset, 0.0], [x_offset, 0.0]]
            else:
                hole_pattern = "grid"
                positions = [
                    [-x_offset, -y_offset],
                    [x_offset, -y_offset],
                    [-x_offset, y_offset],
                    [x_offset, y_offset],
                ]

        requirements = {
            "part_type": "plate",
            "dimensions": {"width": width, "height": height, "thickness": thickness},
            "holes": {
                "count": hole_count,
                "diameter": hole_diameter,
                "pattern": hole_pattern,
                "positions": positions,
                "through": bool(hole_count),
            },
            "features": {"fillet_radius": None, "chamfer_distance": None},
            "material": None,
            "manufacturing": None,
            "units": "mm",
        }

        name = f"SyntheticPlate_{index:06d}"
        commands: List[Dict[str, Any]] = [
            {"operation": "create_document", "parameters": {"name": name}},
            {"operation": "create_body", "parameters": {"body_name": "Body"}},
            {"operation": "create_sketch", "parameters": {"id": "SketchBase", "body_name": "Body"}},
            {
                "operation": "add_rectangle",
                "parameters": {
                    "center": [0.0, 0.0, 0.0],
                    "width": width,
                    "height": height,
                    "sketch_name": "SketchBase",
                },
            },
            {
                "operation": "pad",
                "parameters": {"sketch": "SketchBase", "length": thickness, "body_name": "Body"},
            },
        ]

        if hole_count:
            commands.append({
                "operation": "create_sketch",
                "parameters": {"id": "SketchHoles", "body_name": "Body"},
            })
            for x, y in positions:
                commands.append({
                    "operation": "add_circle",
                    "parameters": {
                        "center": [x, y, thickness],
                        "radius": hole_diameter / 2,
                        "sketch_name": "SketchHoles",
                    },
                })
            commands.append({
                "operation": "pocket",
                "parameters": {
                    "sketch": "SketchHoles",
                    "length": thickness,
                    "direction": [0.0, 0.0, 1.0],
                    "body_name": "Body",
                },
            })

        removed_area = hole_count * math.pi * (hole_diameter / 2) ** 2 if hole_count else 0.0
        volume = (width * height - removed_area) * thickness
        surface_area = (
            2 * (width * height - removed_area)
            + 2 * (width + height) * thickness
            + (hole_count * math.pi * hole_diameter * thickness if hole_count else 0.0)
        )
        prompt_holes = (
            f" with {hole_count} through holes of diameter {hole_diameter:g} mm"
            if hole_count else ""
        )
        return self._make_record(
            index=index,
            part_type="plate",
            prompt=(
                f"Create a {width:g} x {height:g} x {thickness:g} mm plate"
                f"{prompt_holes}."
            ),
            requirements=requirements,
            commands=commands,
            expected_geometry={
                "width": width,
                "height": height,
                "depth": thickness,
                "volume_mm3": volume,
                "surface_area_mm2": surface_area,
            },
            formula="rectangular plate with optional through-hole cylinders",
        )

    def _generate_shaft(self, index: int, rng: random.Random) -> Dict[str, Any]:
        diameter = float(rng.randint(12, 50))
        length = float(rng.randint(60, 240))
        radius = diameter / 2
        requirements = {
            "part_type": "shaft",
            "dimensions": {"diameter": diameter, "length": length},
            "holes": {"count": 0, "diameter": None, "pattern": "none", "positions": [], "through": False},
            "features": {"fillet_radius": None, "chamfer_distance": None, "keyway": False},
            "material": None,
            "manufacturing": None,
            "units": "mm",
        }
        name = f"SyntheticShaft_{index:06d}"
        commands = [
            {"operation": "create_document", "parameters": {"name": name}},
            {"operation": "create_body", "parameters": {"body_name": "Body"}},
            {"operation": "create_sketch", "parameters": {"id": "SketchProfile", "body_name": "Body"}},
            {"operation": "add_circle", "parameters": {"center": [0.0, 0.0, 0.0], "radius": radius, "sketch_name": "SketchProfile"}},
            {"operation": "pad", "parameters": {"sketch": "SketchProfile", "length": length, "body_name": "Body"}},
        ]
        return self._make_record(
            index,
            "shaft",
            f"Create a cylindrical shaft with {diameter:g} mm diameter and {length:g} mm length.",
            requirements,
            commands,
            {
                "width": diameter,
                "height": diameter,
                "depth": length,
                "volume_mm3": math.pi * radius ** 2 * length,
                "surface_area_mm2": 2 * math.pi * radius * length + 2 * math.pi * radius ** 2,
            },
            "cylinder with two planar ends",
        )

    def _generate_bracket(self, index: int, rng: random.Random) -> Dict[str, Any]:
        width = float(rng.randint(80, 160))
        height = float(rng.randint(80, 160))
        thickness = float(rng.randint(4, 10))
        leg_width = float(rng.randint(12, 24))
        hole_diameter = 5.0
        hole_positions = [
            [width / 2, leg_width / 2],
            [leg_width / 2, height / 2],
        ]
        profile = [
            [0.0, 0.0], [width, 0.0], [width, leg_width],
            [leg_width, leg_width], [leg_width, height], [0.0, height],
        ]
        requirements = {
            "part_type": "bracket",
            "dimensions": {"width": width, "height": height, "thickness": thickness, "leg_width": leg_width},
            "holes": {"count": 2, "diameter": hole_diameter, "pattern": "custom", "positions": hole_positions, "through": True},
            "features": {"fillet_radius": None, "chamfer_distance": None},
            "material": None,
            "manufacturing": None,
            "units": "mm",
        }
        name = f"SyntheticBracket_{index:06d}"
        commands: List[Dict[str, Any]] = [
            {"operation": "create_document", "parameters": {"name": name}},
            {"operation": "create_body", "parameters": {"body_name": "Body"}},
            {"operation": "create_sketch", "parameters": {"id": "SketchProfile", "body_name": "Body"}},
        ]
        for start, end in zip(profile, profile[1:] + profile[:1]):
            commands.append({
                "operation": "add_line",
                "parameters": {
                    "start_point": [start[0], start[1], 0.0],
                    "end_point": [end[0], end[1], 0.0],
                    "sketch_name": "SketchProfile",
                },
            })
        commands.append({"operation": "pad", "parameters": {"sketch": "SketchProfile", "length": thickness, "body_name": "Body"}})
        commands.append({"operation": "create_sketch", "parameters": {"id": "SketchHoles", "body_name": "Body"}})
        for x, y in hole_positions:
            commands.append({
                "operation": "add_circle",
                "parameters": {"center": [x, y, thickness], "radius": hole_diameter / 2, "sketch_name": "SketchHoles"},
            })
        commands.append({"operation": "pocket", "parameters": {"sketch": "SketchHoles", "length": thickness, "body_name": "Body"}})

        section_area = leg_width * (width + height - leg_width)
        hole_area = 2 * math.pi * (hole_diameter / 2) ** 2
        return self._make_record(
            index,
            "bracket",
            f"Create an L-bracket {width:g} x {height:g} x {thickness:g} mm with {leg_width:g} mm legs and two 5 mm mounting holes.",
            requirements,
            commands,
            {
                "width": width,
                "height": height,
                "depth": thickness,
                "volume_mm3": (section_area - hole_area) * thickness,
                "surface_area_mm2": 2 * (section_area - hole_area) + 2 * (width + height) * thickness + 2 * math.pi * hole_diameter * thickness,
            },
            "extruded L profile with two through holes",
        )

    @staticmethod
    def _split_for_index(index: int) -> str:
        position = index % 10
        if position == 8:
            return "validation"
        if position == 9:
            return "test"
        return "train"


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Generate deterministic synthetic CAD command data.")
    parser.add_argument("--count", type=int, default=100, help="Number of examples to generate")
    parser.add_argument("--seed", type=int, default=0, help="Deterministic random seed")
    parser.add_argument(
        "--output",
        default="datasets/synthetic/parts-v0.2.0.jsonl",
        help="Output JSONL path",
    )
    parser.add_argument("--part-type", choices=["plate", "shaft", "bracket"], default="plate")
    parser.add_argument("--validate-with-freecad", action="store_true", help="Run FreeCADCmd validation and create CAD artifacts")
    parser.add_argument("--freecad-command", help="Path to FreeCADCmd executable (or set FREECAD_CMD)")
    parser.add_argument("--artifact-dir", help="Directory for FCStd, STEP, preview SVG, and validation results")
    parser.add_argument("--include-failed", action="store_true", help="Keep failed kernel/render records in the main dataset")
    args = parser.parse_args(argv)

    factory = SyntheticDatasetFactory(seed=args.seed)
    result = factory.generate_dataset(
        args.count,
        args.output,
        part_type=args.part_type,
        validate_with_freecad=args.validate_with_freecad,
        freecad_command=args.freecad_command,
        artifact_dir=args.artifact_dir,
        include_failed=args.include_failed,
    )
    records = result["records"]
    split_counts = {
        name: sum(record["split"] == name for record in records)
        for name in ("train", "validation", "test")
    }
    print(f"Wrote {len(records)} {args.part_type} examples to {args.output}")
    print(f"Split counts: {split_counts}")
    if result["rejected_records"]:
        print(f"Rejected records saved separately: {len(result['rejected_records'])}")
    if result["validation"]:
        print(f"FreeCAD validation: {result['validation']['counts']}")
        print(f"CAD artifacts: {result['validation']['artifact_dir']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())