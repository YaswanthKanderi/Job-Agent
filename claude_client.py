"""
Thin wrapper around the Anthropic SDK.
All Claude calls in the agent go through this module.
"""

from __future__ import annotations

import os
from anthropic import Anthropic


class ClaudeClient:
    def __init__(self, model: str = "claude-sonnet-4-6") -> None:
        api_key = os.environ.get("ANTHROPIC_API_KEY")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY not found. Copy .env.example to .env "
                "and set your key, or export it in your shell."
            )
        self.client = Anthropic(api_key=api_key)
        self.model = model

    def complete(
        self,
        prompt: str,
        *,
        system: str | None = None,
        max_tokens: int = 4000,
        temperature: float = 0.4,
    ) -> str:
        """Single-turn completion. Returns the assistant text."""
        kwargs = {
            "model": self.model,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "messages": [{"role": "user", "content": prompt}],
        }
        if system:
            kwargs["system"] = system

        response = self.client.messages.create(**kwargs)
        # Concatenate any text blocks Claude returns
        return "".join(
            block.text for block in response.content if getattr(block, "type", None) == "text"
        ).strip()
