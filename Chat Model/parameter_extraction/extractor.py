"""
Main parameter extraction module.

Orchestrates the full extraction pipeline:

1. LLM inference (Qwen via llama.cpp, reused ModelManager)
2. JSON response parsing
3. Pydantic structural validation
4. Engineering validation
5. Context-aware merging (for follow-up queries)

Exposes a simple interface:

    result = parameter_extractor.extract(
        user_input=user_query,
        conversation_context=context,
    )
"""

from __future__ import annotations

import logging
import time
from typing import Optional, Any, Dict, List

from llm_manager import ModelManager, GenerationConfig  # reuse existing client

from .schemas import (
    ExtractorConfig,
    ExtractionResult,
    ExtractedParameters,
    ComponentType,
    ExtractionStatus,
    Unit,
    ExtractionError,
)
from .prompts import build_full_prompt
from .response_parser import parse_extraction_output
from .engineering_checks import validate_extraction, EngineeringValidationReport
from .context_handler import ContextHandler, get_default_context_handler
from .component_registry import (
    get_required_parameters,
    is_supported_component,
    resolve_component_type,
    list_supported_components,
)
from .unit_converter import (
    extract_dimensions_from_text,
    create_parameter_value,
    Unit as UCUnit,
)

logger = logging.getLogger("parameter_extraction.extractor")


class ParameterExtractor:
    """LLM-based engineering parameter extractor."""

    def __init__(
        self,
        model_manager: Optional[ModelManager] = None,
        config: Optional[ExtractorConfig] = None,
        context_handler: Optional[ContextHandler] = None,
    ):
        self.model_manager = model_manager
        self.config = config or ExtractorConfig()
        self.context_handler = context_handler or get_default_context_handler()

        # Telemetry
        self._calls = 0
        self._llm_calls = 0
        self._cache_hits = 0
        self._errors = 0

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------
    def extract(
        self,
        user_input: str,
        session_id: str = "default",
        conversation_context: Optional[Dict[str, Any]] = None,
        force_llm: bool = False,
    ) -> ExtractionResult:
        """Extract engineering parameters from a natural-language query.

        Args:
            user_input: The user's natural-language component description.
            session_id: Conversation session identifier (for context tracking).
            conversation_context: Optional external context to merge.
            force_llm: If True, always call the LLM (bypass quick heuristics).

        Returns:
            ExtractionResult with validated ExtractedParameters or error info.
        """
        self._calls += 1
        start = time.perf_counter()

        # Empty input check
        if not user_input or not user_input.strip():
            self._errors += 1
            return ExtractionResult(
                success=False,
                parameters=None,
                error=self._make_error(
                    "empty_input",
                    "Empty input provided.",
                    recoverable=True,
                ),
                raw_input=user_input,
            )

        # Build context summary for the LLM prompt
        context_summary = None
        if self.config.enable_context_tracking:
            context_summary = self.context_handler.get_context_summary(session_id)
        if conversation_context:
            context_summary = {
                **(context_summary or {}),
                **conversation_context,
            }
        context_json = (
            json_dumps(context_summary) if context_summary else "{}"
        )

        # Call LLM for extraction
        llm_output = self._call_llm(user_input, context_json)
        if llm_output is None:
            self._errors += 1
            return ExtractionResult(
                success=False,
                parameters=None,
                error=self._make_error(
                    "inference_error",
                    "LLM inference failed or returned no output.",
                    recoverable=True,
                ),
                raw_input=user_input,
            )

        self._llm_calls += 1

        # Parse the LLM output
        result = parse_extraction_output(llm_output, user_input, model_name=self._model_name())
        if not result.success or result.parameters is None:
            self._errors += 1
            return result

        # Structural validation already done by Pydantic in parse_extraction_output
        # Now run engineering validation
        extracted = result.parameters
        required = get_required_parameters(extracted.component_type)
        eng_report = validate_extraction(extracted, required)

        # Attach engineering validation info
        if eng_report.errors:
            # If there are engineering errors, adjust status
            if extracted.status == ExtractionStatus.COMPLETE:
                extracted.status = ExtractionStatus.CONFLICT
            extracted.ambiguities.extend(eng_report.errors)

        if eng_report.warnings:
            extracted.assumptions.extend(eng_report.warnings)

        # Re-evaluate completeness
        missing = [p for p in required if p not in extracted.parameters]
        if missing:
            extracted.missing_parameters = list(
                dict.fromkeys(list(extracted.missing_parameters) + missing)
            )
            if extracted.status == ExtractionStatus.COMPLETE:
                extracted.status = ExtractionStatus.INCOMPLETE

        # Context-aware merge for follow-up queries
        if self.config.enable_context_tracking and extracted.component_type != ComponentType.UNSUPPORTED:
            extracted = self.context_handler.merge_with_context(session_id, extracted)

        latency_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "Parameter extraction | input=%r | component=%s | status=%s | "
            "missing=%s | eng_errors=%d | latency=%.1fms | llm_called=%s",
            user_input[:80],
            extracted.component_type,
            extracted.status,
            extracted.missing_parameters,
            len(eng_report.errors),
            latency_ms,
            llm_output is not None,
        )

        return ExtractionResult(
            success=True,
            parameters=extracted,
            error=None,
        )

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------
    def _call_llm(
        self,
        user_input: str,
        context_json: str,
    ) -> Optional[str]:
        """Call the LLM for parameter extraction.

        Returns the raw text response or None on failure.
        """
        if self.model_manager is None:
            logger.warning("No model manager available for parameter extraction.")
            return None

        prompt = build_full_prompt(user_input, context_json)

        gen_cfg = GenerationConfig(
            max_tokens=self.config.max_tokens,
            temperature=self.config.temperature,
            top_p=0.95,
            repeat_penalty=1.1,
            stop=self.config.stop_sequences,
        )

        try:
            result = self.model_manager.generate(prompt, gen_cfg)
        except Exception as exc:
            logger.warning("LLM generation failed: %s", exc)
            return None

        if result is None or "error" in result:
            logger.warning("LLM generation returned error: %s", result)
            return None

        # Extract text from result
        if "choices" in result:
            text = result["choices"][0].get("text", "")
        elif "content" in result:
            text = result.get("content", "")
        else:
            text = str(result)

        return text if text else None

    def _model_name(self) -> Optional[str]:
        if self.model_manager and self.model_manager.active_model:
            return self.model_manager.active_model
        return None

    @staticmethod
    def _make_error(
        error_type: str,
        message: str,
        recoverable: bool = True,
        details: Optional[Dict[str, Any]] = None,
    ) -> ExtractionError:
        return ExtractionError(
            error_type=error_type,
            message=message,
            recoverable=recoverable,
            details=details or {},
        )

    def get_stats(self) -> Dict[str, Any]:
        """Return extraction telemetry."""
        return {
            "total_calls": self._calls,
            "llm_calls": self._llm_calls,
            "cache_hits": self._cache_hits,
            "errors": self._errors,
            "model": self._model_name(),
        }


# ------------------------------------------------------------------
# Module-level convenience function
# ------------------------------------------------------------------
_default_extractor: Optional[ParameterExtractor] = None


def get_default_extractor(
    model_manager: Optional[ModelManager] = None,
) -> ParameterExtractor:
    """Return a singleton ParameterExtractor (lazy initialised)."""
    global _default_extractor
    if _default_extractor is None:
        _default_extractor = ParameterExtractor(model_manager=model_manager)
    return _default_extractor


def extract(
    user_input: str,
    session_id: str = "default",
    conversation_context: Optional[Dict[str, Any]] = None,
    model_manager: Optional[ModelManager] = None,
    force_llm: bool = False,
) -> ExtractionResult:
    """Convenience wrapper around ParameterExtractor.extract."""
    extractor = get_default_extractor(model_manager)
    return extractor.extract(
        user_input=user_input,
        session_id=session_id,
        conversation_context=conversation_context,
        force_llm=force_llm,
    )


def json_dumps(obj: Optional[Dict[str, Any]]) -> str:
    """Safe JSON dumps for context summary."""
    import json as _json
    if obj is None:
        return "{}"
    return _json.dumps(obj, default=str)
