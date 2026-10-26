"""Tests for deterministic synthetic CAD dataset generation."""

import json
import math
import tempfile
import unittest
from pathlib import Path

from cad.controller.command_schema import validate_commands
from cad.controller.sketch import SketchController
from dataset_factory import SyntheticDatasetFactory


class TestSyntheticDatasetFactory(unittest.TestCase):
    def test_sketch_controller_reuses_existing_document_for_later_sketches(self):
        class DocumentStub:
            def __init__(self):
                self.active = "existing-document"
                self.create_calls = 0

            def get_active_document(self):
                return self.active

            def create_document(self, name=None):
                self.create_calls += 1
                self.active = name or "new-document"
                return {"status": "success", "document_name": self.active}

            def create_body(self, body_name):
                return {"status": "success", "body_name": body_name}

        class PlatformStub:
            def __init__(self):
                self.sketches = []

            def is_available(self):
                return True

            def create_sketch(self, body_name, sketch_name):
                self.sketches.append((body_name, sketch_name))
                return True

        document = DocumentStub()
        platform = PlatformStub()
        controller = SketchController(document, platform)

        first = controller.create_sketch("Body", "SketchBase")
        second = controller.create_sketch("Body", "SketchHoles")

        self.assertEqual(first["status"], "success")
        self.assertEqual(second["status"], "success")
        self.assertEqual(document.create_calls, 0)
        self.assertEqual(platform.sketches, [("Body", "SketchBase"), ("Body", "SketchHoles")])

    def test_generation_is_deterministic_and_schema_valid(self):
        first = SyntheticDatasetFactory(seed=41).generate_records(12)
        second = SyntheticDatasetFactory(seed=41).generate_records(12)

        self.assertEqual(first, second)
        self.assertEqual(len(first), 12)
        self.assertEqual(len({record["id"] for record in first}), 12)
        for record in first:
            self.assertEqual(record["source"], "synthetic")
            self.assertTrue(validate_commands(record["commands"])["valid"])
            expected = record["expected_geometry"]
            self.assertEqual(expected["width"], record["requirements"]["dimensions"]["width"])
            self.assertEqual(expected["height"], record["requirements"]["dimensions"]["height"])
            self.assertEqual(expected["depth"], record["requirements"]["dimensions"]["thickness"])
            self.assertGreater(expected["volume_mm3"], 0)
            holes = record["requirements"]["holes"]
            expected_volume = (
                expected["width"] * expected["height"]
                - holes["count"] * math.pi * (holes["diameter"] / 2) ** 2
                if holes["count"] else expected["width"] * expected["height"]
            ) * expected["depth"]
            self.assertAlmostEqual(expected["volume_mm3"], expected_volume, places=5)
            self.assertEqual(
                sum(command["operation"] == "add_circle" for command in record["commands"]),
                holes["count"],
            )

    def test_shaft_and_bracket_templates_have_valid_commands_and_ground_truth(self):
        factory = SyntheticDatasetFactory(seed=17)
        shaft = factory.generate_records(1, part_type="shaft")[0]
        bracket = factory.generate_records(1, part_type="bracket")[0]

        for record in (shaft, bracket):
            self.assertTrue(validate_commands(record["commands"])["valid"])
            self.assertGreater(record["expected_geometry"]["volume_mm3"], 0)

        shaft_dims = shaft["requirements"]["dimensions"]
        shaft_expected_volume = math.pi * (shaft_dims["diameter"] / 2) ** 2 * shaft_dims["length"]
        self.assertAlmostEqual(shaft["expected_geometry"]["volume_mm3"], shaft_expected_volume, places=5)
        self.assertEqual(shaft["requirements"]["part_type"], "shaft")
        self.assertIn("add_circle", [command["operation"] for command in shaft["commands"]])

        bracket_req = bracket["requirements"]
        bracket_dims = bracket_req["dimensions"]
        leg = bracket_dims["leg_width"]
        section_area = leg * (bracket_dims["width"] + bracket_dims["height"] - leg)
        hole_area = bracket_req["holes"]["count"] * math.pi * (bracket_req["holes"]["diameter"] / 2) ** 2
        expected_volume = (section_area - hole_area) * bracket_dims["thickness"]
        self.assertAlmostEqual(bracket["expected_geometry"]["volume_mm3"], expected_volume, places=5)
        self.assertEqual(bracket["requirements"]["part_type"], "bracket")

    def test_jsonl_export_round_trips_records(self):
        factory = SyntheticDatasetFactory(seed=7)
        expected = factory.generate_records(3)
        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "plates.jsonl"
            written = factory.write_jsonl(3, output_path)
            actual = [json.loads(line) for line in output_path.read_text(encoding="utf-8").splitlines()]

        self.assertEqual(written, expected)
        self.assertEqual(actual, expected)
        self.assertEqual([item["split"] for item in actual], ["train", "train", "train"])

    def test_validated_dataset_rejects_kernel_or_render_failures(self):
        factory = SyntheticDatasetFactory(seed=13)
        record_id = factory.generate_records(1)[0]["id"]
        factory.run_freecad_worker = lambda *args, **kwargs: {
            "results_path": "worker-results.jsonl",
            "artifact_dir": "artifacts",
            "counts": {"pass": 0, "fail": 1},
            "results": [{
                "id": record_id,
                "cad_kernel_validation": "fail",
                "render_status": "pass",
                "checks": {"volume_mm3": False},
                "files": {"preview_svg": "preview.svg"},
            }],
        }

        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "validated.jsonl"
            result = factory.generate_dataset(1, output_path, validate_with_freecad=True)
            rejected_path = Path(temp_dir) / "validated.rejected.jsonl"
            rejected = json.loads(rejected_path.read_text(encoding="utf-8").splitlines()[0])
            accepted_lines = output_path.read_text(encoding="utf-8").splitlines()

        self.assertEqual(result["records"], [])
        self.assertEqual(len(result["rejected_records"]), 1)
        self.assertEqual(rejected["ground_truth"]["cad_kernel_validation"], "fail")
        self.assertEqual(accepted_lines, [])

    def test_splits_are_stable_across_batch_size(self):
        factory = SyntheticDatasetFactory(seed=9)
        small = factory.generate_records(10)
        large = factory.generate_records(20)
        self.assertEqual([item["split"] for item in small], [item["split"] for item in large[:10]])
        self.assertEqual(large[8]["split"], "validation")
        self.assertEqual(large[9]["split"], "test")

    def test_freecad_worker_validates_and_renders_hole_plate(self):
        factory = SyntheticDatasetFactory(seed=1)
        try:
            freecad_command = factory._find_freecad_command(None)
        except FileNotFoundError:
            self.skipTest("FreeCADCmd is not installed")

        with tempfile.TemporaryDirectory() as temp_dir:
            output_path = Path(temp_dir) / "holes.jsonl"
            artifact_dir = Path(temp_dir) / "artifacts"
            result = factory.generate_dataset(
                1,
                output_path,
                validate_with_freecad=True,
                freecad_command=freecad_command,
                artifact_dir=artifact_dir,
            )

            record = result["records"][0]
            self.assertEqual(record["requirements"]["holes"]["count"], 2)
            self.assertEqual(record["ground_truth"]["cad_kernel_validation"], "pass")
            self.assertTrue(Path(record["ground_truth"]["render_path"]).is_file())
            self.assertEqual(result["validation"]["counts"]["pass"], 1)

    def test_freecad_worker_validates_shaft_and_bracket_templates(self):
        factory = SyntheticDatasetFactory(seed=2)
        try:
            freecad_command = factory._find_freecad_command(None)
        except FileNotFoundError:
            self.skipTest("FreeCADCmd is not installed")

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            outcomes = []
            preview_files_exist = True
            for part_type in ("shaft", "bracket"):
                input_path = temp_path / f"{part_type}.jsonl"
                artifact_dir = temp_path / f"{part_type}_artifacts"
                factory.write_jsonl(1, input_path, part_type=part_type)
                outcome = factory.run_freecad_worker(
                    input_path,
                    artifact_dir,
                    freecad_command=freecad_command,
                )
                outcomes.extend(outcome["results"])
                preview_files_exist = preview_files_exist and all(
                    Path(item["files"]["preview_svg"]).is_file()
                    for item in outcome["results"]
                )

        self.assertEqual(len(outcomes), 2)
        self.assertTrue(all(item["cad_kernel_validation"] == "pass" for item in outcomes))
        self.assertTrue(preview_files_exist)


if __name__ == "__main__":
    unittest.main()
