"""
CAD Agent - Phase 4: LangGraph Agent Architecture
Orchestrates the full CAD generation pipeline with validation loops.
"""

from typing import Dict, Any, List, Optional, Literal, Annotated
from dataclasses import dataclass, field, asdict
from enum import Enum
import uuid
from datetime import datetime
import json

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from langgraph.prebuilt import ToolNode
from langgraph.types import Command, interrupt

# Import our components
from cad.controller.freecad_controller import FreeCADController
from cad.controller.command_schema import validate_commands
from geometry_validator import GeometryValidator, ValidationStatus
from llm_manager import ModelManager
from prompt_templates import get_template, format_prompt, get_system_prompt
from question_engine import (
    RequirementSchema, PartType, FieldStatus, QuestionEngine,
    QuestionPrioritizer, create_schema_from_requirements
)
from learning_system import DesignExperienceRecord, ExperienceStore, ExperienceType, RAGPlanner
import requests


# ============================================================
# STATE SCHEMA
# ============================================================

class AgentNode(str, Enum):
    """Node names in the graph."""
    INPUT_ANALYSIS = "input_analysis"
    REQUIREMENT_EXTRACTION = "requirement_extraction"
    COMPLETENESS_CHECK = "completeness_check"
    QUESTION_GENERATION = "question_generation"
    ASK_USER = "ask_user"
    DESIGN_PLAN = "design_plan"
    CAD_PLAN = "cad_plan"
    COMMAND_VALIDATION = "command_validation"
    FREECAD_EXECUTION = "freecad_execution"
    GEOMETRY_VALIDATION = "geometry_validation"
    ERROR_ANALYSIS = "error_analysis"
    REPAIR = "repair"
    EXPORT = "export"
    END = "end"


@dataclass
class AgentState:
    """Complete state for the CAD agent."""
    # Session info
    thread_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    session_id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    # User interaction
    user_input: str = ""
    user_responses: Dict[str, str] = field(default_factory=dict)
    pending_question: Optional[Dict[str, Any]] = None
    
    # Question engine
    question_engine: Optional[Dict[str, Any]] = field(default=None, repr=False)
    
    # Requirement extraction
    raw_requirements: Dict[str, Any] = field(default_factory=dict)
    extracted_requirements: Dict[str, Any] = field(default_factory=dict)
    completeness_score: float = 0.0
    missing_fields: List[str] = field(default_factory=list)
    
    # Design planning
    design_plan: List[Dict[str, Any]] = field(default_factory=list)
    cad_plan: List[Dict[str, Any]] = field(default_factory=list)
    
    # Command generation & validation
    commands: List[Dict[str, Any]] = field(default_factory=list)
    validation_result: Optional[Dict[str, Any]] = None
    validation_passed: bool = False
    
    # FreeCAD execution
    freecad_results: List[Dict[str, Any]] = field(default_factory=list)
    freecad_object_names: List[str] = field(default_factory=list)
    last_object_name: Optional[str] = None
    
    # Geometry validation
    geometry_validation: Optional[Dict[str, Any]] = None
    geometry_passed: bool = False
    
    # Error handling
    error_message: Optional[str] = None
    error_analysis: Optional[Dict[str, Any]] = None
    repair_attempts: int = 0
    max_repair_attempts: int = 3
    
    # Export
    export_files: List[str] = field(default_factory=list)
    similar_experiences: List[Dict[str, Any]] = field(default_factory=list)
    experience_record_id: Optional[str] = None
    
    # Metadata
    current_node: str = ""
    history: List[Dict[str, Any]] = field(default_factory=list)
    retry_count: int = 0
    max_retries: int = 3
    
    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
    
    def add_history(self, node: str, action: str, details: Dict[str, Any] = None):
        node_name = node.value if isinstance(node, Enum) else node
        self.current_node = node_name
        self.history.append({
            "timestamp": datetime.now().isoformat(),
            "node": node_name,
            "action": action,
            "details": details or {}
        })
        self.updated_at = datetime.now().isoformat()


# ============================================================
# LLM CLIENT (wraps our LLM server)
# ============================================================

class LLMClient:
    """Client for communicating with the LLM server.
    
    Supports both HTTP requests to the LLM server and direct calls
    to a ModelManager instance (avoids HTTP deadlock when agent runs
    inside the same server process).
    """
    
    def __init__(self, base_url: str = "http://localhost:8000", model: str = None,
                 model_manager: Any = None):
        self.base_url = base_url
        self.model = model
        self.model_manager = model_manager
        self.session = requests.Session()
        self.session.headers.update({"Content-Type": "application/json"})
    
    def _extract_text(self, result: Dict[str, Any]) -> str:
        """Extract text from model_manager generate result."""
        if "error" in result:
            return ""
        if "choices" in result:
            return result["choices"][0].get("text", "")
        if "content" in result:
            return result["content"]
        return str(result)
    
    def _parse_json_from_text(self, text: str) -> Dict[str, Any]:
        """Extract first JSON object from text."""
        import json
        import re
        text = re.sub(r'```json\s*', '', text)
        text = re.sub(r'```\s*', '', text).strip()
        try:
            start = text.find("{")
            end = text.rfind("}") + 1
            if start >= 0 and end > start:
                return json.loads(text[start:end])
        except (json.JSONDecodeError, ValueError):
            pass
        return {}
    
    def _direct_generate_structured(self, prompt: str, schema: Dict[str, Any],
                                     system_prompt: str = None,
                                     temperature: float = 0.1) -> Dict[str, Any]:
        """Generate structured output using model_manager directly (no GBNF grammar to avoid compatibility issues)."""
        if not self.model_manager:
            return {"error": "No model manager available", "data": None}
        
        from llm_manager import GenerationConfig
        
        full_prompt = prompt
        if system_prompt:
            full_prompt = f"{system_prompt}\n\n{prompt}"
        
        # Add JSON formatting instructions to the prompt
        json_hint = f"\n\nOutput valid JSON only matching this schema: {json.dumps(schema)}\nRespond with raw JSON, no markdown code blocks."
        full_prompt += json_hint
        
        config = GenerationConfig(max_tokens=2048, temperature=temperature)
        result = self.model_manager.generate(full_prompt, config, self.model)
        
        if "error" in result:
            return {"error": result["error"], "data": None}
        
        text = self._extract_text(result)
        parsed = self._parse_json_from_text(text)
        
        if parsed:
            return {"data": parsed}
        return {"error": "Failed to parse JSON from model output", "data": None, "raw": text[:500]}
    
    def _direct_generate_text(self, prompt: str, max_tokens: int = 1024,
                               temperature: float = 0.1) -> Dict[str, Any]:
        """Generate text using model_manager directly."""
        if not self.model_manager:
            return {"error": "No model manager available", "data": None}
        
        from llm_manager import GenerationConfig
        config = GenerationConfig(max_tokens=max_tokens, temperature=temperature)
        result = self.model_manager.generate(prompt, config, self.model)
        
        if "error" in result:
            return {"error": result["error"], "data": None}
        
        text = self._extract_text(result)
        return {"data": text, "raw": result}
    
    def generate_structured(self, prompt: str, schema: Dict[str, Any], 
                           system_prompt: str = None, temperature: float = 0.1) -> Dict[str, Any]:
        """Generate structured output via LLM server or direct model call."""
        # Use direct model manager if available (avoids HTTP deadlock)
        if self.model_manager:
            return self._direct_generate_structured(prompt, schema, system_prompt, temperature)
        
        # Fall back to HTTP
        full_prompt = prompt
        if system_prompt:
            full_prompt = f"{system_prompt}\n\n{prompt}"
        
        payload = {
            "prompt": full_prompt,
            "json_schema": schema,
            "model": self.model,
            "temperature": temperature,
            "max_tokens": 4096
        }
        
        try:
            resp = self.session.post(f"{self.base_url}/generate/structured", json=payload, timeout=120)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"error": str(e), "data": None}
    
    def _clean_result(self, result: Dict[str, Any]) -> Dict[str, Any]:
        """Remove 'error' key when value is None to avoid false error detection."""
        if result.get("error") is None:
            result = {k: v for k, v in result.items() if k != "error"}
        return result
    
    def generate_cad_command(self, prompt: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Generate CAD commands via specialized endpoint or direct call."""
        # Use direct model manager if available
        if self.model_manager:
            result = self._direct_generate_text(prompt, max_tokens=2048, temperature=0.1)
            if result.get("error"):
                return result
            text = result["data"]
            parsed = self._parse_json_from_text(text)
            if parsed:
                return {"data": parsed}
            return {"error": "Failed to parse CAD commands", "data": None}
        
        # Fall back to HTTP
        payload = {
            "prompt": prompt,
            "json_schema": schema,
            "model": self.model,
            "temperature": 0.1
        }
        
        try:
            resp = self.session.post(f"{self.base_url}/cad/command", json=payload, timeout=120)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"error": str(e), "data": None}
    
    def extract_requirements(self, prompt: str, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Extract requirements via specialized endpoint or direct call."""
        # Use direct model manager if available
        if self.model_manager:
            system_prompt = "You are an expert mechanical engineer. Extract structured engineering requirements from user descriptions. Use only values supported by the request; output valid JSON only. Use null for unspecified values."
            result = self._direct_generate_structured(prompt, schema, system_prompt, temperature=0.1)
            if result.get("error"):
                return result
            return {"data": result.get("data", {})}
        
        # Fall back to HTTP
        payload = {
            "prompt": prompt,
            "json_schema": schema,
            "model": self.model,
            "temperature": 0.1
        }
        
        try:
            resp = self.session.post(f"{self.base_url}/cad/requirements", json=payload, timeout=120)
            resp.raise_for_status()
            return resp.json()
        except Exception as e:
            return {"error": str(e), "data": None}


# ============================================================
# AGENT NODES
# ============================================================

class CADAgent:
    """Main CAD Agent orchestrating the full pipeline."""
    
    def __init__(self, llm_url: str = "http://localhost:8000", model: str = None,
                 auto_validate: bool = True,
                 experience_store: Optional[ExperienceStore] = None,
                 model_manager: Any = None):
        self.llm = LLMClient(llm_url, model, model_manager=model_manager)
        self.freecad = FreeCADController("Agent_Document", auto_validate=auto_validate)
        self.validator = GeometryValidator(self.freecad.cad_platform)
        self.experience_store = experience_store or ExperienceStore()
        self.rag_planner = RAGPlanner(self.experience_store)
        self.checkpointer = MemorySaver()
        self.graph = self._build_graph()
    
    def _build_graph(self) -> StateGraph:
        """Build the LangGraph state machine."""
        workflow = StateGraph(AgentState)
        
        # Add all nodes
        workflow.add_node(AgentNode.INPUT_ANALYSIS, self.node_input_analysis)
        workflow.add_node(AgentNode.REQUIREMENT_EXTRACTION, self.node_requirement_extraction)
        workflow.add_node(AgentNode.COMPLETENESS_CHECK, self.node_completeness_check)
        workflow.add_node(AgentNode.QUESTION_GENERATION, self.node_question_generation)
        workflow.add_node(AgentNode.ASK_USER, self.node_ask_user)
        workflow.add_node(AgentNode.DESIGN_PLAN, self.node_design_plan)
        workflow.add_node(AgentNode.CAD_PLAN, self.node_cad_plan)
        workflow.add_node(AgentNode.COMMAND_VALIDATION, self.node_command_validation)
        workflow.add_node(AgentNode.FREECAD_EXECUTION, self.node_freecad_execution)
        workflow.add_node(AgentNode.GEOMETRY_VALIDATION, self.node_geometry_validation)
        workflow.add_node(AgentNode.ERROR_ANALYSIS, self.node_error_analysis)
        workflow.add_node(AgentNode.REPAIR, self.node_repair)
        workflow.add_node(AgentNode.EXPORT, self.node_export)
        
        # Define edges
        workflow.set_entry_point(AgentNode.INPUT_ANALYSIS)
        
        workflow.add_edge(AgentNode.INPUT_ANALYSIS, AgentNode.REQUIREMENT_EXTRACTION)
        workflow.add_edge(AgentNode.REQUIREMENT_EXTRACTION, AgentNode.COMPLETENESS_CHECK)
        
        # Completeness check -> question or design plan
        workflow.add_conditional_edges(
            AgentNode.COMPLETENESS_CHECK,
            self._route_completeness,
            {
                "ask": AgentNode.QUESTION_GENERATION,
                "plan": AgentNode.DESIGN_PLAN
            }
        )
        
        workflow.add_edge(AgentNode.QUESTION_GENERATION, AgentNode.ASK_USER)
        workflow.add_edge(AgentNode.ASK_USER, AgentNode.COMPLETENESS_CHECK)
        
        workflow.add_edge(AgentNode.DESIGN_PLAN, AgentNode.CAD_PLAN)
        workflow.add_edge(AgentNode.CAD_PLAN, AgentNode.COMMAND_VALIDATION)
        
        # Command validation -> FreeCAD or error
        workflow.add_conditional_edges(
            AgentNode.COMMAND_VALIDATION,
            self._route_validation,
            {
                "execute": AgentNode.FREECAD_EXECUTION,
                "error": AgentNode.ERROR_ANALYSIS
            }
        )
        
        workflow.add_edge(AgentNode.FREECAD_EXECUTION, AgentNode.GEOMETRY_VALIDATION)
        
        # Geometry validation -> export or error analysis
        workflow.add_conditional_edges(
            AgentNode.GEOMETRY_VALIDATION,
            self._route_geometry,
            {
                "export": AgentNode.EXPORT,
                "error": AgentNode.ERROR_ANALYSIS
            }
        )
        
        # Error analysis -> repair or end (max retries)
        workflow.add_conditional_edges(
            AgentNode.ERROR_ANALYSIS,
            self._route_error,
            {
                "retry": AgentNode.REPAIR,
                "fail": END
            }
        )
        
        workflow.add_edge(AgentNode.REPAIR, AgentNode.CAD_PLAN)
        workflow.add_edge(AgentNode.EXPORT, END)
        
        return workflow.compile(checkpointer=self.checkpointer)
    
    # ========================================================
    # CONDITIONAL ROUTING FUNCTIONS
    # ========================================================

    def _get_question_engine(self, state: AgentState) -> Optional[QuestionEngine]:
        if isinstance(state.question_engine, QuestionEngine):
            return state.question_engine
        if state.question_engine is not None:
            return QuestionEngine.from_dict(state.question_engine)
        return None
    
    def _route_completeness(self, state: AgentState) -> Literal["ask", "plan"]:
        engine = self._get_question_engine(state)
        if engine:
            return "plan" if engine.is_complete() else "ask"
        if state.completeness_score < 0.7 or state.missing_fields:
            return "ask"
        return "plan"
    
    def _route_validation(self, state: AgentState) -> Literal["execute", "error"]:
        if state.validation_passed:
            return "execute"
        return "error"
    
    def _route_geometry(self, state: AgentState) -> Literal["export", "error"]:
        if state.geometry_passed:
            return "export"
        return "error"
    
    def _route_error(self, state: AgentState) -> Literal["retry", "fail"]:
        if state.repair_attempts < state.max_repair_attempts:
            return "retry"
        return "fail"
    
    # ========================================================
    # NODE IMPLEMENTATIONS
    # ========================================================
    
    def node_input_analysis(self, state: AgentState) -> AgentState:
        """Analyze user input to understand intent."""
        state.current_node = AgentNode.INPUT_ANALYSIS
        state.add_history(AgentNode.INPUT_ANALYSIS, "analyze_input", {"input": state.user_input})
        
        # Simple intent detection - could use LLM for more complex analysis
        intent = "create"  # default
        if any(w in state.user_input.lower() for w in ["modify", "change", "update", "edit"]):
            intent = "modify"
        elif any(w in state.user_input.lower() for w in ["analyze", "check", "validate", "measure"]):
            intent = "analyze"
        
        state.raw_requirements["intent"] = intent
        state.raw_requirements["original_prompt"] = state.user_input
        
        return state
    
    def node_requirement_extraction(self, state: AgentState) -> AgentState:
        """Extract structured requirements from user input and initialize QuestionEngine."""
        state.current_node = AgentNode.REQUIREMENT_EXTRACTION
        state.add_history(AgentNode.REQUIREMENT_EXTRACTION, "extract_requirements")
        
        template = get_template("extract_requirements")
        prompt = format_prompt(template, prompt=state.user_input)
        system = get_system_prompt(template)
        
        result = self.llm.generate_structured(prompt, template.output_schema, system)
        
        if "error" in result:
            state.error_message = f"Requirement extraction failed: {result['error']}"
            return state
        
        state.extracted_requirements = result.get("data", result)
        
        # Initialize QuestionEngine with extracted requirements
        schema = create_schema_from_requirements(state.extracted_requirements)
        state.question_engine = QuestionEngine(schema).to_dict()
        
        return state
    
    def node_completeness_check(self, state: AgentState) -> AgentState:
        """Check if requirements are complete enough to proceed using QuestionEngine."""
        state.current_node = AgentNode.COMPLETENESS_CHECK
        state.add_history(AgentNode.COMPLETENESS_CHECK, "check_completeness")
        
        engine = self._get_question_engine(state)
        if not engine:
            # Fallback to old logic
            req = state.extracted_requirements
            critical_fields = {
                "plate": ["dimensions.width", "dimensions.height", "dimensions.thickness"],
                "bracket": ["dimensions.width", "dimensions.height", "dimensions.thickness"],
                "shaft": ["dimensions.diameter", "dimensions.length"],
                "hole_pattern": ["holes.diameter", "holes.count", "holes.pattern"],
            }
            part_type = req.get("part_type", "plate")
            required = critical_fields.get(part_type, critical_fields["plate"])
            
            missing = []
            for field_path in required:
                parts = field_path.split(".")
                val = req
                for p in parts:
                    if isinstance(val, dict):
                        val = val.get(p)
                    else:
                        val = None
                        break
                if val is None:
                    missing.append(field_path)
            
            state.missing_fields = missing
            state.completeness_score = 1.0 - (len(missing) / len(required)) if required else 1.0
            return state
        
        # Use QuestionEngine for completeness check
        progress = engine.get_progress()
        state.completeness_score = progress["completeness"]
        state.missing_fields = [f.path for f in engine.schema.get_missing_required()]
        state.question_engine = engine.to_dict()
        
        return state
    
    def node_question_generation(self, state: AgentState) -> AgentState:
        """Generate a clarifying question using QuestionEngine."""
        state.current_node = AgentNode.QUESTION_GENERATION
        state.add_history(AgentNode.QUESTION_GENERATION, "generate_question")
        
        engine = self._get_question_engine(state)
        if not engine:
            # Fallback to LLM
            template = get_template("generate_questions")
            prompt = format_prompt(template, requirements_json=json.dumps(state.extracted_requirements))
            system = get_system_prompt(template)
            
            result = self.llm.generate_structured(prompt, template.output_schema, system)
            
            if "error" in result:
                state.pending_question = {
                    "question": f"Please specify: {', '.join(state.missing_fields)}",
                    "field": state.missing_fields[0] if state.missing_fields else "unknown",
                    "impact": "high",
                    "reason": "Required for design",
                    "suggested_options": []
                }
            else:
                state.pending_question = result.get("data", result)
            return state
        
        # Use QuestionEngine for prioritized question
        question = engine.get_next_question()
        state.question_engine = engine.to_dict()
        if question:
            state.pending_question = question
            state.missing_fields = [question["field"]]
        else:
            state.pending_question = None
            state.missing_fields = []
        
        return state
    
    def node_ask_user(self, state: AgentState) -> AgentState:
        """Pause for a user answer and apply it to the active requirements."""
        state.current_node = AgentNode.ASK_USER
        state.add_history(AgentNode.ASK_USER, "ask_user", {"question": state.pending_question})

        answer = interrupt({"question": state.pending_question})
        question = state.pending_question or {}
        field_path = question.get("field")
        engine = self._get_question_engine(state)
        if not field_path or not engine:
            return state

        value = answer
        if isinstance(answer, str):
            try:
                value = json.loads(answer)
            except json.JSONDecodeError:
                pass

        if not engine.answer_question(field_path, value):
            state.error_message = f"Unknown requirement field: {field_path}"
            return state

        state.question_engine = engine.to_dict()
        state.user_responses[field_path] = value
        requirement = state.extracted_requirements
        path_parts = field_path.split(".")
        for path_part in path_parts[:-1]:
            child = requirement.get(path_part)
            if not isinstance(child, dict):
                child = {}
                requirement[path_part] = child
            requirement = child
        requirement[path_parts[-1]] = value
        state.pending_question = None
        return state
    
    def node_design_plan(self, state: AgentState) -> AgentState:
        """Create high-level design plan from requirements."""
        state.current_node = AgentNode.DESIGN_PLAN
        state.add_history(AgentNode.DESIGN_PLAN, "create_design_plan")
        
        template = get_template("plan_cad_sequence")
        prompt = format_prompt(template, requirements_json=json.dumps(state.extracted_requirements))
        part_type = state.extracted_requirements.get("part_type")
        state.similar_experiences = self.experience_store.find_similar(
            state.extracted_requirements,
            part_type=part_type,
            limit=3,
        )
        prompt = self.rag_planner.enhance_planning_prompt(
            prompt,
            state.extracted_requirements,
            part_type=part_type,
            max_examples=3,
            retrieved_examples=state.similar_experiences,
        )
        state.add_history(
            AgentNode.DESIGN_PLAN,
            "retrieve_similar_experiences",
            {"count": len(state.similar_experiences)},
        )
        system = get_system_prompt(template)
        
        result = self.llm.generate_structured(prompt, template.output_schema, system)
        
        if "error" in result:
            state.error_message = f"Design plan failed: {result['error']}"
            return state
        
        state.design_plan = result.get("data", {}).get("plan", [])
        return state
    
    def node_cad_plan(self, state: AgentState) -> AgentState:
        """Generate FreeCAD command sequence from design plan."""
        state.current_node = AgentNode.CAD_PLAN
        state.add_history(AgentNode.CAD_PLAN, "generate_cad_plan")
        
        template = get_template("generate_commands")
        prompt = format_prompt(template, plan_json=json.dumps(state.design_plan))
        system = get_system_prompt(template)
        
        # Get command schema for validation
        from cad.controller.command_schema import get_schema
        command_schema = get_schema()["schema"]
        
        result = self.llm.generate_cad_command(prompt, {"type": "object", "properties": {"commands": {"type": "array"}}, "required": ["commands"]})
        
        if "error" in result:
            state.error_message = f"Command generation failed: {result['error']}"
            return state
        
        commands_data = result.get("data", {})
        state.commands = commands_data.get("commands", [])
        
        return state
    
    def node_command_validation(self, state: AgentState) -> AgentState:
        """Validate generated commands against schema."""
        state.current_node = AgentNode.COMMAND_VALIDATION
        state.add_history(AgentNode.COMMAND_VALIDATION, "validate_commands")
        
        val_result = validate_commands(state.commands)
        state.validation_result = val_result
        state.validation_passed = val_result.get("valid", False)
        
        if not state.validation_passed:
            state.error_message = f"Command validation failed: {val_result}"
        
        return state
    
    def node_freecad_execution(self, state: AgentState) -> AgentState:
        """Execute validated commands in FreeCAD."""
        state.current_node = AgentNode.FREECAD_EXECUTION
        state.add_history(AgentNode.FREECAD_EXECUTION, "execute_freecad", {"command_count": len(state.commands)})
        
        if not state.commands:
            state.error_message = "No commands to execute"
            return state
        
        # Execute commands
        result = self.freecad.execute_commands(state.commands)
        state.freecad_results = result.get("results", [])
        
        # Track created object names
        for cmd, res in zip(state.commands, state.freecad_results):
            if res.get("status") == "success" and "feature_name" in res:
                state.freecad_object_names.append(res["feature_name"])
                state.last_object_name = res["feature_name"]
            elif res.get("status") == "success" and "sketch_name" in res:
                state.freecad_object_names.append(res["sketch_name"])
                state.last_object_name = res["sketch_name"]
        
        overall_success = result.get("status") == "success"
        if not overall_success:
            state.error_message = "FreeCAD execution failed"
        
        return state
    
    def node_geometry_validation(self, state: AgentState) -> AgentState:
        """Run geometry validation on created objects."""
        state.current_node = AgentNode.GEOMETRY_VALIDATION
        state.add_history(AgentNode.GEOMETRY_VALIDATION, "validate_geometry", 
                         {"objects": state.freecad_object_names})
        
        if not state.last_object_name:
            state.geometry_passed = False
            state.error_message = "No objects to validate"
            return state
        
        # Run validation on the main object
        requirements = state.extracted_requirements.get("tolerances", {})
        report = self.validator.validate_after_operation(
            state.last_object_name, 
            "cad_generation",
            requirements
        )
        
        state.geometry_validation = report.to_dict()
        state.geometry_passed = report.passed()
        
        if not state.geometry_passed:
            state.error_message = f"Geometry validation failed: {report.summary()}"
        
        return state
    
    def node_error_analysis(self, state: AgentState) -> AgentState:
        """Analyze error and determine repair strategy."""
        state.current_node = AgentNode.ERROR_ANALYSIS
        state.add_history(AgentNode.ERROR_ANALYSIS, "analyze_error", {"error": state.error_message})
        
        template = get_template("correct_error")
        
        # Prepare context for error correction
        failed_cmd = state.commands[0] if state.commands else {}
        doc_state = {
            "objects": state.freecad_object_names,
            "last_operation": state.freecad_results[-1] if state.freecad_results else None
        }
        
        prompt = format_prompt(template, 
            command_json=json.dumps(failed_cmd),
            error_message=state.error_message or "Unknown error",
            doc_state=json.dumps(doc_state)
        )
        system = get_system_prompt(template)
        
        result = self.llm.generate_structured(prompt, template.output_schema, system)
        
        if "error" in result:
            state.error_analysis = {"analysis": "Failed to analyze error", "root_cause": "unknown"}
        else:
            state.error_analysis = result.get("data", result)
        
        return state
    
    def node_repair(self, state: AgentState) -> AgentState:
        """Apply repair commands and retry."""
        state.current_node = AgentNode.REPAIR
        state.repair_attempts += 1
        state.add_history(AgentNode.REPAIR, "apply_repair", {"attempt": state.repair_attempts})
        
        if not state.error_analysis:
            state.error_message = "No error analysis available for repair"
            return state
        
        # Get corrected commands from error analysis
        corrected = state.error_analysis.get("corrected_commands", [])
        if corrected:
            state.commands = corrected
        
        return state
    
    def node_export(self, state: AgentState) -> AgentState:
        """Export the final model to STEP/STL/FCStd."""
        state.current_node = AgentNode.EXPORT
        state.add_history(AgentNode.EXPORT, "export_model")
        
        if not state.last_object_name:
            state.error_message = "No model to export"
            return state
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        base_name = f"part_{state.session_id}_{timestamp}"
        
        exports = [
            {"format": "step", "file_path": f"{base_name}.step", "object_name": state.last_object_name},
            {"format": "stl", "file_path": f"{base_name}.stl", "object_name": state.last_object_name},
            {"format": "fcstd", "file_path": f"{base_name}.FCStd"}
        ]
        
        result = self.freecad.export_ctrl.batch_export(exports)
        
        for r in result.get("results", []):
            if r.get("status") == "success":
                state.export_files.append(r.get("file_path", ""))

        if state.geometry_passed and result.get("status") == "success":
            file_paths = {
                item.get("format", "").lower(): item.get("file_path", "")
                for item in result.get("results", [])
                if item.get("status") == "success" and item.get("file_path")
            }
            strategy = [
                str(step.get("operation") or step.get("description") or step.get("step"))
                for step in state.design_plan
            ]
            record = DesignExperienceRecord(
                problem=state.user_input,
                requirements=state.extracted_requirements,
                strategy=strategy,
                cad_commands=state.commands,
                file_paths=file_paths,
                validation={
                    "overall_status": "pass",
                    "command_validation": state.validation_result,
                },
                geometry_validation=state.geometry_validation or {},
                experience_type=ExperienceType.SUCCESS,
                retry_count=state.repair_attempts,
                part_type=state.extracted_requirements.get("part_type", "custom"),
            )
            try:
                state.experience_record_id = self.experience_store.store(record)
                state.add_history(
                    AgentNode.EXPORT,
                    "store_design_experience",
                    {"experience_id": state.experience_record_id},
                )
            except Exception as exc:
                state.add_history(
                    AgentNode.EXPORT,
                    "store_design_experience_failed",
                    {"error": str(exc)},
                )
        
        return state

    def record_user_feedback(self, experience_id: str, rating: int, feedback: str = "") -> bool:
        """Attach user feedback to a previously stored design experience."""
        if not 1 <= rating <= 5:
            raise ValueError("rating must be between 1 and 5")
        return self.experience_store.add_feedback(experience_id, rating, feedback)
    
    # ========================================================
    # PUBLIC API
    # ========================================================

    def _as_agent_state(self, state: Any) -> AgentState:
        if isinstance(state, dict):
            fields = AgentState.__dataclass_fields__
            return AgentState(**{key: value for key, value in state.items() if key in fields})
        return state
    
    def run(self, user_input: str, thread_id: str = None) -> AgentState:
        """Run the agent on a user input."""
        runtime_thread_id = thread_id or str(uuid.uuid4())[:8]
        initial_state = AgentState(
            user_input=user_input,
            thread_id=runtime_thread_id,
            session_id=runtime_thread_id,
        )

        config = {"configurable": {"thread_id": initial_state.thread_id}}
        final_state = self.graph.invoke(initial_state, config)
        return self._as_agent_state(final_state)
    
    def resume(self, thread_id: str, user_response: str) -> AgentState:
        """Resume agent with user's answer to a question."""
        config = {"configurable": {"thread_id": thread_id}}
        state = self.graph.get_state(config)

        if not state or not state.values.get("pending_question"):
            raise ValueError(f"No state found for thread {thread_id}")

        resumed_state = self.graph.invoke(Command(resume=user_response), config)
        return self._as_agent_state(resumed_state)


def create_agent(llm_url: str = "http://localhost:8000", model: str = None) -> CADAgent:
    """Factory function to create a CAD agent."""
    return CADAgent(llm_url=llm_url, model=model)


if __name__ == "__main__":
    # Demo: show graph structure
    agent = create_agent()
    
    print("CAD Agent Graph Nodes:")
    for node in agent.graph.nodes:
        print(f"  - {node}")
    
    print("\nGraph edges:")
    for edge in agent.graph.edges:
        print(f"  {edge[0]} -> {edge[1]}")