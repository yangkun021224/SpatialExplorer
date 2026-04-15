"""Shared LLM call utilities for SpatialExplorer agents.

All agent LLM calls route through these helpers, which read API config
from environment variables and handle JSON extraction from responses.
"""
from __future__ import annotations

import json
import os
import re


def _get_model() -> str:
    return os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")


def llm_call(
    messages: list[dict],
    max_tokens: int = 2000,
    temperature: float = 0,
    system: str | None = None,
) -> str:
    """Call LLM via litellm and return the response text.

    Reads ANTHROPIC_API_KEY, ANTHROPIC_BASE_URL, ANTHROPIC_MODEL from env.
    """
    import litellm
    litellm.drop_params = True

    model = _get_model()
    kwargs = dict(
        model=model,
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    base_url = os.getenv("ANTHROPIC_BASE_URL")
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if base_url:
        kwargs["api_base"] = base_url
    if api_key:
        kwargs["api_key"] = api_key

    resp = litellm.completion(**kwargs)
    return resp.choices[0].message.content.strip()


def llm_call_json(
    messages: list[dict],
    max_tokens: int = 2000,
    temperature: float = 0,
) -> dict:
    """Call LLM and parse the response as JSON.

    Strips markdown code fences and extracts the JSON object.
    """
    text = llm_call(messages, max_tokens, temperature)
    return _extract_json(text)


def _extract_json(text: str) -> dict:
    """Extract a JSON object from LLM response text."""
    if not text:
        return {}

    # Strip markdown code fences
    cleaned = re.sub(r"^```(?:json)?\s*\n?", "", text.strip())
    cleaned = re.sub(r"\n?```\s*$", "", cleaned)
    cleaned = cleaned.strip()

    # Try direct parse
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        pass

    # Find outermost { ... } or [ ... ]
    for open_ch, close_ch in [("{", "}"), ("[", "]")]:
        first = cleaned.find(open_ch)
        last = cleaned.rfind(close_ch)
        if first != -1 and last > first:
            try:
                return json.loads(cleaned[first:last + 1])
            except json.JSONDecodeError:
                continue

    return {"_raw": text}
