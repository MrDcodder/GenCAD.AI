"""
Lightweight task router for Qwen 2.5 Coder 7B CAD behavior (Phase 1).

Routes user input to either:
  - "minor"  -> slim prompt, fast, no full CAD window (greetings, status, chit-chat)
  - "full"   -> full engineering system prompt + GBNF grammar (CAD generation)

This avoids running the whole model prompt window for minor tasks.

Usage:
    from router import TaskRouter
    router = TaskRouter("training/behavior_config.yaml")
    route = router.classify("Create a 100x80 plate")  # -> "full"
    route = router.classify("hello")                   # -> "minor"
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, Optional

import yaml


class TaskRouter:
    def __init__(self, config_path: str = "training/behavior_config.yaml"):
        self.config_path = Path(config_path)
        self.config: Dict[str, Any] = self._load_config()

    def _load_config(self) -> Dict[str, Any]:
        with self.config_path.open("r", encoding="utf-8") as fh:
            return yaml.safe_load(fh)

    def classify(self, user_input: str) -> str:
        """Return 'minor' or 'full' based on configured keyword rules."""
        routing = self.config.get("routing", {})
        if not routing.get("enable", True):
            return routing.get("default_route", "full")

        text = user_input.lower().strip()

        minor_keywords = routing.get("minor_keywords", [])
        full_keywords = routing.get("full_cad_keywords", [])

        # Exact/whole-word match for minor greetings first
        for kw in minor_keywords:
            if re.search(rf"\b{re.escape(kw.lower())}\b", text):
                # If it ALSO contains a full-CAD keyword, prefer full (user wants CAD)
                if any(fk in text for fk in full_keywords):
                    return "full"
                return "minor"

        # Any full-CAD keyword -> full pipeline
        for kw in full_keywords:
            if kw.lower() in text:
                return "full"

        return routing.get("default_route", "full")

    def get_system_prompt(self, route: str) -> str:
        if route == "minor":
            return self.config.get("minor_system_prompt", "")
        return self.config.get("full_system_prompt", "")

    def get_generation_config(self) -> Dict[str, Any]:
        return self.config.get("generation", {})

    def get_few_shot(self) -> str:
        examples = self.config.get("few_shot_examples", [])
        if not examples:
            return ""
        blocks = []
        for ex in examples:
            blocks.append(f"User: {ex['input']}\nAssistant: {ex['output']}")
        return "\n\n".join(blocks)


def quick_route(user_input: str, config_path: str = "training/behavior_config.yaml") -> str:
    router = TaskRouter(config_path)
    return router.classify(user_input)


if __name__ == "__main__":
    import sys

    router = TaskRouter()
    tests = [
        "hello",
        "hi there",
        "Create a 100x80x6 mm plate with four holes",
        "Make a shaft 20mm diameter 150mm long",
        "what can you do?",
        "Design a bracket with mounting holes",
        "thanks",
        "ping",
    ]
    for t in tests:
        print(f"{router.classify(t):>6}  | {t}")
