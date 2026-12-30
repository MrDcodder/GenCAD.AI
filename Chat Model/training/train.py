"""
Qwen 2.5 Coder 7B — LoRA / QLoRA fine-tuning for CAD command generation.

Trains a LoRA adapter on top of the unquantized Qwen 2.5 Coder 7B base model
using the instruction/response datasets prepared by prepare_dataset.py.

After training, run export_gguf.py to merge the adapter into the base model
and quantize to GGUF so it can replace the model currently running in the UI.

Prerequisites:
    pip install unsloth peft transformers accelerate bitsandbytes datasets pyyaml

Usage:
    python train.py --config training/config.yaml
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


def _load_config(config_path: Path) -> Dict[str, Any]:
    with config_path.open("r", encoding="utf-8") as fh:
        return yaml.safe_load(fh)


def _check_unsloth() -> bool:
    try:
        import unsloth  # noqa: F401
        return True
    except ImportError:
        return False


def train(config_path: str = "training/config.yaml") -> int:
    config = _load_config(Path(config_path))

    if not _check_unsloth():
        print(
            "[error] unsloth is not installed. Install it first:\n"
            "  pip install unsloth peft transformers accelerate bitsandbytes datasets pyyaml"
        )
        return 1

    from unsloth import FastLanguageModel
    from transformers import TrainingArguments
    from trl import SFTTrainer
    from datasets import load_dataset

    # ------------------------------------------------------------------
    # 1. Load base model + tokenizer (4-bit QLoRA)
    # ------------------------------------------------------------------
    model_cfg = config["model"]
    qlora_cfg = config["qlora"]
    lora_cfg = config["lora"]
    train_cfg = config["training"]
    hw_cfg = config.get("hardware", {})

    max_seq_length = train_cfg.get("max_seq_length", 4096)

    print(f"[info] loading base model: {model_cfg['name_or_path']}")
    model, tokenizer = FastLanguageModel.from_pretrained(
        model_name=model_cfg["name_or_path"],
        max_seq_length=max_seq_length,
        dtype=None,            # let Unsloth pick bf16/fp16
        load_in_4bit=qlora_cfg.get("load_in_4bit", True),
    )

    # ------------------------------------------------------------------
    # 2. Apply LoRA adapters
    # ------------------------------------------------------------------
    print("[info] applying LoRA adapters")
    model = FastLanguageModel.get_peft_model(
        model,
        r=lora_cfg.get("r", 16),
        target_modules=lora_cfg.get(
            "target_modules",
            ["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"],
        ),
        lora_alpha=lora_cfg.get("lora_alpha", 32),
        lora_dropout=lora_cfg.get("lora_dropout", 0.0),
        bias=lora_cfg.get("bias", "none"),
        use_gradient_checkpointing=train_cfg.get("gradient_checkpointing", True),
        random_state=3407,
    )

    # ------------------------------------------------------------------
    # 3. Load dataset
    # ------------------------------------------------------------------
    ds_cfg = config["dataset"]
    data_files = {}
    if Path(ds_cfg["train_file"]).exists():
        data_files["train"] = ds_cfg["train_file"]
    if Path(ds_cfg.get("validation_file", "")).exists():
        data_files["validation"] = ds_cfg["validation_file"]

    if not data_files:
        print(f"[error] no dataset files found. Expected: {ds_cfg['train_file']}")
        print("[info] run prepare_dataset.py first to create datasets/train.jsonl")
        return 1

    dataset = load_dataset("json", data_files=data_files)

    def formatting_func(example):
        # Build the Qwen chat-style prompt. Unsloth's SFTTrainer will apply
        # the model's chat template if tokenize is True; here we construct a
        # single instruction string for maximum compatibility.
        instruction = example.get("instruction", "")
        user_input = example.get("input", "")
        output = example.get("output", "")
        return (
            f"{instruction}\n\nUser: {user_input}\n\nAssistant: {output}"
        )

    # ------------------------------------------------------------------
    # 4. Training arguments
    # ------------------------------------------------------------------
    training_args = TrainingArguments(
        output_dir=train_cfg["output_dir"],
        num_train_epochs=train_cfg.get("num_train_epochs", 3),
        per_device_train_batch_size=train_cfg.get("per_device_train_batch_size", 1),
        per_device_eval_batch_size=train_cfg.get("per_device_eval_batch_size", 1),
        gradient_accumulation_steps=train_cfg.get("gradient_accumulation_steps", 8),
        learning_rate=train_cfg.get("learning_rate", 2.0e-4),
        lr_scheduler_type=train_cfg.get("lr_scheduler_type", "cosine"),
        warmup_steps=train_cfg.get("warmup_steps", 50),
        weight_decay=train_cfg.get("weight_decay", 0.01),
        logging_steps=train_cfg.get("logging_steps", 10),
        save_steps=train_cfg.get("save_steps", 100),
        eval_steps=train_cfg.get("eval_steps", 100),
        save_total_limit=train_cfg.get("save_total_limit", 3),
        bf16=train_cfg.get("bf16", True),
        fp16=train_cfg.get("fp16", False),
        gradient_checkpointing=train_cfg.get("gradient_checkpointing", True),
        packing=train_cfg.get("packing", False),
        report_to="none",
        device=hw_cfg.get("device", "cuda:0"),
    )

    # ------------------------------------------------------------------
    # 5. Train
    # ------------------------------------------------------------------
    trainer = SFTTrainer(
        model=model,
        tokenizer=tokenizer,
        train_dataset=dataset["train"],
        eval_dataset=dataset.get("validation"),
        formatting_func=formatting_func,
        max_seq_length=max_seq_length,
        args=training_args,
    )

    print("[info] starting training")
    trainer.train()

    # ------------------------------------------------------------------
    # 6. Save adapter
    # ------------------------------------------------------------------
    adapter_out = train_cfg["output_dir"]
    Path(adapter_out).mkdir(parents=True, exist_ok=True)
    model.save_pretrained(adapter_out)
    tokenizer.save_pretrained(adapter_out)
    print(f"[info] LoRA adapter saved to {adapter_out}")
    print("[info] next step: run export_gguf.py to merge + quantize to GGUF")
    return 0


def main(argv: Optional[list] = None) -> int:
    parser = argparse.ArgumentParser(description="Fine-tune Qwen 2.5 Coder 7B with LoRA/QLoRA")
    parser.add_argument("--config", default="training/config.yaml", help="Path to config.yaml")
    args = parser.parse_args(argv)
    return train(args.config)


if __name__ == "__main__":
    raise SystemExit(main())
