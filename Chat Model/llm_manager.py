"""
Local LLM Manager - Phase 3: Local LLM Infrastructure
Manages GGUF models via llama.cpp for local inference.
"""

import os
import json
import subprocess
import requests
import shutil
import time
from typing import Dict, Any, List, Optional, Union
from dataclasses import dataclass, field
from pathlib import Path
from enum import Enum

try:
    import yaml
except ImportError:  # pragma: no cover
    yaml = None


BEHAVIOR_CONFIG_PATH = Path(__file__).resolve().parent / "training" / "behavior_config.yaml"


def _load_behavior_config() -> Dict[str, Any]:
    if yaml is None:
        return {}
    try:
        with BEHAVIOR_CONFIG_PATH.open("r", encoding="utf-8") as fh:
            return yaml.safe_load(fh) or {}
    except FileNotFoundError:
        return {}


class ModelBackend(Enum):
    LLAMA_CPP = "llama_cpp"
    LLAMA_CPP_SERVER = "llama_cpp_server"


@dataclass
class ModelConfig:
    """Configuration for a local LLM model."""
    name: str
    model_path: str
    n_ctx: int = 4096          # 4GB VRAM: 4096 context fits with 12 GPU layers
    n_gpu_layers: int = 12     # Offload ~12 layers to RTX 3050 4GB, rest on CPU
    n_threads: int = 6         # i5 10th gen sweet spot
    temperature: float = 0.1
    top_p: float = 0.95
    repeat_penalty: float = 1.1
    seed: int = -1
    verbose: bool = False
    
    # Server config (if using llama-server)
    host: str = "127.0.0.1"
    port: int = 8080
    backend: ModelBackend = ModelBackend.LLAMA_CPP  # Prefer direct python binding


@dataclass
class GenerationConfig:
    """Runtime generation parameters."""
    max_tokens: int = 2048
    temperature: float = 0.1
    top_p: float = 0.95
    stop: List[str] = field(default_factory=list)
    stream: bool = False
    grammar: Optional[str] = None  # GBNF grammar for structured output


class ModelManager:
    """
    Manages local GGUF models via llama.cpp.
    Supports both direct llama-cpp-python and llama-server HTTP API.
    """
    
    def __init__(self, models_dir: str = "./models"):
        self.models_dir = Path(models_dir)
        self.models_dir.mkdir(parents=True, exist_ok=True)
        
        self.loaded_models: Dict[str, ModelConfig] = {}
        self.active_model: Optional[str] = None
        self.server_process: Optional[subprocess.Popen] = None
        self._llama_instances: Dict[str, Any] = {}  # Cached Llama model instances
        self._llama_cpp_available = self._check_llama_cpp()
        self.default_backend = self._detect_backend()

        # Behavior customization (Phase 1): load routing + system prompts
        self.behavior_config = _load_behavior_config()
        try:
            from training.router import TaskRouter  # type: ignore
            self.router = TaskRouter(BEHAVIOR_CONFIG_PATH)
        except Exception:
            self.router = None
    
    def _check_llama_cpp(self) -> bool:
        """Check if llama-cpp-python is available."""
        try:
            import llama_cpp
            return True
        except ImportError:
            return False

    def _check_llama_server(self) -> bool:
        """Check if the llama-server binary is available."""
        return shutil.which("llama-server") is not None

    def _detect_backend(self) -> ModelBackend:
        """Prefer llama-server when available, otherwise use llama.cpp fallback."""
        if self._check_llama_server():
            return ModelBackend.LLAMA_CPP_SERVER
        if self._llama_cpp_available:
            return ModelBackend.LLAMA_CPP
        return ModelBackend.LLAMA_CPP_SERVER
    
    def list_available_models(self) -> List[Dict[str, Any]]:
        """List all GGUF models in models directory."""
        models = []
        for gguf_file in self.models_dir.glob("*.gguf"):
            stat = gguf_file.stat()
            models.append({
                "name": gguf_file.stem,
                "path": str(gguf_file),
                "size_mb": round(stat.st_size / (1024 * 1024), 1),
                "modified": stat.st_mtime
            })
        return models
    
    def register_model(self, name: str, model_path: str, **kwargs) -> ModelConfig:
        """Register a model configuration."""
        if "backend" not in kwargs:
            kwargs["backend"] = self.default_backend
        config = ModelConfig(name=name, model_path=model_path, **kwargs)
        self.loaded_models[name] = config
        self.active_model = name
        return config
    
    def register_qwen_model(self, models_dir: str = "./models") -> Optional[ModelConfig]:
        """Auto-detect and register a Qwen GGUF model from the models directory."""
        models_path = Path(models_dir)
        if not models_path.exists():
            return None
        
        for gguf_file in sorted(models_path.glob("*.gguf")):
            name_lower = gguf_file.stem.lower()
            if "qwen" in name_lower:
                config = self.register_model(
                    name=gguf_file.stem,
                    model_path=str(gguf_file.resolve()),
                    n_ctx=4096,
                    n_gpu_layers=12,
                    n_threads=6,
                    temperature=0.1,
                    backend=ModelBackend.LLAMA_CPP,
                )
                return config
        return None

    # ------------------------------------------------------------------
    # Behavior customization (Phase 1): routing + system prompts
    # ------------------------------------------------------------------
    def classify_route(self, user_input: str) -> str:
        """Classify user input as 'minor' (slim prompt) or 'full' (CAD pipeline)."""
        if self.router is not None:
            return self.router.classify(user_input)
        return self.behavior_config.get("routing", {}).get("default_route", "full")

    def get_system_prompt(self, route: str) -> str:
        """Return the system prompt for a given route."""
        if self.router is not None:
            return self.router.get_system_prompt(route)
        cfg = self.behavior_config
        if route == "minor":
            return cfg.get("minor_system_prompt", "")
        return cfg.get("full_system_prompt", QWEN_CAD_SYSTEM_PROMPT)

    def get_few_shot(self) -> str:
        """Return few-shot examples block for the full CAD route."""
        if self.router is not None:
            return self.router.get_few_shot()
        examples = self.behavior_config.get("few_shot_examples", [])
        if not examples:
            return ""
        blocks = [f"User: {ex['input']}\nAssistant: {ex['output']}" for ex in examples]
        return "\n\n".join(blocks)

    def get_generation_config(self) -> GenerationConfig:
        """Return GenerationConfig from behavior config defaults."""
        gen = self.behavior_config.get("generation", {})
        return GenerationConfig(
            max_tokens=gen.get("max_tokens", 2048),
            temperature=gen.get("temperature", 0.1),
            top_p=gen.get("top_p", 0.95),
            repeat_penalty=gen.get("repeat_penalty", 1.1),
            stop=gen.get("stop_sequences", []),
        )

    def build_behavioral_prompt(self, user_input: str, route: Optional[str] = None) -> str:
        """Build a full prompt: system + few-shot + user, wrapped for Qwen chat template."""
        if route is None:
            route = self.classify_route(user_input)

        system_prompt = self.get_system_prompt(route)
        few_shot = self.get_few_shot()

        parts = []
        if system_prompt:
            parts.append(system_prompt)
        if few_shot and route == "full":
            parts.append("\n\nExamples:\n" + few_shot)
        parts.append(f"\n\nUser: {user_input}\nAssistant:")

        prompt = "\n".join(parts)

        # Qwen chat-template wrapping
        if "qwen" in (self.active_model or "").lower():
            prompt = self._format_for_qwen(prompt)

        return prompt


    def start_server(self, model_name: str) -> bool:
        """Start llama-server for a model."""
        if model_name not in self.loaded_models:
            raise ValueError(f"Model not registered: {model_name}")

        config = self.loaded_models[model_name]

        if not self._check_llama_server() and self._llama_cpp_available:
            self.active_model = model_name
            return True

        # Stop existing server
        self.stop_server()

        # Build command
        cmd = [
            "llama-server",
            "-m", config.model_path,
            "--host", config.host,
            "--port", str(config.port),
            "--ctx-size", str(config.n_ctx),
            "--n-gpu-layers", str(config.n_gpu_layers),
            "--threads", str(config.n_threads),
        ]

        try:
            self.server_process = subprocess.Popen(
                cmd,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE
            )

            # Wait for server to be ready
            for _ in range(30):
                try:
                    resp = requests.get(f"http://{config.host}:{config.port}/health", timeout=1)
                    if resp.status_code == 200:
                        self.active_model = model_name
                        return True
                except:
                    time.sleep(0.5)

            self.stop_server()
            return False
        except FileNotFoundError:
            if self._llama_cpp_available:
                self.active_model = model_name
                return True
            raise RuntimeError("llama-server not found. Install llama.cpp")
    
    def stop_server(self):
        """Stop the running llama-server."""
        if self.server_process:
            self.server_process.terminate()
            self.server_process.wait(timeout=5)
            self.server_process = None
        self.active_model = None
        # Clear cached Llama instances to free VRAM
        self._llama_instances.clear()
    
    def _format_for_qwen(self, prompt: str) -> str:
        """Wrap prompt in Qwen 2.5 chat template format."""
        return f" user\n{prompt}\n\n assistant:"

    def generate(self, prompt: str, config: GenerationConfig = None, 
                 model_name: str = None) -> Dict[str, Any]:
        """Generate text using the active model."""
        model_name = model_name or self.active_model
        if not model_name:
            return {"error": "No active model"}
        
        config = config or GenerationConfig()
        model_config = self.loaded_models[model_name]

        # Qwen models need chat template formatting
        if model_name and "qwen" in model_name.lower():
            prompt = self._format_for_qwen(prompt)

        if model_config.backend == ModelBackend.LLAMA_CPP_SERVER and not self._check_llama_server():
            model_config.backend = ModelBackend.LLAMA_CPP

        if model_config.backend == ModelBackend.LLAMA_CPP_SERVER:
            if self._check_llama_server():
                return self._generate_via_server(prompt, config, model_config)
            if self._llama_cpp_available:
                return self._generate_via_python(prompt, config, model_config)
            return {"error": "No backend available. Install llama-cpp-python or llama-server"}
        elif self._llama_cpp_available:
            return self._generate_via_python(prompt, config, model_config)
        else:
            return {"error": "No backend available. Install llama-cpp-python or llama-server"}
    
    def _generate_via_server(self, prompt: str, config: GenerationConfig, 
                             model_config: ModelConfig) -> Dict[str, Any]:
        """Generate via llama-server HTTP API."""
        url = f"http://{model_config.host}:{model_config.port}/completion"
        
        payload = {
            "prompt": prompt,
            "max_tokens": config.max_tokens,
            "temperature": config.temperature,
            "top_p": config.top_p,
            "repeat_penalty": model_config.repeat_penalty,
            "stream": config.stream,
        }
        
        if config.stop:
            payload["stop"] = config.stop
        
        if config.grammar:
            payload["grammar"] = config.grammar
        
        try:
            resp = requests.post(url, json=payload, timeout=120)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            return {"error": f"Server request failed: {e}"}
    
    def _generate_via_python(self, prompt: str, config: GenerationConfig,
                             model_config: ModelConfig) -> Dict[str, Any]:
        """Generate via llama-cpp-python. Caches the Llama instance for reuse."""
        import llama_cpp
        
        model_key = model_config.model_path
        
        # Reuse cached Llama instance if available (avoids reloading 4.5GB model each request)
        if model_key in self._llama_instances:
            llm = self._llama_instances[model_key]
        else:
            llm = llama_cpp.Llama(
                model_path=model_config.model_path,
                n_ctx=model_config.n_ctx,
                n_gpu_layers=model_config.n_gpu_layers,
                n_threads=model_config.n_threads,
                verbose=model_config.verbose,
                seed=model_config.seed,
            )
            self._llama_instances[model_key] = llm
        
        try:
            result = llm(
                prompt,
                max_tokens=config.max_tokens,
                temperature=config.temperature,
                top_p=config.top_p,
                repeat_penalty=model_config.repeat_penalty,
                stop=config.stop if config.stop else [],
                stream=config.stream,
                grammar=config.grammar,
            )
            return result
        except Exception as e:
            return {"error": f"Generation failed: {e}"}
    
    def generate_structured(self, prompt: str, schema: Dict[str, Any],
                            config: GenerationConfig = None,
                            model_name: str = None) -> Dict[str, Any]:
        """Generate JSON output conforming to a schema."""
        config = config or GenerationConfig()
        
        # Add JSON grammar if not provided
        if not config.grammar:
            config.grammar = self._schema_to_grammar(schema)
        
        # Add JSON formatting hints to prompt
        structured_prompt = f"{prompt}\n\nRespond with valid JSON only."
        
        result = self.generate(structured_prompt, config, model_name)
        
        if "error" in result:
            return result
        
        # Extract text from result
        text = ""
        if "choices" in result:
            text = result["choices"][0].get("text", "")
        elif "content" in result:
            text = result["content"]
        else:
            text = str(result)
        
        # Parse JSON
        try:
            # Find JSON in response
            json_start = text.find("{")
            json_end = text.rfind("}") + 1
            if json_start >= 0 and json_end > json_start:
                json_str = text[json_start:json_end]
                return json.loads(json_str)
        except json.JSONDecodeError as e:
            return {"error": f"Failed to parse JSON: {e}", "raw": text}
        
        return {"error": "No valid JSON found in response", "raw": text}
    
    def _schema_to_grammar(self, schema: Dict[str, Any]) -> str:
        """Convert JSON schema to GBNF grammar for llama.cpp."""
        # Simplified grammar generation
        # For production, use a proper schema-to-grammar converter
        return """
        root ::= object
        object ::= "{" ws (string ":" ws value ("," ws string ":" ws value)*)? "}"
        array ::= "[" ws (value ("," ws value)*)? "]"
        value ::= object | array | string | number | "true" | "false" | "null"
        string ::= '"' ([^"\\] | '\\' ['"\\/bfnrt] | '\\u' [0-9a-fA-F]{4})* '"'
        number ::= "-"? [0-9]+ ("." [0-9]+)? ([eE] [-+]? [0-9]+)?
        ws ::= [ \t\n\r]*
        """


# Qwen 2.5 Coder system prompt optimized for CAD command generation (concise for 4K context)
QWEN_CAD_SYSTEM_PROMPT = """You are an expert FreeCAD automation engineer. Convert natural language CAD requests into precise JSON command sequences.

Rules:
- Output ONLY valid JSON, no markdown code blocks
- Use metric units (mm)
- Follow FreeCAD order: create_document -> create_body -> create_sketch -> add geometry -> pad/pocket/hole -> export_stl
- Use reasonable defaults for missing info, note assumptions
- All dimensions in millimeters, use floats (e.g. 50.0)
- Valid operations: create_document, create_body, create_sketch, add_rectangle, add_circle, add_line, pad, pocket, hole, revolve, fillet, chamfer, export_stl"""

QWEN_CAD_COMMAND_SCHEMA = {
    "type": "object",
    "properties": {
        "commands": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "operation": {"type": "string"},
                    "parameters": {"type": "object"}
                },
                "required": ["operation", "parameters"]
            }
        },
        "part_type": {"type": "string"},
        "notes": {"type": "string"}
    },
    "required": ["commands"]
}

# Recommended models for engineering/CAD
RECOMMENDED_MODELS = {
    "qwen2.5-coder-7b-instruct": {
        "url": "https://huggingface.co/bartowski/Qwen2.5-Coder-7B-Instruct-GGUF/resolve/main/Qwen2.5-Coder-7B-Instruct-Q4_K_M.gguf",
        "size": "4.5 GB",
        "params": "7B",
        "description": "Qwen 2.5 Coder 7B - best code generation, ideal for CAD commands (requires 4GB+ VRAM with GPU offload)"
    },
    "phi-3-mini-4k-instruct": {
        "url": "https://huggingface.co/microsoft/Phi-3-mini-4k-instruct-gguf/resolve/main/Phi-3-mini-4k-instruct-q4.gguf",
        "size": "2.3 GB",
        "params": "3.8B",
        "description": "Microsoft Phi-3 Mini - strong instruction following, good for structured output"
    },
    "llama-3.2-3b-instruct": {
        "url": "https://huggingface.co/bartowski/Llama-3.2-3B-Instruct-GGUF/resolve/main/Llama-3.2-3B-Instruct-Q4_K_M.gguf",
        "size": "2.0 GB",
        "params": "3B",
        "description": "Meta Llama 3.2 3B - good reasoning, tool use"
    },
    "qwen2.5-3b-instruct": {
        "url": "https://huggingface.co/Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf",
        "size": "1.9 GB",
        "params": "3B",
        "description": "Alibaba Qwen 2.5 - strong code/structured output"
    },
    "gemma-2-2b-it": {
        "url": "https://huggingface.co/bartowski/gemma-2-2b-it-GGUF/resolve/main/gemma-2-2b-it-Q4_K_M.gguf",
        "size": "1.5 GB",
        "params": "2B",
        "description": "Google Gemma 2 2B - fast, good instruction following"
    },
    "starcoder2-3b": {
        "url": "https://huggingface.co/bigcode/starcoder2-3b-GGUF/resolve/main/starcoder2-3b-Q4_K_M.gguf",
        "size": "1.8 GB",
        "params": "3B",
        "description": "BigCode StarCoder2 - specialized for code generation"
    }
}


def download_model(model_name: str, models_dir: str = "./models") -> str:
    """Download a recommended model."""
    if model_name not in RECOMMENDED_MODELS:
        raise ValueError(f"Unknown model: {model_name}")
    
    info = RECOMMENDED_MODELS[model_name]
    models_path = Path(models_dir)
    models_path.mkdir(parents=True, exist_ok=True)
    
    output_path = models_path / f"{model_name}.gguf"
    
    if output_path.exists():
        print(f"Model already exists: {output_path}")
        return str(output_path)
    
    print(f"Downloading {model_name} ({info['size']})...")
    print(f"From: {info['url']}")
    
    import urllib.request
    urllib.request.urlretrieve(info['url'], output_path)
    
    print(f"Downloaded to: {output_path}")
    return str(output_path)


if __name__ == "__main__":
    # Demo usage
    manager = ModelManager("./models")
    
    print("Available models in ./models:")
    for m in manager.list_available_models():
        print(f"  {m['name']}: {m['size_mb']} MB")
    
    print("\nRecommended models:")
    for name, info in RECOMMENDED_MODELS.items():
        print(f"  {name}: {info['params']} - {info['description']} ({info['size']})")