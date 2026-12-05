import tempfile
import unittest

from cad_backend_agent import CADBackendAgent


class CADBackendAgentPromptTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.agent = CADBackendAgent(output_dir=self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_extract_plate_dimensions(self):
        parameters = self.agent._extract_parameters("Create a plate 120 x 80 x 5 mm")

        self.assertEqual(parameters["width"], 120.0)
        self.assertEqual(parameters["height"], 80.0)
        self.assertEqual(parameters["thickness"], 5.0)

    def test_extract_labeled_shaft_dimensions(self):
        parameters = self.agent._extract_parameters("Make a shaft with diameter 18 mm and length 150 mm")

        self.assertEqual(parameters["diameter"], 18.0)
        self.assertEqual(parameters["length"], 150.0)

    def test_hole_pattern_script_uses_prompt_values(self):
        script = self.agent._build_script(
            "Create a 100 x 60 x 4 mm plate with a 3 x 4 hole pattern, hole diameter 8 mm",
            "hole_plate",
        )

        self.assertIn("width = 100.0", script)
        self.assertIn("height = 60.0", script)
        self.assertIn("thickness = 4.0", script)
        self.assertIn("hole_diameter = 8.0", script)
        self.assertIn("count_x = 3", script)
        self.assertIn("count_y = 4", script)

    def test_structured_requirements_override_prompt_defaults(self):
        script = self.agent._build_script(
            "Create a mounting plate",
            "structured_plate",
            {
                "part_type": "plate",
                "dimensions": {"width": 240.0, "height": 160.0, "thickness": 8.0},
                "holes": {"diameter": 10.0, "count": 4, "pattern": "grid"},
            },
        )

        self.assertIn("Part.makeBox(240.0, 160.0, 8.0)", script)


if __name__ == "__main__":
    unittest.main()
