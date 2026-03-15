"""Claude API wrapper and prompt loading."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import anthropic

from jamie.config import get_config

logger = logging.getLogger(__name__)

PROMPTS_DIR = Path(__file__).parent / "prompts"

_client: anthropic.AsyncAnthropic | None = None


def get_client() -> anthropic.AsyncAnthropic:
    """Return the global Anthropic client singleton."""
    global _client
    if _client is None:
        config = get_config()
        _client = anthropic.AsyncAnthropic(api_key=config.ai.api_key)
    return _client


def load_prompt(name: str) -> str:
    """Load a prompt template from the prompts directory.

    Args:
        name: Prompt filename without extension (e.g., "review" loads "review.txt")
    """
    path = PROMPTS_DIR / f"{name}.txt"
    if not path.exists():
        raise FileNotFoundError(f"Prompt not found: {path}")
    return path.read_text().strip()


async def ask(
    prompt: str,
    *,
    system: str | None = None,
    model: str | None = None,
    max_tokens: int = 4096,
    temperature: float = 0.0,
) -> str:
    """Send a message to Claude and return the text response.

    Args:
        prompt: The user message.
        system: Optional system prompt override.
        model: Optional model override (defaults to config).
        max_tokens: Maximum tokens in the response.
        temperature: Sampling temperature.
    """
    config = get_config()
    client = get_client()

    messages: list[dict[str, Any]] = [{"role": "user", "content": prompt}]

    kwargs: dict[str, Any] = {
        "model": model or config.ai.model,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "messages": messages,
    }
    if system:
        kwargs["system"] = system

    logger.debug("Sending request to Claude (model=%s, tokens=%d)", kwargs["model"], max_tokens)

    response = await client.messages.create(**kwargs)

    text_parts = [block.text for block in response.content if block.type == "text"]
    return "\n".join(text_parts)


def reset_client() -> None:
    """Reset the client singleton (for testing)."""
    global _client
    _client = None
