# Training Dataset Format — Qwen 2.5 Coder 7B CAD Fine-Tuning

## Expected JSONL format (Alpaca-style)

One JSON object per line. Each object has three fields:

```jsonl
{"instruction": "You are an expert FreeCAD automation engineer. Convert the user request into valid JSON commands only. Use metric units (mm). Output raw JSON, no markdown.", "input": "Create a 100x80x6 mm mounting plate with four M5 holes at corners.", "output": "{\"commands\":[{\"operation\":\"create_document\",\"parameters\":{\"name\":\"plate_001\"}},{\"operation\":\"create_body\",\"parameters\":{\"body_name\":\"Body\"}},{\"operation\":\"create_sketch\",\"parameters\":{\"id\":\"SketchBase\",\"body_name\":\"Body\"}},{\"operation\":\"add_rectangle\",\"parameters\":{\"center\":[0.0,0.0,0.0],\"width\":100.0,\"height\":80.0,\"sketch_name\":\"SketchBase\"}},{\"operation\":\"pad\",\"parameters\":{\"sketch\":\"SketchBase\",\"length\":6.0,\"body_name\":\"Body\"}},{\"operation\":\"create_sketch\",\"parameters\":{\"id\":\"SketchHoles\",\"body_name\":\"Body\"}},{\"operation\":\"add_circle\",\"parameters\":{\"center\":[-40.0,-30.0,6.0],\"radius\":2.5,\"sketch_name\":\"SketchHoles\"}},{\"operation\":\"add_circle\",\"parameters\":{\"center\":[40.0,-30.0,6.0],\"radius\":2.5,\"sketch_name\":\"SketchHoles\"}},{\"operation\":\"add_circle\",\"parameters\":{\"center\":[-40.0,30.0,6.0],\"radius\":2.5,\"sketch_name\":\"SketchHoles\"}},{\"operation\":\"add_circle\",\"parameters\":{\"center\":[40.0,30.0,6.0],\"radius\":2.5,\"sketch_name\":\"SketchHoles\"}},{\"operation\":\"pocket\",\"parameters\":{\"sketch\":\"SketchHoles\",\"length\":6.0,\"direction\":[0.0,0.0,1.0],\"body_name\":\"Body\"}},{\"operation\":\"export_stl\",\"parameters\":{\"object_name\":\"Body\",\"file_path\":\"plate_001.stl\"}}]}"}
```

| Field | Purpose |
|---|---|
| `instruction` | System-level task description (same for every row, or varied) |
| `input` | The user's natural-language CAD request |
| `output` | The expected assistant response — valid FreeCAD command JSON (escaped as a JSON string) |

## Recommended system instruction (reuse from your prompt template)

> "You are an expert FreeCAD automation engineer. Convert natural language CAD requests into precise JSON command sequences. Output ONLY valid JSON, no markdown code blocks. Use metric units (mm). Follow FreeCAD order: create_document -> create_body -> create_sketch -> add geometry -> pad/pocket/hole -> export_stl. All dimensions in millimeters, use floats (e.g. 50.0). Valid operations: create_document, create_body, create_sketch, add_rectangle, add_circle, add_line, pad, pocket, hole, revolve, fillet, chamfer, export_stl."

## Dataset splits

Use an 80/10/10 train/validation/test split. `dataset_factory.py` already tags records with `"split": "train" | "validation" | "test"` — `prepare_dataset.py` respects that tag.

## Minimum recommended size

- **LoRA on 7B:** at least 500–1,000 high-quality instruction/response pairs for a measurable CAD accuracy gain.
- More is better; prioritize correctness (validated command sequences) over quantity.

## Sources already in your repo you can convert

- `Chat Model/datasets/processed/structured_250_queries.jsonl` — 250 structured user queries
- `Chat Model/datasets/processed/user_queries_sample.jsonl`
- `Chat Model/datasets/user_contributed/CAD_Query _DATASET.jsonl`
- `Chat Model/dataset_factory.py` — generates synthetic plate/shaft/bracket records (run it to expand data)

Run `prepare_dataset.py` to normalize these into the training format above.
