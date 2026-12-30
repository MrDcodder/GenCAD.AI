# Qwen 2.5 Coder 7B — CAD Custom Training Context

This directory contains everything needed to customize Qwen 2.5 Coder 7B for accurate, CAD-focused generation within GenCAD.AI.

## Important: GGUF vs. Trainable Weights

The model currently running in your UI is a **quantized GGUF** file:

```
llama-b13683-bin-win-cuda-12.4-x64/qwen2.5-coder-7b-instruct-q4_k_m.gguf
```

**You cannot directly fine-tune a quantized GGUF model in-place.** GGUF is an inference format. To actually train (adjust model weights), you need:

1. The original **unquantized** Qwen 2.5 Coder 7B weights (HuggingFace safetensors), e.g.
   `Qwen/Qwen2.5-Coder-7B-Instruct`
2. A training framework (PEFT/LoRA + QLoRA via Unsloth, Axolotl, or llamafactory)
3. A properly formatted instruction dataset (JSONL)
4. A GPU with enough VRAM (QLoRA can run on a single consumer GPU)

After training, the adapter is **merged into the base model** and **re-quantized to GGUF** so it can drop back into your existing llama.cpp server.

---

## Two Paths Forward

### Path A — Immediate Customization (works NOW, no training)

Improve accuracy without touching model weights. All of these work with your running GGUF model:

| Technique | Where it lives | Effect |
|---|---|---|
| Custom system prompt | `Chat Model/llm_manager.py` → `QWEN_CAD_SYSTEM_PROMPT` | Steers tone, units, JSON-only output |
| Few-shot examples | `Chat Model/prompt_templates.py` → `REQUIREMENT_EXTRACTION.examples` | Teaches format via examples |
| GBNF grammar (constrained output) | `Chat Model/prompt_templates.py` → `QWEN_CAD_COMMAND_GBNF` | Forces valid JSON/CAD command syntax |
| RAG / experience retrieval | `Chat Model/learning_system.py` | Injects similar past successful designs as context |
| Synthetic dataset | `Chat Model/dataset_factory.py` | Generates plate/shaft/bracket training pairs |

Use Path A if you want better accuracy **today**.

### Path B — Actual Fine-Tuning (LoRA/QLoRA → GGUF)

Use Path B if you need the model to *learn* new CAD behaviors that prompting can't capture. This is what this training context is set up for.

**Workflow:**
1. Prepare dataset (instruction/response pairs) → `prepare_dataset.py`
2. Train LoRA adapter on base Qwen 2.5 Coder 7B (HF weights) → `train.py`
3. Merge adapter into base model → `export_gguf.py` (merge + quantize)
4. Replace the GGUF in `llama-b13683-.../` and restart `llama-server`

---

## Directory Layout

```
Chat Model/training/
├── README.md                 # this file
├── config.yaml               # QLoRA/LoRA training hyperparameters
├── dataset_format.md         # expected JSONL instruction format
├── prepare_dataset.py        # converts existing GenCAD datasets to training format
├── train.py                  # LoRA/QLoRA training entry point (Unsloth/PEFT)
├── export_gguf.py            # merge adapter + quantize to GGUF for llama.cpp
└── datasets/                 # put your prepared JSONL datasets here
    ├── train.jsonl
    ├── validation.jsonl
    └── test.jsonl
```

---

## Prerequisites (Path B)

Install these in a dedicated Python environment:

```powershell
pip install unsloth peft transformers accelerate bitsandbytes datasets
# or, if you prefer llamafactory:
pip install llamafactory[torch]
```

You also need:
- GPU with CUDA (recommended 8+ GB VRAM for QLoRA 7B; 4 GB possible with aggressive offloading but slow)
- HuggingFace access to download `Qwen/Qwen2.5-Coder-7B-Instruct` base weights
- The existing llama.cpp `llama-server` and `llama-quantize` binaries (already present in your repo)

---

## How to Declare Readiness

We are ready to train when all of the following are true:

- [ ] Base Qwen 2.5 Coder 7B HF model weights downloaded (or a local copy identified)
- [ ] Training dataset in `Chat Model/training/datasets/train.jsonl` (instruction/response format)
- [ ] `config.yaml` hyperparameters match your GPU VRAM
- [ ] `prepare_dataset.py` runs without errors on your dataset
- [ ] `train.py` imports Unsloth/PEFT successfully
- [ ] A validation set exists to measure accuracy before/after

Once you confirm those, tell me and we can kick off training. Until then, Path A (prompt/grammar/RAG tuning) is available immediately.
