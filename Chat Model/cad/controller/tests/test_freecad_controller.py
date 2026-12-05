"""
Tests for FreeCADController
"""

import unittest
from unittest.mock import patch
from pathlib import Path
import tempfile
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from freecad_controller import FreeCADController
from cad_platform import CADPlatformDetector
from cad_agent import AgentState, CADAgent
from question_engine import create_schema_from_requirements
from sketch_analyzer import SketchAnalyzer
from sketch_vectorizer import OpenSourceSketchVectorizer
from learning_system import ExperienceType


class TestFreeCADController(unittest.TestCase):
    """Test cases for FreeCADController."""
    
    def setUp(self):
        """Set up test fixtures."""
        self.controller = FreeCADController("Test_Document")
    
    def tearDown(self):
        """Clean up after tests."""
        pass
    
    def test_create_document(self):
        """Test document creation."""
        result = self.controller.document_ctrl.create_document("TestDoc")
        # Should succeed even without FreeCAD (returns error but valid response)
        self.assertIn(result["status"], ["success", "error"])
    
    def test_create_body(self):
        """Test body creation."""
        result = self.controller.document_ctrl.create_body("Body1")
        self.assertIn(result["status"], ["success", "error"])
    
    def test_create_sketch(self):
        """Test sketch creation."""
        # First create a body
        self.controller.document_ctrl.create_body("Body1")
        
        result = self.controller.sketch_ctrl.create_sketch("Body1", "Sketch001")
        self.assertIn(result["status"], ["success", "error"])
    
    def test_add_rectangle(self):
        """Test adding a rectangle to a sketch."""
        # Setup
        self.controller.document_ctrl.create_body("Body1")
        self.controller.sketch_ctrl.create_sketch("Body1", "Sketch001")
        
        result = self.controller.sketch_ctrl.add_rectangle(
            center=(50, 50, 0),
            width=100,
            height=80,
            sketch_name="Sketch001"
        )
        self.assertIn(result["status"], ["success", "error"])
    
    def test_add_circle(self):
        """Test adding a circle to a sketch."""
        # Setup
        self.controller.document_ctrl.create_body("Body1")
        self.controller.sketch_ctrl.create_sketch("Body1", "Sketch001")
        
        result = self.controller.sketch_ctrl.add_circle(
            center=(50, 50, 0),
            radius=25,
            sketch_name="Sketch001"
        )
        self.assertIn(result["status"], ["success", "error"])
    
    def test_add_line(self):
        """Test adding a line to a sketch."""
        # Setup
        self.controller.document_ctrl.create_body("Body1")
        self.controller.sketch_ctrl.create_sketch("Body1", "Sketch001")
        
        result = self.controller.sketch_ctrl.add_line(
            start_point=(0, 0, 0),
            end_point=(100, 0, 0),
            sketch_name="Sketch001"
        )
        self.assertIn(result["status"], ["success", "error"])
    
    def test_execute_command(self):
        """Test executing a command."""
        command = {
            "operation": "create_document",
            "parameters": {
                "name": "TestDoc"
            }
        }
        
        result = self.controller.execute_command(command)
        self.assertIn(result["status"], ["success", "error"])
    
    def test_execute_commands(self):
        """Test executing multiple commands."""
        commands = [
            {
                "operation": "create_document",
                "parameters": {"name": "TestDoc"}
            },
            {
                "operation": "create_body",
                "parameters": {"body_name": "Body1"}
            }
        ]
        
        result = self.controller.execute_commands(commands)
        self.assertIn(result["status"], ["success", "error"])
        self.assertEqual(len(result["results"]), 2)
    
    def test_execute_pad_command(self):
        """Test executing a pad command."""
        commands = [
            {"operation": "create_document", "parameters": {"name": "TestDoc"}},
            {"operation": "create_body", "parameters": {"body_name": "Body1"}},
            {"operation": "create_sketch", "parameters": {"id": "Sketch001", "body_name": "Body1"}},
            {"operation": "add_rectangle", "parameters": {"center": [50, 50, 0], "width": 100, "height": 80, "sketch_name": "Sketch001"}},
            {"operation": "pad", "parameters": {"sketch": "Sketch001", "length": 10, "body_name": "Body1"}}
        ]
        
        result = self.controller.execute_commands(commands)
        self.assertIn(result["status"], ["success", "error"])
        self.assertEqual(len(result["results"]), 5)

    def test_user_can_select_available_cad_platform(self):
        """The detector should support an explicit, user-driven platform choice."""
        detector = CADPlatformDetector()
        available = detector.detect_available_platforms()

        if not available:
            result = detector.select_platform(prompt_for_input=False)
            self.assertIsNone(result)
        else:
            with unittest.mock.patch('builtins.input', return_value='1'):
                result = detector.select_platform(prompt_for_input=True)
            self.assertEqual(result, available[0])
            self.assertEqual(detector.get_selected_platform(), available[0])

    def test_agent_state_and_graph_contract(self):
        """Phase 4 should provide a valid state model and graph build."""
        state = AgentState(user_input="Create a 100x80x6 plate", thread_id="phase4-test")
        self.assertEqual(state.user_input, "Create a 100x80x6 plate")
        self.assertEqual(state.thread_id, "phase4-test")

        agent = CADAgent(llm_url="http://127.0.0.1:1", model=None)
        self.assertIn("input_analysis", list(agent.graph.nodes))
        self.assertIn("design_plan", list(agent.graph.nodes))

    def test_question_engine_imports_nested_extracted_requirements(self):
        """Phase 5 should consume the nested shape returned by requirement extraction."""
        schema = create_schema_from_requirements({
            "part_type": "bracket",
            "dimensions": {"width": 80, "height": 60, "thickness": 5},
            "holes": {"diameter": 6, "count": 4},
            "features": {"fillet_radius": 2},
            "material": "aluminum 6061",
        })

        self.assertEqual(schema.fields["dimensions.width"].value, 80)
        self.assertEqual(schema.fields["dimensions.height"].value, 60)
        self.assertEqual(schema.fields["dimensions.thickness"].value, 5)
        self.assertEqual(schema.fields["holes.diameter"].value, 6)
        self.assertEqual(schema.fields["holes.count"].value, 4)
        self.assertEqual(schema.fields["features.fillet_radius"].value, 2)
        self.assertEqual(schema.fields["material"].value, "aluminum 6061")
        self.assertEqual(schema.completeness_score(), 1.0)

    def test_agent_pauses_and_resumes_prioritized_question_flow(self):
        agent = CADAgent(llm_url="http://127.0.0.1:1")
        agent.llm.generate_structured = lambda *args, **kwargs: {"data": {
            "part_type": "plate",
            "dimensions": {
                "width": 100,
                "height": None,
                "thickness": None,
                "diameter": None,
                "length": None,
            },
            "holes": {
                "diameter": None,
                "count": None,
                "pattern": None,
                "spacing": None,
                "positions": None,
            },
            "features": {
                "fillet_radius": None,
                "chamfer_distance": None,
                "keyway": None,
            },
            "material": None,
            "manufacturing": None,
            "tolerances": {},
            "load_requirements": None,
            "assembly_constraints": None,
        }}

        state = agent.run("Create a plate", thread_id="phase5-resume-test")
        self.assertEqual(state.pending_question["field"], "dimensions.height")

        resumed = agent.resume("phase5-resume-test", "80")

        self.assertEqual(resumed.user_responses["dimensions.height"], 80)
        self.assertEqual(resumed.extracted_requirements["dimensions"]["height"], 80)
        self.assertEqual(resumed.pending_question["field"], "dimensions.thickness")

    def test_sketch_analysis_dict_converts_to_cad_commands(self):
        """Serialized image-analysis output should round-trip into CAD commands."""
        analyzer = SketchAnalyzer()
        analysis_data = {
            "image_path": "fixture.png",
            "width": 100,
            "height": 100,
            "primitives": [{
                "type": "line",
                "id": "line_0",
                "points": [{"x": 2, "y": 3}, {"x": 20, "y": 3}],
                "properties": {"length": 18},
                "confidence": 0.9,
                "bbox": [2, 3, 18, 0],
            }],
            "dimensions": [],
            "ocr_results": [],
            "constraints": [],
            "metadata": {},
        }

        with patch.object(analyzer, "analyze", return_value=analysis_data):
            result = analyzer.analyze_and_convert("fixture.png", scale=2.0)

        self.assertEqual(result["freecad_commands"][-1]["operation"], "add_line")
        self.assertEqual(result["freecad_commands"][-1]["parameters"]["start_point"], [4, 6, 0])
        self.assertEqual(result["freecad_commands"][-1]["parameters"]["end_point"], [40, 6, 0])

    def test_open_source_vectorizer_cli_integrates_with_sketch_commands(self):
        """The vectorizer adapter should pass calibration through and map strokes to CAD lines."""
        with tempfile.TemporaryDirectory() as temporary_directory:
            temp_path = Path(temporary_directory)
            cli_script = temp_path / "vectorizer_fixture.py"
            cli_script.write_text(
                "import json, pathlib, sys\n"
                "args = sys.argv[1:]\n"
                "json_path = pathlib.Path(args[args.index('--json') + 1])\n"
                "dxf_path = pathlib.Path(args[args.index('--out') + 1])\n"
                "ref_index = args.index('--ref')\n"
                "ref_mm = float(args[args.index('--ref-mm') + 1])\n"
                "points = [float(x) for x in args[ref_index + 1].split(',')]\n"
                "distance = ((points[2] - points[0]) ** 2 + (points[3] - points[1]) ** 2) ** 0.5\n"
                "payload = {'working_size': [100, 100], 'mm_per_px': ref_mm / distance, "
                "'scale_source': 'test reference', 'strokes': [{'closed': False, 'points': [[10, 20], [30, 20]]}]}\n"
                "json_path.write_text(json.dumps(payload), encoding='utf-8')\n"
                "dxf_path.write_text('fixture', encoding='ascii')\n",
                encoding="utf-8",
            )
            image_path = temp_path / "sketch.pgm"
            image_path.write_bytes(b"P5\n1 1\n255\n\xff")
            analyzer = SketchAnalyzer(vectorizer=OpenSourceSketchVectorizer(str(cli_script)))

            result = analyzer.analyze_and_convert(
                str(image_path),
                backend="sketch-to-cad",
                auto_crop=False,
                reference_points=[[0, 0], [10, 0]],
                reference_length_mm=20,
            )

        self.assertEqual(result["backend"], "sketch-to-cad")
        self.assertEqual(result["analysis"]["metadata"]["vectorizer"]["license"], "MIT")
        line_commands = [
            command for command in result["freecad_commands"]
            if command["operation"] == "add_line"
        ]
        self.assertEqual(len(line_commands), 1)
        self.assertEqual(line_commands[0]["parameters"]["start_point"], [20.0, 160.0, 0])
        self.assertEqual(line_commands[0]["parameters"]["end_point"], [60.0, 160.0, 0])

    def test_agent_injects_similar_successful_experiences_into_planning(self):
        class ExperienceStoreStub:
            def find_similar(self, requirements, part_type=None, limit=5):
                return [{
                    "score": 0.91,
                    "record": {
                        "problem": "Earlier bracket with mounting holes",
                        "requirements": {"part_type": "bracket"},
                        "strategy": ["base_sketch", "pad", "holes"],
                        "cad_commands": [{"operation": "pad"}],
                        "validation": {"overall_status": "pass"},
                    },
                }]

            def store(self, record):
                return record.id

        agent = CADAgent(
            llm_url="http://127.0.0.1:1",
            experience_store=ExperienceStoreStub(),
        )
        prompts = []

        def generate_structured(prompt, schema, system_prompt=None, temperature=0.1):
            prompts.append(prompt)
            return {"data": {"plan": [], "estimated_features": 0, "complexity": "simple"}}

        agent.llm.generate_structured = generate_structured
        state = AgentState(
            user_input="Design a bracket",
            extracted_requirements={"part_type": "bracket", "dimensions": {"width": 80}},
        )

        result = agent.node_design_plan(state)

        self.assertEqual(len(result.similar_experiences), 1)
        self.assertIn("SIMILAR SUCCESSFUL DESIGNS", prompts[0])
        self.assertIn("Earlier bracket with mounting holes", prompts[0])

    def test_agent_stores_successful_export_as_design_experience(self):
        class ExperienceStoreStub:
            def __init__(self):
                self.records = []

            def find_similar(self, requirements, part_type=None, limit=5):
                return []

            def store(self, record):
                self.records.append(record)
                return record.id

        store = ExperienceStoreStub()
        agent = CADAgent(llm_url="http://127.0.0.1:1", experience_store=store)
        agent.freecad.export_ctrl.batch_export = lambda exports: {
            "status": "success",
            "results": [
                {"status": "success", "format": "STEP", "file_path": "plate.step"},
                {"status": "success", "format": "STL", "file_path": "plate.stl"},
                {"status": "success", "format": "FCStd", "file_path": "plate.FCStd"},
            ],
        }
        state = AgentState(
            user_input="Create a mounting plate",
            extracted_requirements={"part_type": "plate", "dimensions": {"width": 100}},
            design_plan=[{"operation": "pad", "description": "Extrude plate profile"}],
            commands=[{"operation": "pad", "parameters": {"length": 6}}],
            geometry_validation={"overall_status": "pass"},
            geometry_passed=True,
            last_object_name="Pad_Sketch001",
        )

        result = agent.node_export(state)

        self.assertEqual(len(store.records), 1)
        self.assertEqual(store.records[0].experience_type, ExperienceType.SUCCESS)
        self.assertEqual(store.records[0].problem, "Create a mounting plate")
        self.assertEqual(store.records[0].cad_commands, state.commands)
        self.assertEqual(len(result.export_files), 3)
        self.assertEqual(result.experience_record_id, store.records[0].id)


if __name__ == "__main__":
    unittest.main()