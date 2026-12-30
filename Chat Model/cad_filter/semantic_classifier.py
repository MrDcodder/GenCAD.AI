"""
Stage C: Semantic intent classification using Qwen2.5-Coder-7B via llama.cpp.

OPTIMIZED FOR MINIMUM TOKEN CONSUMPTION:
- Compact system prompt (no verbose schema explanation; model infers schema from examples)
- Only 1 short few-shot example
- max_tokens=120 (classification JSON is tiny)
- Called ONLY when rule-based signal is ambiguous/low confidence (two-tier)
- Short context (previous classification + component type only)

Reuses the existing ModelManager / llama-server backend (no extra model loaded).
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Optional

from .schemas import (
    ClassificationLabel,
    DecisionLabel,
    ClassifierOutput,
    StageSignal,
    ClassifierStage,
    SafeFallback,
    FilterConfig,
)
from llm_manager import ModelManager, GenerationConfig  # reuse existing client

logger = logging.getLogger("cad_filter.semantic_classifier")

# Ultra-compact system prompt. The model sees 1 example and infers the JSON shape.
SEMANTIC_SYSTEM_PROMPT = """Classify the user's CAD query intent. Output raw JSON only, no markdown.

Labels: CAD_DESIGN, CAD_MODIFICATION, CAD_KNOWLEDGE, CAD_TROUBLESHOOTING,
ENGINEERING_PARAMETERS, NON_CAD, AMBIGUOUS, UNSUPPORTED_CAD.
Decision: ACCEPT, REJECT, CLARIFY, UNSUPPORTED.
Context: previous classification + component type.

Example:
User: "Create a 100x80 plate with 4 holes"
Assistant: {"classification":"CAD_DESIGN","decision":"ACCEPT","confidence":0.9,
"reason":"create mechanical plate","detected_entities":["plate"],
"detected_operations":["create"],"detected_parameters":["width","height","thickness"],
"requires_context":false,"clarification_required":false}

User: "{user_input}"
Context: {context_json}
Assistant:"""

# Compact context template (only essential fields)
CONTEXT_TEMPLATE = 'prev_cls={prev_classification}, prev_comp={prev_component}'


class SemanticClassifier:
    """Token-optimized semantic intent classifier backed by Qwen llama.cpp."""

    def __init__(
        self,
        model_manager: Optional[ModelManager] = None,
        config: Optional[FilterConfig] = None,
    ):
        self.config = config or FilterConfig()
        self.model_manager = model_manager
        self._calls = 0          # token-usage telemetry
        self._tokens_saved = 0   # estimated tokens skipped via early exit

    def is_available(self) -> bool:
        return (
            self.config.enable_semantic_classifier
            and self.model_manager is not None
            and self.model_manager.active_model is not None
        )

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def classify(
        self,
        user_input: str,
        context_json: str = "{}",
    ) -> ClassifierOutput:
        """Classify intent via Qwen. Returns SafeFallback on any failure."""
        if not self.is_available():
            return SafeFallback()

        prompt = self._build_prompt(user_input, context_json)
        # 120 tokens is ample for a small classification JSON
        gen_cfg = GenerationConfig(
            max_tokens=120,
            temperature=0.1,
            top_p=0.95,
            repeat_penalty=1.1,
            stop=["\n\nUser:", " user\n", " assistant:"],
        )

        self._calls += 1

        try:
            result = self.model_manager.generate(prompt, gen_cfg)
        except Exception as exc:  # pragma: no cover - network/model failure
            logger.warning("Semantic classifier inference failed: %s", exc)
            return SafeFallback()

        if "error" in result:
            logger.warning("Semantic classifier returned error: %s", result["error"])
            return SafeFallback()

        text = self._extract_text(result)
        if not text:
            return SafeFallback()

        try:
            parsed = self._parse_json(text)
        except (json.JSONDecodeError, ValueError) as exc:
            logger.warning("Semantic classifier malformed JSON: %s | raw=%s", exc, text[:120])
            return SafeFallback()

        try:
            output = ClassifierOutput(**parsed)
        except Exception as exc:  # Pydantic validation failure
            logger.warning("Semantic classifier schema validation failed: %s", exc)
            return SafeFallback()

        return output

    def record_tokens_saved(self, count: int) -> None:
        """Track estimated tokens saved by skipping the LLM call."""
        self._tokens_saved += count

    def stats(self) -> dict[str, Any]:
        return {
            "llm_calls": self._calls,
            "estimated_tokens_saved": self._tokens_saved,
        }

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _build_prompt(self, user_input: str, context_json: str) -> str:
        return (
            SEMANTIC_SYSTEM_PROMPT.replace("{user_input}", user_input)
            .replace("{context_json}", context_json)
        )

    def _extract_text(self, result: dict[str, Any]) -> str:
        if "choices" in result:
            return result["choices"][0].get("text", "")
        if "content" in result:
            return result.get("content", "")
        return str(result)

    def _parse_json(self, text: str) -> dict[str, Any]:
        text = text.strip()
        text = re.sub(r"```json\s*", "", text)
        text = re.sub(r"```\s*", "", text)
        start = text.find("{")
        end = text.rfind("}") + 1
        if start < 0 or end <= start:
            raise ValueError("No JSON object found in classifier output")
        return json.loads(text[start:end])

    def to_stage_signal(self, output: ClassifierOutput) -> StageSignal:
        return StageSignal(
            stage=ClassifierStage("semantic"),
            classification=output.classification,
            confidence=output.confidence,
            detected_entities=output.detected_entities,
            detected_operations=output.detected_operations,
            detected_parameters=output.detected_parameters,
            reason=output.reason,
            requires_context=output.requires_context,
        )
