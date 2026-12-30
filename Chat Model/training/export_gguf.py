"""Merge the trained LoRA adapter into the base Qwen 2.5 Coder 7B model and
quantize the result to GGUF so it can replace the model running in the UI.

Prerequisites:
    pip install unsloth peft transformers accelerate bitsandbytes pyyaml
    llama.cpp binaries present at the path in config.yaml (llama-quantize.exe)

Usage:
    python export_gguf.py --config training/config.yaml

Outputs:
    - merged safetensors model under config.export.merge_output_dir
    - quantized GGUF at config.export.gguf_output_path
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


def _load_config(config_path: Path) -> Dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def export_gguf(config_path: str = "training/config.yaml") -> int:
    config = _load_config(Path(config_path))

    try:
        from unsloth import FastLanguageModel
    except ImportError:
        print("[error] unsloth is required to merge the adapter. Install it first.")
        return 1

    train_cfg = config["training"]
    export_cfg = config["export"]
    model_cfg = config["model"]

    adapter_dir = train_cfg["output_dir"]
    merge_dir = Path(export_cfg["merge_output_dir"])
    gguf_out = Path(export_cfg["gguf_output_path"])
    llama_cpp_dir = Path(export_cfg["llama_cpp_dir"])
    quant_type = export_cfg.get("gguf_quant_type", "q4_k_m")

    merge_dir.mkdir(parents=True, exist_ok=True)
    gguf_out.parent.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    # 1. Load base model + LoRA adapter and merge
    # ------------------------------------------------------------------
    print(f"[info] loading base model: {model_cfg['name_or_path']}")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=model_cfg["name_or_path"],
        max_seq_length=4096,
        dtype=None,
        load_in_4bit=False,  # load full precision for merging
    )

    print(f"[info] loading adapter from {adapter_dir}")
    model.load_adapter(adapter_dir)

    print(f"[info] merging and unloading adapter to {merge_dir}")
    model.merge_and_unload()
    model.save_pretrained(merge_dir)
    tokenizer.save_pretrained(merge_dir)
    print(f"[info] merged model saved to {merge_dir}")

    # ------------------------------------------------------------------
    # 2. Convert merged HF model to GGUF then quantize
    # ------------------------------------------------------------------
    convert_script = llama_cpp_dir / "convert-hf-to-gguf.py"
    quantize_bin = llama_cpp_dir / "llama-quantize.exe"

    intermediate_gguf = merge_dir / "qwen2.5-coder-7b-cad-f16.gguf"

    if not convert_script.exists():
        print(
            f"[warn] convert-hf-to-gguf.py not found at {convert_script}.\n"
            "[info] Obtain it from https://github.com/ggerganov/llama.cpp\n"
            "[info] then run manually:\n"
            f"  python {convert_script} {merge_dir} --outtype f16 --outfile {intermediate_gguf}\n"
            f"  {quantize_bin} {intermediate_gguf} {gguf_out} {quant_type}"
        )
        return 0

    print(f"[info] converting merged model to GGUF (f16)")
    subprocess.run(
        [sys.executable, str(convert_script), str(merge_dir), "--outtype", "f16", "--outfile", str(intermediate_gguf)],
        check=True,
    )

    print(f"[info] quantizing GGUF to {quant_type} -> {gguf_out}")
    subprocess.run(
        [str(quantize_bin), str(intermediate_gguf), str(gguf_out), quant_type],
        check=True,
    )

    print(f"[info] GGUF model ready: {gguf_out}")
    print(
        "[info] to use it: replace the GGUF in your llama.cpp folder and restart "
        "llama-server, or update ModelManager to point at the new file."
    )
    return 0


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="Merge LoRA adapter and export to GGUF")
    parser.add_argument("--config", default="training/config.yaml", help="Path to config.yaml")
    args = parser.parse_args(argv)
    return export_gguf(args.config)


if __name__ == "__main__":
    raise SystemExit(main())
