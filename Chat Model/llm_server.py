"""
FastAPI Inference Server - Phase 3: Local LLM Infrastructure
Provides REST API for local LLM inference with structured output.
"""

from fastapi import FastAPI, HTTPException, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from typing import Dict, Any, List, Optional, Union
from pathlib import Path
import os
import uvicorn
import asyncio
from contextlib import asynccontextmanager

from llm_manager import ModelManager, ModelConfig, GenerationConfig, ModelBackend, RECOMMENDED_MODELS, download_model
from cad_backend_agent import CADBackendAgent


# Global model manager
model_manager: Optional[ModelManager] = None
cad_backend_agent: Optional[CADBackendAgent] = None
MODELS_DIR = Path(os.environ.get("GENCAD_MODEL_DIR", "./models")).resolve()
OUTPUT_DIR = Path(os.environ.get("GENCAD_OUTPUT_DIR", "./generated_models")).resolve()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global model_manager, cad_backend_agent
    model_manager = ModelManager(str(MODELS_DIR))
    cad_backend_agent = CADBackendAgent(output_dir=str(OUTPUT_DIR))

    candidate_models = list(model_manager.models_dir.glob("*.gguf"))
    priority_names = [
        "phi", "llama", "qwen", "mistral", "deepseek", "starcoder", "gemma"
    ]

    def model_rank(path: str) -> tuple[int, str]:
        name = Path(path).stem.lower()
        for index, token in enumerate(priority_names):
            if token in name:
                return (index, name)
        return (len(priority_names), name)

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


def run_server(host: str = "0.0.0.0", port: int = 8000):
    """Run the FastAPI server."""
    uvicorn.run(app, host=host, port=port)


if __name__ == "__main__":
    run_server()