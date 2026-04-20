"""Shared LLM call utilities for SpatialExplorer agents.

All agent LLM calls route through these helpers, which read API config
from environment variables and handle JSON extraction from responses.
"""
from __future__ import annotations

import json
import os
import re
import time


def _get_model() -> str:
    return os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")


_RETRYABLE_KEYWORDS = (
    "524", "timeout", "context canceled", "model_not_found",
    "no available channel", "rate_limit", "overloaded",
    "service_unavailable", "connection", "internal_server_error",
)


def _completion_with_retry(max_retries: int = 2, backoff: int = 30,
                           **kwargs):
    """Call litellm.completion with retry on transient API errors.

    Retries on 5xx / timeout / proxy errors.  Does NOT retry on 4xx
    (bad request, auth).
    """
    import litellm

    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return litellm.completion(**kwargs)
        except Exception as e:
            last_err = e
            err_str = str(e).lower()
            is_retryable = any(kw in err_str for kw in _RETRYABLE_KEYWORDS)
            if not is_retryable or attempt == max_retries:
                raise
            wait = backoff * (attempt + 1)  # 30s, 60s
            print(
                f"  [Retry] Transient API error, waiting {wait}s "
                f"before retry {attempt + 1}/{max_retries}: "
                f"{type(e).__name__}"
            )
            time.sleep(wait)
    raise last_err  # type: ignore[misc]


def llm_call(
    messages: list[dict],
    max_tokens: int = 2000,
    temperature: float = 0,
    system: str | None = None,
    agent: str | None = None,
) -> str:
    """Call LLM via litellm and return the response text.

    When ``agent`` is provided and the corresponding ``<AGENT>_MODEL``
    env var opts into GPT-5 (Phase 5 P1-2), the call is routed through
    ``gpt5_client.call_gpt5`` (OpenAI Responses API). Otherwise the
    call goes through litellm with ANTHROPIC_* env vars.
    """
    if agent:
        try:
            from spatial_explorer.agents.gpt5_client import (
                is_gpt5_enabled, call_gpt5,
            )
            if is_gpt5_enabled(agent):
                return call_gpt5(
                    messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
        except ImportError:
            pass  # gpt5_client or openai SDK missing → fall through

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

    resp = _completion_with_retry(**kwargs)
    return resp.choices[0].message.content.strip()


def llm_call_json(
    messages: list[dict],
    max_tokens: int = 2000,
    temperature: float = 0,
    agent: str | None = None,
) -> dict:
    """Call LLM and parse the response as JSON.

    Strips markdown code fences and extracts the JSON object.
    When ``agent`` opts into GPT-5 (Phase 5 P1-2), routes directly
    through ``gpt5_client.call_gpt5_json`` rather than the generic
    ``llm_call`` path; behaviour is identical but the dedicated JSON
    entry point stays live (not dead code).
    """
    if agent:
        try:
            from spatial_explorer.agents.gpt5_client import (
                is_gpt5_enabled, call_gpt5_json,
            )
            if is_gpt5_enabled(agent):
                return call_gpt5_json(
                    messages,
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
        except ImportError:
            pass  # gpt5_client or openai SDK missing → fall through

    text = llm_call(messages, max_tokens, temperature, agent=agent)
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
