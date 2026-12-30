"""
FastAPI Inference Server - Phase 3: Local LLM Infrastructure
Provides REST API for local LLM inference with structured output.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional, Union
from pathlib import Path
import os
import json
import re
from datetime import datetime
import uvicorn
import asyncio
from contextlib import asynccontextmanager

from llm_manager import (
    ModelManager, ModelConfig, GenerationConfig, ModelBackend,
    RECOMMENDED_MODELS, download_model, QWEN_CAD_SYSTEM_PROMPT
)
from cad_backend_agent import CADBackendAgent
from cad.controller.command_schema import validate_commands
from prompt_templates import QWEN_CAD_COMMAND_GBNF
from cad_session_agent import get_session_agent_manager

# CAD-domain filter (Stage: runs before parameter extraction)
from cad_filter import CadFilterService

# Engineering parameter extraction (Stage: runs after CAD filter ACCEPT)
from parameter_extraction import ParameterExtractor

# Structured JSON generation (Stage: runs after parameter extraction)
from structured_json import JSONGenerator, generate_standard_json
from missing_parameter_detection import detect_missing_parameters, DetectionStatus

# Parameter validation (Stage: runs after structured JSON generation)
from parameter_validation import ParameterValidator, validate_component_json


# Global model manager
model_manager: Optional[ModelManager] = None
cad_backend_agent: Optional[CADBackendAgent] = None
session_agent_manager: Optional[Any] = None
cad_filter_service: Optional[CadFilterService] = None
parameter_extractor: Optional[ParameterExtractor] = None
structured_json_generator: Optional[JSONGenerator] = None
parameter_validator: Optional[ParameterValidator] = None
MODELS_DIR = Path(os.environ.get("GENCAD_MODEL_DIR", "./models")).resolve()
OUTPUT_DIR = Path(os.environ.get("GENCAD_OUTPUT_DIR", "./generated_models")).resolve()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global model_manager, cad_backend_agent, session_agent_manager, cad_filter_service
    model_manager = ModelManager(str(MODELS_DIR))
    cad_backend_agent = CADBackendAgent(output_dir=str(OUTPUT_DIR))
    session_agent_manager = get_session_agent_manager(
        llm_url="http://localhost:8000",
        model=model_manager.active_model,
        model_manager=model_manager,
        cad_backend_agent=cad_backend_agent,
        output_dir=str(OUTPUT_DIR),
    )
    # Initialize CAD filter service with the model manager for semantic classification
    cad_filter_service = CadFilterService(model_manager=model_manager)
    # Initialize parameter extraction service
    parameter_extractor = ParameterExtractor(model_manager=model_manager)
    # Initialize structured JSON generation service
    structured_json_generator = JSONGenerator()
    # Initialize parameter validation service
    parameter_validator = ParameterValidator()

    candidate_models = list(model_manager.models_dir.glob("*.gguf"))
    priority_names = [
        "qwen", "phi", "llama", "mistral", "deepseek", "starcoder", "gemma"
    ]

    def model_rank(path: str) -> tuple[int, str]:
        name = Path(path).stem.lower()
        for index, token in enumerate(priority_names):
            if token in name:
                return (index, name)
        return (len(priority_names), name)

    # Try to auto-register Qwen first (preferred for CAD)
    qwen_config = model_manager.register_qwen_model(str(MODELS_DIR))
    if qwen_config is not None:
        model_manager.active_model = qwen_config.name
        # Pre-warm: load Qwen into memory so first request is fast
        try:
            print("[INFO] Pre-warming Qwen model (loading into VRAM)...")
            model_manager.generate(
                "Hello",
                GenerationConfig(max_tokens=5, temperature=0.1),
            )
            print("[INFO] Qwen model pre-warmed and ready.")
        except Exception as e:
            print(f"[WARNING] Qwen pre-warm failed: {e}")
    else:
        # Fall back to priority-sorted model
        preferred = None
        if candidate_models:
            preferred = sorted(candidate_models, key=lambda p: model_rank(str(p)))[0]

        if preferred is not None:
            default_model = preferred.stem
            default_path = str(preferred.resolve())
            model_manager.register_model(default_model, default_path)
            model_manager.active_model = default_model

    yield
    if model_manager:
        model_manager.stop_server()


app = FastAPI(
    title="Local LLM Inference API",
    description="Local LLM server for engineering CAD applications",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Request/Response models
class GenerateRequest(BaseModel):
    prompt: str
    model: Optional[str] = None
    max_tokens: int = 2048
    temperature: float = 0.1
    top_p: float = 0.95
    stop: List[str] = []
    stream: bool = False
    grammar: Optional[str] = None


class StructuredGenerateRequest(BaseModel):
    prompt: str
    json_schema: Dict[str, Any]
    model: Optional[str] = None
    max_tokens: int = 2048
    temperature: float = 0.1
    top_p: float = 0.95
    stop: List[str] = []


class ModelLoadRequest(BaseModel):
    name: str
    model_path: str
    n_ctx: int = 4096
    n_gpu_layers: int = -1
    n_threads: int = 4
    host: str = "127.0.0.1"
    port: int = 8080


class GenerateResponse(BaseModel):
    text: str
    model: str
    usage: Dict[str, int] = {}
    finish_reason: str = "stop"


class StructuredGenerateResponse(BaseModel):
    data: Dict[str, Any]
    model: str
    raw_response: str = ""


class ModelInfo(BaseModel):
    name: str
    path: str
    size_mb: float
    loaded: bool = False
    active: bool = False


class CADTaskRequest(BaseModel):
    prompt: str
    name: Optional[str] = None
    extracted_parameters: Optional[Any] = None
    standard_json: Optional[Any] = None


# API Endpoints
@app.get("/health")
async def health():
    return {"status": "healthy", "service": "local-llm-api", "cad_backend": "freecadcmd"}


@app.post("/cad/task")
async def execute_cad_task(request: CADTaskRequest):
    """Run a CAD task using the local FreeCAD command-line backend."""
    if not request.prompt or not request.prompt.strip():
        raise HTTPException(400, "Prompt is required.")
    if cad_backend_agent is None:
        raise HTTPException(500, "CAD backend agent not initialized.")

    # --- CAD-domain filter: runs before parameter extraction ---
    if cad_filter_service is not None:
        session_id = getattr(request, "session_id", None) or "default"
        filter_result = cad_filter_service.classify(
            user_input=request.prompt,
            session_id=session_id,
        )
        if not filter_result.should_forward:
            raise HTTPException(
                403,
                {
                    "error": "domain_filtered",
                    "message": filter_result.response_message,
                    "classification": str(filter_result.decision.classification),
                    "decision": str(filter_result.decision.decision),
                    "confidence": filter_result.decision.confidence,
                },
            )
    # --- end CAD filter ---

    # --- Engineering parameter extraction: runs after CAD filter ACCEPT ---
    if parameter_extractor is not None:
        session_id = getattr(request, "session_id", None) or "default"
        extraction_result = parameter_extractor.extract(
            user_input=request.prompt,
            session_id=session_id,
        )
        if not extraction_result.success:
            raise HTTPException(
                422,
                {
                    "error": "extraction_failed",
                    "message": extraction_result.error.message if extraction_result.error else "Parameter extraction failed.",
                    "error_type": extraction_result.error.error_type if extraction_result.error else "unknown",
                    "recoverable": extraction_result.error.recoverable if extraction_result.error else False,
                },
            )
        request.extracted_parameters = extraction_result.parameters
    # --- end parameter extraction ---

    # --- Missing parameter detection: check CAD readiness ---
    # Use deterministic detection to identify missing parameters
    # and determine if the design is CAD-ready without LLM calls
    from missing_parameter_detection.schemas import DetectionInput

    extracted_params = getattr(request, "extracted_parameters", {}) or {}
    component_type = getattr(request, "component_type", None) or getattr(request, "name", None)

    # Build detection input from extracted parameters
    detection_input = DetectionInput(
        component_type=component_type,
        parameters=extracted_params,
    ) if component_type and extracted_params else None

    if detection_input is not None:
        detection_result = detect_missing_parameters(detection_input)
        request.detection_result = detection_result

        # If detection requires clarification, add questions to the response
        if detection_result.detection_status == DetectionStatus.REQUIRES_CLARIFICATION:
            request.clarification_questions = detection_result.clarification_questions
    # --- end missing parameter detection ---

    # --- Structured JSON generation: runs after parameter extraction ---
    if structured_json_generator is not None and request.extracted_parameters is not None:
        session_id = getattr(request, "session_id", None) or "default"
        json_result = generate_standard_json(
            extracted_parameters=request.extracted_parameters,
            session_id=session_id,
        )
        if not json_result.success:
            raise HTTPException(
                422,
                {
                    "error": "json_generation_failed",
                    "message": json_result.error.message if json_result.error else "JSON generation failed.",
                    "error_type": json_result.error.error_type if json_result.error else "unknown",
                    "recoverable": json_result.error.recoverable if json_result.error else False,
                },
            )
        request.standard_json = json_result.json
    # --- end structured JSON generation ---

    # --- Parameter validation: runs after structured JSON generation ---
    if parameter_validator is not None and request.standard_json is not None:
        validation_result = validate_component_json(request.standard_json)
        if not validation_result.cad_readiness == "READY":
            raise HTTPException(
                422,
                {
                    "error": "validation_failed",
                    "message": validation_result.validation_summary,
                    "validation_status": str(validation_result.validation_status),
                    "cad_readiness": str(validation_result.cad_readiness),
                    "errors": [
                        {
                            "error_code": str(e.error_code),
                            "parameter": e.parameter,
                            "message": e.message,
                            "suggested_action": e.suggested_action,
                        }
                        for e in validation_result.errors
                    ],
                    "warnings": [
                        {
                            "warning_code": w.warning_code,
                            "parameter": w.parameter,
                            "message": w.message,
                            "suggested_action": w.suggested_action,
                        }
                        for w in validation_result.warnings
                    ],
                    "missing_parameters": validation_result.missing_parameters,
                    "failed_constraints": validation_result.failed_constraints,
                },
            )
        request.validation_result = validation_result
    # --- end parameter validation ---

    requirements = None
    if model_manager.active_model:
        requirement_schema = {
            "type": "object",
            "properties": {
                "part_type": {"type": "string"},
                "dimensions": {"type": "object"},
                "holes": {"type": "object"},
                "features": {"type": "object"},
                "material": {"type": "string"},
                "tolerances": {"type": "object"},
            },
        }
        requirement_prompt = (
            "Extract CAD requirements from this request. "
            "Use only values supported by the request; output valid JSON only.\n\n"
            f"Request: {request.prompt}"
        )
        extracted = model_manager.generate_structured(
            requirement_prompt,
            requirement_schema,
            GenerationConfig(max_tokens=800, temperature=0.1),
        )
        if "error" not in extracted:
            requirements = extracted

    result = cad_backend_agent.execute(request.prompt, request.name, requirements)
    if result.get("status") == "error":
        raise HTTPException(500, result)

    return result


class CADGenerateRequest(BaseModel):
    prompt: str
    name: Optional[str] = None
    export_format: Optional[str] = "stl"  # stl, step, fcstd
    max_repair_attempts: Optional[int] = 3
    extracted_parameters: Optional[Any] = None
    standard_json: Optional[Any] = None


def _strip_markdown(text: str) -> str:
    """Remove markdown code block fences from text."""
    import re
    # Remove ```json ... ``` or ``` ... ``` fences
    text = re.sub(r'```json\s*', '', text)
    text = re.sub(r'```\s*', '', text)
    return text.strip()


def _convert_qwen_format(commands_raw: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Convert Qwen's output format to the expected {operation, parameters} format.
    
    Qwen may output: [{"create_document": {"name": "X"}}, ...]
    Expected:          [{"operation": "create_document", "parameters": {"name": "X"}}, ...]
    """
    converted = []
    for cmd in commands_raw:
        if isinstance(cmd, dict):
            if "operation" in cmd and "parameters" in cmd:
                converted.append(cmd)
            elif len(cmd) == 1:
                # Qwen format: {"operation_name": {"param": value}}
                op_name, op_params = next(iter(cmd.items()))
                converted.append({
                    "operation": op_name,
                    "parameters": op_params if isinstance(op_params, dict) else {}
                })
    return converted


def _extract_json_from_text(text: str) -> Dict[str, Any]:
    """Extract the first valid JSON object or array from text output."""
    text = _strip_markdown(text)
    try:
        # Try array first [...]
        arr_start = text.find("[")
        arr_end = text.rfind("]") + 1
        if arr_start >= 0 and arr_end > arr_start:
            json_str = text[arr_start:arr_end]
            data = json.loads(json_str)
            if isinstance(data, list):
                return {"commands": _convert_qwen_format(data)}
            return data
    except (json.JSONDecodeError, ValueError):
        pass
    
    try:
        # Fall back to object {...}
        obj_start = text.find("{")
        obj_end = text.rfind("}") + 1
        if obj_start >= 0 and obj_end > obj_start:
            json_str = text[obj_start:obj_end]
            data = json.loads(json_str)
            if isinstance(data, dict):
                return data
            if isinstance(data, list):
                return {"commands": _convert_qwen_format(data)}
    except (json.JSONDecodeError, ValueError):
        pass
    
    return {}


@app.post("/cad/generate")
async def generate_cad_with_llm(request: CADGenerateRequest):
    """
    Full LLM-driven CAD generation pipeline:
    1. Qwen extracts requirements from natural language
    2. Qwen generates FreeCAD command JSON
    3. Commands are validated against the CAD schema
    4. FreeCAD script is built and executed via FreeCADCmd
    5. Model is exported to the requested format
    """
    if not request.prompt or not request.prompt.strip():
        raise HTTPException(400, "Prompt is required.")
    if cad_backend_agent is None:
        raise HTTPException(500, "CAD backend agent not initialized.")
    if not model_manager.active_model:
        raise HTTPException(400, "No active model. Load Qwen first.")

    # --- CAD-domain filter: runs before parameter extraction ---
    if cad_filter_service is not None:
        session_id = getattr(request, "session_id", None) or "default"
        filter_result = cad_filter_service.classify(
            user_input=request.prompt,
            session_id=session_id,
        )
        if not filter_result.should_forward:
            raise HTTPException(
                403,
                {
                    "error": "domain_filtered",
                    "message": filter_result.response_message,
                    "classification": str(filter_result.decision.classification),
                    "decision": str(filter_result.decision.decision),
                    "confidence": filter_result.decision.confidence,
                },
            )
    # --- end CAD filter ---

    # --- Engineering parameter extraction: runs after CAD filter ACCEPT ---
    if parameter_extractor is not None:
        session_id = getattr(request, "session_id", None) or "default"
        extraction_result = parameter_extractor.extract(
            user_input=request.prompt,
            session_id=session_id,
        )
        if not extraction_result.success:
            raise HTTPException(
                422,
                {
                    "error": "extraction_failed",
                    "message": extraction_result.error.message if extraction_result.error else "Parameter extraction failed.",
                    "error_type": extraction_result.error.error_type if extraction_result.error else "unknown",
                    "recoverable": extraction_result.error.recoverable if extraction_result.error else False,
                },
            )
        # Attach extracted parameters to request for downstream use
        request.extracted_parameters = extraction_result.parameters
    # --- end parameter extraction ---

    # --- Missing parameter detection: check CAD readiness ---
    # Use deterministic detection to identify missing parameters
    # and determine if the design is CAD-ready without LLM calls
    from missing_parameter_detection.schemas import DetectionInput

    extracted_params = getattr(request, "extracted_parameters", {}) or {}
    component_type = getattr(request, "component_type", None) or getattr(request, "name", None)

    # Build detection input from extracted parameters
    detection_input = DetectionInput(
        component_type=component_type,
        parameters=extracted_params,
    ) if component_type and extracted_params else None

    if detection_input is not None:
        detection_result = detect_missing_parameters(detection_input)
        request.detection_result = detection_result

        # If detection requires clarification, add questions to the response
        if detection_result.detection_status == DetectionStatus.REQUIRES_CLARIFICATION:
            request.clarification_questions = detection_result.clarification_questions
    # --- end missing parameter detection ---

    # --- Structured JSON generation: runs after parameter extraction ---
    if structured_json_generator is not None and request.extracted_parameters is not None:
        session_id = getattr(request, "session_id", None) or "default"
        json_result = generate_standard_json(
            extracted_parameters=request.extracted_parameters,
            session_id=session_id,
        )
        if not json_result.success:
            raise HTTPException(
                422,
                {
                    "error": "json_generation_failed",
                    "message": json_result.error.message if json_result.error else "JSON generation failed.",
                    "error_type": json_result.error.error_type if json_result.error else "unknown",
                    "recoverable": json_result.error.recoverable if json_result.error else False,
                },
            )
        # Attach standardised JSON to request for downstream use
        request.standard_json = json_result.json
    # --- end structured JSON generation ---

    # --- Parameter validation: runs after structured JSON generation ---
    if parameter_validator is not None and request.standard_json is not None:
        validation_result = validate_component_json(request.standard_json)
        if not validation_result.cad_readiness == "READY":
            raise HTTPException(
                422,
                {
                    "error": "validation_failed",
                    "message": validation_result.validation_summary,
                    "validation_status": str(validation_result.validation_status),
                    "cad_readiness": str(validation_result.cad_readiness),
                    "errors": [
                        {
                            "error_code": str(e.error_code),
                            "parameter": e.parameter,
                            "message": e.message,
                            "suggested_action": e.suggested_action,
                        }
                        for e in validation_result.errors
                    ],
                    "warnings": [
                        {
                            "warning_code": w.warning_code,
                            "parameter": w.parameter,
                            "message": w.message,
                            "suggested_action": w.suggested_action,
                        }
                        for w in validation_result.warnings
                    ],
                    "missing_parameters": validation_result.missing_parameters,
                    "failed_constraints": validation_result.failed_constraints,
                },
            )
        # Attach validation result to request for downstream use
        request.validation_result = validation_result
    # --- end parameter validation ---

    target_name = cad_backend_agent._slugify(request.name or request.prompt[:40] or "cad_part")

    # Step 1: Extract requirements using Qwen (direct generate + JSON parse)
    requirement_prompt = (
        "Extract CAD requirements from this request. "
        "Use only values supported by the request; output valid JSON only.\n\n"
        f"Request: {request.prompt}\n\n"
        'Output format: {"part_type": "plate|bracket|shaft|hole_pattern|custom", "dimensions": {"width": float, "height": float, "thickness": float, "diameter": float, "length": float}, "holes": {"diameter": float, "count": int, "positions": [[x,y,z]]}, "features": {"fillet_radius": float, "chamfer_distance": float}}'
    )
    req_result = model_manager.generate(
        requirement_prompt,
        GenerationConfig(max_tokens=500, temperature=0.1),
    )
    requirements = {}
    if "error" not in req_result:
        req_text = ""
        if "choices" in req_result:
            req_text = req_result["choices"][0].get("text", "")
        elif "content" in req_result:
            req_text = req_result["content"]
        requirements = _extract_json_from_text(req_text)

    # Step 2: Generate CAD commands using Qwen (behavior-routed prompt)
    route = model_manager.classify_route(request.prompt)
    cad_prompt = model_manager.build_behavioral_prompt(request.prompt, route=route)

    gen_cfg = model_manager.get_generation_config()
    gen_cfg.max_tokens = max(gen_cfg.max_tokens, request.max_tokens or 1024)

    cmd_result = model_manager.generate(
        cad_prompt,
        gen_cfg,
    )

    if "error" in cmd_result:
        raise HTTPException(500, {"error": "LLM command generation failed", "detail": cmd_result["error"]})

    cmd_text = ""
    if "choices" in cmd_result:
        cmd_text = cmd_result["choices"][0].get("text", "")
    elif "content" in cmd_result:
        cmd_text = cmd_result["content"]

    generated = _extract_json_from_text(cmd_text)
    commands = generated.get("commands", [])
    if not commands:
        raise HTTPException(500, {"error": "LLM returned no commands", "raw": cmd_text[:500]})

    # Step 3: Validate commands
    validation = validate_commands(commands)
    if not validation.get("valid"):
        invalid = [r for r in validation["results"] if not r.get("valid")]
        raise HTTPException(500, {
            "error": "Invalid CAD commands from LLM",
            "invalid_commands": invalid[:5],
        })

    # Step 4: Build FreeCAD script from LLM commands and execute
    result = cad_backend_agent.execute_llm_commands(
        commands=commands,
        model_name=target_name,
        requirements=requirements,
        export_format=request.export_format,
    )

    if result.get("status") == "error":
        raise HTTPException(500, result)

    return result


# ============================================================================
# Multi-turn Requirement Analysis Endpoints
# ============================================================================

class CADAnalyzeRequest(BaseModel):
    prompt: str
    session_id: Optional[str] = None


class CADRespondRequest(BaseModel):
    session_id: str
    answer: str


@app.post("/cad/analyze")
async def analyze_cad_requirements(request: CADAnalyzeRequest):
    """
    Analyze a CAD request and either:
    - Return clarification questions if information is incomplete
    - Proceed to generate the model if information is complete
    
    Supports multi-turn conversation via session_id.
    """
    if session_agent_manager is None:
        raise HTTPException(500, "Session agent manager not initialized.")
    
    session_id = request.session_id or f"session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    
    # Run sync agent in thread pool to avoid blocking the event loop
    import asyncio
    result = await asyncio.to_thread(session_agent_manager.analyze, session_id, request.prompt)
    
    if result.get("status") == "error":
        raise HTTPException(500, result)
    
    # Add session_id to response so frontend can track it
    result["session_id"] = session_id
    return result


@app.post("/cad/respond")
async def respond_to_question(request: CADRespondRequest):
    """
    Accept user's answer to a clarification question and continue analysis.
    """
    if session_agent_manager is None:
        raise HTTPException(500, "Session agent manager not initialized.")
    
    # Run sync agent in thread pool to avoid blocking the event loop
    import asyncio
    result = await asyncio.to_thread(session_agent_manager.respond, request.session_id, request.answer)
    
    if result.get("status") == "error":
        raise HTTPException(500, result)
    
    result["session_id"] = request.session_id
    return result


@app.get("/cad/session/{session_id}/status")
async def get_session_status(session_id: str):
    """Get the current status of a CAD analysis session."""
    if session_agent_manager is None:
        raise HTTPException(500, "Session agent manager not initialized.")
    
    return session_agent_manager.get_session_status(session_id)


@app.get("/models", response_model=List[ModelInfo])
async def list_models():
    """List all available models."""
    models = model_manager.list_available_models()
    result = []
    for m in models:
        loaded = m["name"] in model_manager.loaded_models
        active = model_manager.active_model == m["name"]
        result.append(ModelInfo(
            name=m["name"],
            path=m["path"],
            size_mb=m["size_mb"],
            loaded=loaded,
            active=active
        ))
    return result


@app.get("/models/recommended")
async def get_recommended_models():
    """Get list of recommended models for engineering."""
    return RECOMMENDED_MODELS


@app.post("/models/load")
async def load_model(request: ModelLoadRequest):
    """Register and optionally start a model."""
    config = model_manager.register_model(
        name=request.name,
        model_path=request.model_path,
        n_ctx=request.n_ctx,
        n_gpu_layers=request.n_gpu_layers,
        n_threads=request.n_threads,
        host=request.host,
        port=request.port,
        backend=ModelBackend.LLAMA_CPP_SERVER
    )
    
    # Start server
    success = model_manager.start_server(request.name)
    
    return {
        "status": "success" if success else "failed",
        "model": request.name,
        "server_started": success,
        "endpoint": f"http://{request.host}:{request.port}"
    }


@app.post("/models/{model_name}/start")
async def start_model(model_name: str):
    """Start llama-server for a registered model."""
    if model_name not in model_manager.loaded_models:
        raise HTTPException(404, f"Model not registered: {model_name}")
    
    success = model_manager.start_server(model_name)
    return {"status": "success" if success else "failed", "model": model_name}


@app.post("/models/{model_name}/stop")
async def stop_model(model_name: str):
    """Stop the model server."""
    model_manager.stop_server()
    return {"status": "stopped", "model": model_name}


@app.post("/models/download")
async def download_model_endpoint(background_tasks: BackgroundTasks, model_name: str):
    """Download a recommended model."""
    if model_name not in RECOMMENDED_MODELS:
        raise HTTPException(404, f"Unknown model: {model_name}")
    
    def do_download():
        try:
            download_model(model_name, str(MODELS_DIR))
        except Exception as e:
            print(f"Download failed: {e}")
    
    background_tasks.add_task(do_download)
    return {"status": "downloading", "model": model_name}


@app.post("/generate", response_model=GenerateResponse)
async def generate(request: GenerateRequest):
    """Generate text completion."""
    if not model_manager.active_model and not request.model:
        raise HTTPException(400, "No active model. Load and start a model first.")
    
    config = GenerationConfig(
        max_tokens=request.max_tokens,
        temperature=request.temperature,
        top_p=request.top_p,
        stop=request.stop,
        stream=request.stream,
        grammar=request.grammar
    )
    
    result = model_manager.generate(request.prompt, config, request.model)
    
    if "error" in result:
        raise HTTPException(500, result["error"])
    
    # Extract text from various result formats
    text = ""
    if "choices" in result:
        text = result["choices"][0].get("text", "")
    elif "content" in result:
        text = result["content"]
    else:
        text = str(result)
    
    return GenerateResponse(
        text=text,
        model=request.model or model_manager.active_model,
        usage=result.get("usage", {}),
        finish_reason=result.get("choices", [{}])[0].get("finish_reason", "stop")
    )


@app.post("/generate/structured", response_model=StructuredGenerateResponse)
async def generate_structured(request: StructuredGenerateRequest):
    """Generate structured JSON output conforming to schema."""
    if not model_manager.active_model and not request.model:
        raise HTTPException(400, "No active model. Load and start a model first.")
    
    config = GenerationConfig(
        max_tokens=request.max_tokens,
        temperature=request.temperature,
        top_p=request.top_p,
        stop=request.stop
    )
    
    result = model_manager.generate_structured(
        request.prompt,
        request.json_schema,
        config,
        request.model
    )
    
    if "error" in result:
        raise HTTPException(500, result["error"])
    
    return StructuredGenerateResponse(
        data=result,
        model=request.model or model_manager.active_model,
        raw_response=result.get("raw", "")
    )


# Engineering-specific endpoints
@app.post("/cad/command")
async def generate_cad_command(request: StructuredGenerateRequest):
    """Generate CAD command JSON from natural language."""
    # This uses a specialized prompt for CAD command generation
    cad_prompt = f"""You are an expert FreeCAD engineer. Convert the user's request into a valid FreeCAD command sequence.

User request: {request.prompt}

Available operations (with required parameters):
- create_document: {{name}}
- create_body: {{body_name}}
- create_sketch: {{id, body_name}}
- add_rectangle: {{center: [x,y,z], width, height, sketch_name}}
- add_circle: {{center: [x,y,z], radius, sketch_name}}
- add_line: {{start_point: [x,y,z], end_point: [x,y,z], sketch_name}}
- add_arc: {{center: [x,y,z], radius, start_angle, end_angle, sketch_name}}
- add_constraint: {{constraint_type, geometry_index, value?, sketch_name}}
- pad: {{sketch, length, direction?: [x,y,z], body_name}}
- pocket: {{sketch, length, direction?: [x,y,z], body_name}}
- hole: {{diameter, positions: [[x,y,z]], body_name}}
- revolve: {{sketch, angle?, axis?, body_name}}
- fillet: {{edge_indices: [int], radius, body_name}}
- chamfer: {{edge_indices: [int], distance, body_name}}
- linear_pattern: {{feature, count, direction: [x,y,z], body_name}}
- circular_pattern: {{feature, count, angle, axis: [x,y,z], body_name}}
- mirror: {{feature, plane?, body_name}}

Output ONLY a JSON object with "commands" array. Each command has "operation" and "parameters".
Example:
{{
  "commands": [
    {{"operation": "create_document", "parameters": {{"name": "MyDoc"}}}},
    {{"operation": "create_body", "parameters": {{"body_name": "Body"}}}},
    {{"operation": "create_sketch", "parameters": {{"id": "Sketch001", "body_name": "Body"}}}},
    {{"operation": "add_rectangle", "parameters": {{"center": [0,0,0], "width": 100, "height": 80, "sketch_name": "Sketch001"}}}},
    {{"operation": "pad", "parameters": {{"sketch": "Sketch001", "length": 10}}}}
  ]
}}"""

    config = GenerationConfig(
        max_tokens=request.max_tokens,
        temperature=request.temperature,
        top_p=request.top_p,
        stop=request.stop
    )
    
    result = model_manager.generate_structured(
        cad_prompt,
        request.json_schema,
        config,
        request.model
    )
    
    if "error" in result:
        raise HTTPException(500, result["error"])
    
    return StructuredGenerateResponse(
        data=result,
        model=request.model or model_manager.active_model,
        raw_response=result.get("raw", "")
    )


@app.post("/cad/requirements")
async def extract_requirements(request: GenerateRequest):
    """Extract engineering requirements from natural language."""
    req_prompt = f"""Extract engineering requirements from the user's description.

User: {request.prompt}

Output JSON with these fields (include only what's specified):
{{
  "part_type": "plate|bracket|shaft|hole_pattern|custom",
  "dimensions": {{"width": float, "height": float, "thickness": float, "diameter": float, "length": float}},
  "holes": {{"diameter": float, "count": int, "pattern": "grid|circle", "spacing": float, "positions": [[x,y,z]]}},
  "features": {{"fillet_radius": float, "chamfer_distance": float, "keyway": bool}},
  "material": "string",
  "tolerances": {{"dimension": {{"target": float, "tolerance": float}}}}
}}

Only include fields mentioned or clearly implied. Use null for unknown."""

    config = GenerationConfig(
        max_tokens=request.max_tokens,
        temperature=request.temperature,
        top_p=request.top_p,
        stop=request.stop
    )
    
    result = model_manager.generate_structured(req_prompt, {
        "type": "object",
        "properties": {
            "part_type": {"type": "string"},
            "dimensions": {"type": "object"},
            "holes": {"type": "object"},
            "features": {"type": "object"},
            "material": {"type": "string"},
            "tolerances": {"type": "object"}
        }
    }, config, request.model)
    
    if "error" in result:
        raise HTTPException(500, result["error"])
    
    return result


@app.get("/cad/files/{file_path:path}")
async def serve_generated_file(file_path: str):
    """
    Serve generated CAD files (STL, STEP, FCStd) from the output directory.
    The file_path is relative to GENCAD_OUTPUT_DIR.
    """
    import os as _os
    
    # Security: resolve and ensure the path is within OUTPUT_DIR
    requested = (OUTPUT_DIR / file_path).resolve()
    if not str(requested).startswith(str(OUTPUT_DIR.resolve())):
        raise HTTPException(403, "Access denied")
    
    if not requested.exists() or not requested.is_file():
        raise HTTPException(404, f"File not found: {file_path}")
    
    return FileResponse(path=str(requested), filename=requested.name)


def run_server(host: str = "0.0.0.0", port: int = 8000):
    """Run the FastAPI server."""
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()