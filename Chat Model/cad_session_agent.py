"""
Session-based CAD Agent Manager - Simplified version
Manages multi-turn requirement analysis and CAD generation per session.
Does NOT use LangGraph (which hangs due to Qdrant/FreeCAD imports).
Instead does direct Qwen model calls for requirement extraction.
"""
import json
import os
import re
from typing import Dict, Any, Optional
from datetime import datetime


class SessionAgentManager:
    """
    Simplified session manager for multi-turn CAD requirement analysis.

    Flow:
    1. analyze(prompt) -> Qwen extracts requirements, checks completeness
       - Returns questions if incomplete
       - Returns generation result if complete
    2. respond(answer) -> accepts user answer, re-checks completeness

    Uses direct llama-cpp-python model calls (via ModelManager) to avoid
    HTTP deadlocks and LangGraph overhead.
    """

    REQUIRED_FIELDS_BY_TYPE = {
        "plate": ["dimensions.width", "dimensions.height", "dimensions.thickness"],
        "bracket": ["dimensions.width", "dimensions.height", "dimensions.thickness"],
        "shaft": ["dimensions.diameter", "dimensions.length"],
        "hole_pattern": ["dimensions.width", "dimensions.height", "dimensions.thickness", "holes.diameter"],
        "custom": ["dimensions.width", "dimensions.height", "dimensions.thickness"],
    }

    def __init__(self, llm_url: str = "http://localhost:8000", model: str = None,
                 model_manager: Any = None, cad_backend_agent: Any = None,
                 output_dir: str = "./generated_models"):
        self.llm_url = llm_url
        self.model = model
        self.model_manager = model_manager
        self.cad_backend_agent = cad_backend_agent
        self.output_dir = output_dir
        self.sessions: Dict[str, Dict[str, Any]] = {}

    # ------------------------------------------------------------------
    # Session management
    # ------------------------------------------------------------------
    def _get_or_create_session(self, session_id: str) -> Dict[str, Any]:
        if session_id not in self.sessions:
            self.sessions[session_id] = {
                "requirements": {},
                "missing_fields": [],
                "waiting_for_answer": False,
                "pending_question": None,
                "completed": False,
                "export_files": [],
                "error": None,
                "model_name": None,
                "turn_count": 0,
            }
        return self.sessions[session_id]

    # ------------------------------------------------------------------
    # Requirement extraction via Qwen (direct model call)
    # ------------------------------------------------------------------
    def _extract_requirements(self, prompt: str) -> Dict[str, Any]:
        if not self.model_manager:
            return {"error": "No model manager available"}

        from llm_manager import GenerationConfig

        system_prompt = """You are an expert mechanical engineer. Extract structured engineering requirements from user descriptions.

Use only values supported by the request; output valid JSON only. Use null for unspecified values.

Output schema:
{
  "part_type": "plate|bracket|shaft|hole_pattern|custom",
  "dimensions": {"width": float|null, "height": float|null, "thickness": float|null, "diameter": float|null, "length": float|null},
  "holes": {"diameter": float|null, "count": int|null, "pattern": "grid|circle"|null, "positions": array|null},
  "features": {"fillet_radius": float|null, "chamfer_distance": float|null, "keyway": bool|null},
  "material": string|null,
  "tolerances": object|null
}

Rules:
- All dimensions in millimeters
- Use floats (e.g. 50.0)
- Output raw JSON only, no markdown code blocks"""

        full_prompt = f"{system_prompt}\n\nUser request: {prompt}\n\nExtract requirements as JSON."

        config = GenerationConfig(max_tokens=500, temperature=0.1)
        result = self.model_manager.generate(full_prompt, config, self.model)

        if "error" in result:
            return {"error": result["error"]}

        text = ""
        if "choices" in result:
            text = result["choices"][0].get("text", "")
        elif "content" in result:
            text = result["content"]

        # Strip markdown
        text = re.sub(r'```json\s*', '', text)
        text = re.sub(r'```\s*', '', text).strip()

        try:
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(text[start:end])
        except (json.JSONDecodeError, ValueError):
            pass

        return {"error": "Failed to parse requirements from model output", "raw": text[:500]}

    # ------------------------------------------------------------------
    # Completeness check
    # ------------------------------------------------------------------
    def _get_missing_fields(self, requirements: Dict[str, Any]) -> list:
        part_type = requirements.get("part_type", "custom")
        required = self.REQUIRED_FIELDS_BY_TYPE.get(part_type, self.REQUIRED_FIELDS_BY_TYPE["custom"])

        missing = []
        for field_path in required:
            parts = field_path.split(".")
            val = requirements
            for p in parts:
                if isinstance(val, dict):
                    val = val.get(p)
                else:
                    val = None
                    break
            if val is None:
                missing.append(field_path)

        return missing

    def _generate_clarification_question(self, missing_fields: list, requirements: Dict[str, Any]) -> Dict[str, Any]:
        if not missing_fields:
            return None

        # Pick the first missing field
        field = missing_fields[0]
        field_name = field.split(".")[-1]

        questions = {
            "width": "What is the width of the part (in mm)?",
            "height": "What is the height of the part (in mm)?",
            "thickness": "What is the thickness of the part (in mm)?",
            "diameter": "What is the diameter (in mm)?",
            "length": "What is the length (in mm)?",
            "holes.diameter": "What is the hole diameter (in mm)?",
            "holes.count": "How many holes do you need?",
        }

        question_text = questions.get(field, f"Please specify the {field_name} (in mm).")

        return {
            "question": question_text,
            "field": field,
            "impact": "high",
            "reason": f"Required for {field_name}",
            "suggested_options": [],
        }

    # ------------------------------------------------------------------
    # Main analyze flow
    # ------------------------------------------------------------------
    def analyze(self, session_id: str, prompt: str) -> Dict[str, Any]:
        session = self._get_or_create_session(session_id)

        if session["waiting_for_answer"]:
            return {
                "status": "waiting_for_answer",
                "question": session["pending_question"],
                "message": "Please answer the pending question before submitting a new prompt.",
            }

        if session["completed"]:
            session["completed"] = False
            session["requirements"] = {}
            session["missing_fields"] = []
            session["export_files"] = []
            session["error"] = None
            session["model_name"] = None

        # Step 1: Extract requirements
        extracted = self._extract_requirements(prompt)
        if "error" in extracted:
            session["error"] = extracted["error"]
            return {"status": "error", "message": extracted["error"]}

        session["requirements"] = extracted
        session["original_prompt"] = prompt

        # Step 2: Check completeness
        missing = self._get_missing_fields(extracted)
        session["missing_fields"] = missing

        if missing:
            question = self._generate_clarification_question(missing, extracted)
            session["waiting_for_answer"] = True
            session["pending_question"] = question
            return {
                "status": "question",
                "question": question,
                "message": "We need more information to create your model.",
                "session_id": session_id,
            }

        # Step 3: Complete - generate CAD model
        return self._generate_cad(session, prompt)

    # ------------------------------------------------------------------
    # Respond to clarification question
    # ------------------------------------------------------------------
    def respond(self, session_id: str, answer: str) -> Dict[str, Any]:
        session = self._get_or_create_session(session_id)

        if not session["waiting_for_answer"]:
            return {"status": "error", "message": "No pending question to answer."}

        field = session["missing_fields"][0] if session["missing_fields"] else "unknown"

        # Parse answer value
        if answer is None:
            value = None
        else:
            try:
                value = float(answer)
            except (ValueError, TypeError):
                value = str(answer).strip()

        # Apply answer to requirements
        path_parts = field.split(".")
        req = session["requirements"]
        for part in path_parts[:-1]:
            if part not in req:
                req[part] = {}
            req = req[part]
        req[path_parts[-1]] = value

        session["waiting_for_answer"] = False
        session["pending_question"] = None
        session["missing_fields"] = []

        # Re-check completeness
        missing = self._get_missing_fields(session["requirements"])
        session["missing_fields"] = missing

        if missing:
            question = self._generate_clarification_question(missing, session["requirements"])
            session["waiting_for_answer"] = True
            session["pending_question"] = question
            return {
                "status": "question",
                "question": question,
                "message": "We need a bit more information.",
                "session_id": session_id,
            }

        # Complete - generate CAD model
        prompt = session.get("original_prompt", "Generate CAD model")
        return self._generate_cad(session, prompt)

    # ------------------------------------------------------------------
    # Qwen command generation
    # ------------------------------------------------------------------
    def _qwen_generate_commands(self, prompt: str, requirements: Dict[str, Any]) -> list:
        if not self.model_manager:
            return {"error": "No model manager available"}

        from llm_manager import GenerationConfig

        compact_ops = """
- create_document: {"name": "string"}
- create_body: {"body_name": "string"}
- create_sketch: {"id": "string", "body_name": "string"}
- add_rectangle: {"center": [x,y,z], "width": float, "height": float, "sketch_name": "string"}
- add_circle: {"center": [x,y,z], "radius": float, "sketch_name": "string"}
- add_line: {"start_point": [x,y,z], "end_point": [x,y,z], "sketch_name": "string"}
- pad: {"sketch": "string", "length": float, "direction": [x,y,z], "body_name": "string"}
- pocket: {"sketch": "string", "length": float, "direction": [x,y,z], "body_name": "string"}
- hole: {"diameter": float, "positions": [[x,y,z]], "body_name": "string"}
- export_stl: {"object_name": "string", "file_path": "string"}"""

        cad_prompt = f"""You are an expert FreeCAD automation engineer. Convert natural language CAD requests into precise JSON command sequences.

Rules:
- Output ONLY valid JSON, no markdown code blocks
- Use metric units (mm)
- Follow FreeCAD order: create_document -> create_body -> create_sketch -> add geometry -> pad/pocket/hole -> export_stl
- Use reasonable defaults for missing info
- All dimensions in millimeters, use floats (e.g. 50.0)

Available CAD operations:
{compact_ops}

User request: {prompt}

Requirements: {json.dumps(requirements) if requirements else "none"}

Output format:
{{
  "commands": [
    {{"operation": "create_document", "parameters": {{"name": "plate"}}}},
    {{"operation": "create_body", "parameters": {{"body_name": "Body"}}}},
    {{"operation": "create_sketch", "parameters": {{"id": "Sketch1", "body_name": "Body"}}}},
    {{"operation": "add_rectangle", "parameters": {{"center": [0,0,0], "width": 50.0, "height": 50.0, "sketch_name": "Sketch1"}}}},
    {{"operation": "pad", "parameters": {{"sketch": "Sketch1", "length": 10.0, "direction": [0,0,1], "body_name": "Body"}}}},
    {{"operation": "export_stl", "parameters": {{"object_name": "Body", "file_path": "output.stl"}}}}
  ]
}}

CRITICAL: Use EXACTLY "operation" and "parameters" keys. NO markdown code blocks. Output raw JSON only."""

        config = GenerationConfig(max_tokens=1024, temperature=0.1)
        result = self.model_manager.generate(cad_prompt, config, self.model)

        if "error" in result:
            return {"error": result["error"]}

        text = ""
        if "choices" in result:
            text = result["choices"][0].get("text", "")
        elif "content" in result:
            text = result["content"]

        # Strip markdown
        text = re.sub(r'```json\s*', '', text)
        text = re.sub(r'```\s*', '', text).strip()

        try:
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                parsed = json.loads(text[start:end])
                commands = parsed.get("commands", [])
                if commands:
                    return commands
        except (json.JSONDecodeError, ValueError):
            pass

        return {"error": "Failed to parse CAD commands from model output", "raw": text[:500]}

    # ------------------------------------------------------------------
    # CAD generation via existing backend agent
    # ------------------------------------------------------------------
    def _generate_cad(self, session: Dict[str, Any], prompt: str) -> Dict[str, Any]:
        if not self.cad_backend_agent:
            return {"status": "error", "message": "CAD backend agent not available"}

        target_name = self.cad_backend_agent._slugify(prompt[:40] or "cad_part")
        session["model_name"] = target_name

        # Step 1: Qwen generates CAD commands from requirements
        commands = self._qwen_generate_commands(prompt, session["requirements"])
        if isinstance(commands, dict) and commands.get("error"):
            session["error"] = commands["error"]
            return {"status": "error", "message": commands["error"]}

        # Step 2: Execute commands via FreeCAD
        result = self.cad_backend_agent.execute_llm_commands(
            commands=commands,
            model_name=target_name,
            requirements=session["requirements"],
            export_format="stl",
        )

        if result.get("status") == "error":
            session["error"] = result.get("message", "Generation failed")
            return {"status": "error", "message": result.get("message", "Generation failed")}

        if result.get("status") == "error":
            session["error"] = result.get("message", "Generation failed")
            return {"status": "error", "message": result.get("message", "Generation failed")}

        session["completed"] = True
        session["export_files"] = [result.get("output_path", "")]

        return {
            "status": "success",
            "message": "CAD model generated successfully!",
            "export_files": [result.get("output_path", "")],
            "stl_path": result.get("output_path"),
            "step_path": None,
            "model_name": target_name,
            "commands_executed": result.get("commands_executed", 0),
        }

    # ------------------------------------------------------------------
    # Status / reset
    # ------------------------------------------------------------------
    def get_session_status(self, session_id: str) -> Dict[str, Any]:
        if session_id not in self.sessions:
            return {"status": "not_found"}
        session = self.sessions[session_id]
        return {
            "waiting_for_answer": session["waiting_for_answer"],
            "completed": session["completed"],
            "pending_question": session["pending_question"],
            "model_name": session["model_name"],
            "export_files": session["export_files"],
            "error": session["error"],
        }

    def reset_session(self, session_id: str):
        if session_id in self.sessions:
            session = self.sessions[session_id]
            session["waiting_for_answer"] = False
            session["pending_question"] = None
            session["completed"] = False
            session["requirements"] = {}
            session["missing_fields"] = []
            session["export_files"] = []
            session["error"] = None
            session["model_name"] = None


# Global instance
session_agent_manager: Optional[SessionAgentManager] = None


def get_session_agent_manager(llm_url: str = "http://localhost:8000", model: str = None,
                               model_manager: Any = None, cad_backend_agent: Any = None,
                               output_dir: str = "./generated_models") -> SessionAgentManager:
    global session_agent_manager
    if session_agent_manager is None:
        session_agent_manager = SessionAgentManager(
            llm_url=llm_url, model=model,
            model_manager=model_manager,
            cad_backend_agent=cad_backend_agent,
            output_dir=output_dir,
        )
    return session_agent_manager
