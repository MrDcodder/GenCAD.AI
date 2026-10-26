"""Adapter for the MIT-licensed sketch-to-cad vectorizer.

Upstream project: https://github.com/wgycyst/sketch-to-cad
The upstream CLI is kept unmodified under vendor/sketch-to-cad.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple


class SketchVectorizerError(RuntimeError):
    """Raised when the external sketch vectorizer cannot process an image."""


class OpenSourceSketchVectorizer:
    """Run upstream sketch-to-cad and return its JSON stroke trace.

    The upstream script is located from ``SKETCH_TO_CAD_SCRIPT`` or the vendored
    checkout, so the application does not copy or modify third-party source.
    """

    UPSTREAM_URL = "https://github.com/wgycyst/sketch-to-cad"

    def __init__(self, script_path: Optional[str] = None, timeout: int = 180):
        default_path = Path(__file__).resolve().parent / "vendor" / "sketch-to-cad" / "scripts" / "sketch2cad.py"
        configured_path = script_path or os.environ.get("SKETCH_TO_CAD_SCRIPT")
        self.script_path = Path(configured_path).expanduser() if configured_path else default_path
        self.timeout = timeout

    @property
    def available(self) -> bool:
        return self.script_path.is_file()

    def vectorize(
        self,
        image_path: str,
        *,
        auto_crop: bool = True,
        reference_points: Optional[Sequence[Sequence[float]]] = None,
        reference_length_mm: Optional[float] = None,
        width_mm: Optional[float] = None,
        ortho_snap: float = 0.0,
    ) -> Dict[str, Any]:
        """Vectorize an image and return the upstream JSON trace plus metadata."""
        image = Path(image_path).expanduser().resolve()
        if not image.is_file():
            raise SketchVectorizerError(f"Sketch image not found: {image}")
        if not self.available:
            raise SketchVectorizerError(
                "Open-source vectorizer script not found. Set SKETCH_TO_CAD_SCRIPT "
                "or install the vendored sketch-to-cad checkout."
            )
        if (reference_points is None) != (reference_length_mm is None):
            raise SketchVectorizerError(
                "reference_points and reference_length_mm must be provided together"
            )
        if reference_points is not None:
            if len(reference_points) != 2 or any(len(point) != 2 for point in reference_points):
                raise SketchVectorizerError("reference_points must contain two [x, y] points")
            if reference_length_mm is None or reference_length_mm <= 0:
                raise SketchVectorizerError("reference_length_mm must be greater than zero")

        with tempfile.TemporaryDirectory(prefix="sketch_to_cad_") as temp_dir:
            output_dxf = Path(temp_dir) / "vectorized.dxf"
            output_json = Path(temp_dir) / "vectorized.json"
            command = [
                sys.executable,
                str(self.script_path),
                str(image),
                "--out", str(output_dxf),
                "--json", str(output_json),
                "--no-preview",
            ]
            if auto_crop:
                command.append("--auto-crop")
            if ortho_snap > 0:
                command.extend(["--ortho", str(ortho_snap)])
            if reference_points is not None and reference_length_mm is not None:
                points = [str(coordinate) for point in reference_points for coordinate in point]
                command.extend(["--ref", ",".join(points), "--ref-mm", str(reference_length_mm)])
            elif width_mm is not None:
                if width_mm <= 0:
                    raise SketchVectorizerError("width_mm must be greater than zero")
                command.extend(["--width-mm", str(width_mm)])

            try:
                result = subprocess.run(
                    command,
                    check=False,
                    capture_output=True,
                    text=True,
                    timeout=self.timeout,
                )
            except (OSError, subprocess.TimeoutExpired) as exc:
                raise SketchVectorizerError(f"Could not run sketch-to-cad: {exc}") from exc

            if result.returncode != 0:
                details = result.stderr.strip() or result.stdout.strip() or "no diagnostic output"
                if "No module named" in details:
                    details += (
                        " Install the optional vectorizer dependencies with: "
                        "python -m pip install -r requirements-sketch-to-cad.txt"
                    )
                raise SketchVectorizerError(
                    f"sketch-to-cad exited with code {result.returncode}: {details}"
                )
            if not output_json.is_file():
                raise SketchVectorizerError("sketch-to-cad completed without producing its JSON trace")

            try:
                with output_json.open("r", encoding="utf-8") as stream:
                    payload = json.load(stream)
            except (OSError, json.JSONDecodeError) as exc:
                raise SketchVectorizerError(f"Could not read sketch-to-cad JSON trace: {exc}") from exc

        self._validate_payload(payload)
        payload["upstream"] = {
            "name": "sketch-to-cad",
            "url": self.UPSTREAM_URL,
            "license": "MIT",
        }
        return payload

    @staticmethod
    def _validate_payload(payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise SketchVectorizerError("sketch-to-cad JSON root must be an object")
        size = payload.get("working_size")
        if not isinstance(size, list) or len(size) != 2 or not all(isinstance(n, (int, float)) for n in size):
            raise SketchVectorizerError("sketch-to-cad JSON is missing a valid working_size")
        strokes = payload.get("strokes")
        if not isinstance(strokes, list):
            raise SketchVectorizerError("sketch-to-cad JSON is missing a strokes list")
        for index, stroke in enumerate(strokes):
            points = stroke.get("points") if isinstance(stroke, dict) else None
            if not isinstance(points, list) or any(
                not isinstance(point, list)
                or len(point) != 2
                or not all(isinstance(value, (int, float)) for value in point)
                for point in points
            ):
                raise SketchVectorizerError(f"sketch-to-cad stroke {index} has invalid points")
