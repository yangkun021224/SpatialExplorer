"""GPT-5 client wrapping the OpenAI Responses API (Phase 5 P1-2).

Transport decision came from probing three paths against the proxy
(scripts/_probe_gpt5.py):

  - Path A (litellm.completion)            FAIL  — empty stream via proxy
  - Path B (openai.responses.create)       OK
  - Path C (openai.chat.completions)       FAIL  — AttributeError on response

GPT-5 calls go through ``openai.OpenAI().responses.create`` directly;
we cannot reuse ``litellm`` for this path. Claude calls continue to route
through ``llm_utils._completion_with_retry`` unchanged.

Endpoint
--------
Default base URL and model are baked for the current flashapi proxy
(``wire_api=responses``, ``requires_openai_auth=true``, model alias
``gpt-5.4`` on provider ``sandain_gpt_5_4``). Override via
``OPENAI_API_BASE`` / ``GPT5_MODEL`` in .env.local when the proxy moves.

Usage gate
----------
An agent opts into GPT-5 by setting the appropriate env var::

    PLANNER_MODEL=gpt-5-codex    # routes PlannerAgent LLM calls
    MODERATOR_MODEL=gpt-5-codex  # routes ModeratorAgent LLM calls

``is_gpt5_enabled`` matches any value starting with ``gpt-5`` (so plain
``gpt-5`` / ``gpt-5-codex`` / future variants all trigger the GPT-5
path). When unset the caller falls back to its existing litellm path.
``VLM_MODEL`` is deliberately NOT in this list — VLM visual precision is
Claude-tuned and swapping it needs its own ablation.
"""
from __future__ import annotations

import os
import time

_DEFAULT_MODEL = "gpt-5.4"
# flashapi /v1, OpenAI-shaped Responses API (provider sandain_gpt_5_4).
# Override with OPENAI_API_BASE or GPT5_MODEL in .env.local if the endpoint moves.
_DEFAULT_BASE_URL = "https://ai.flashapi.top/v1"
_DEFAULT_REASONING_EFFORT = "high"
_DEFAULT_TIMEOUT = 120

# Reasoning overhead budget — at effort='high', GPT-5 reasoning tokens can
# easily consume 1000-2000 tokens of the total max_output_tokens budget
# before the model emits any visible text. Callers written for Chat
# Completions pass max_tokens sized only for the final answer (e.g.
# moderator passes 600), which starves the output. We add headroom so
# reasoning + visible-text both fit.
_REASONING_HEADROOM = {
    "minimal": 256,
    "low": 512,
    "medium": 1024,
    "high": 2048,
}
_MIN_OUTPUT_FLOOR = 1024

_RETRYABLE_KEYWORDS = (
    "524", "timeout", "context canceled", "rate_limit",
    "overloaded", "service_unavailable", "connection",
    "internal_server_error",
)


def is_gpt5_enabled(agent_name: str) -> bool:
    """Check whether a named agent should route LLM calls to GPT-5.

    ``agent_name`` is matched case-insensitively against
    ``<AGENT_NAME_UPPER>_MODEL``. Any value starting with ``gpt-5``
    enables the GPT-5 path.
    """
    if not agent_name:
        return False
    env_key = f"{agent_name.upper()}_MODEL"
    val = (os.environ.get(env_key, "") or "").strip().lower()
    return val.startswith("gpt-5")


def _resolve_key() -> str:
    """Pick the API key for the flashapi proxy.

    Order: OPENAI_API_KEY > ANTHROPIC_AUTH_TOKEN > ANTHROPIC_API_KEY.
    Flashapi accepts any of them for the Responses endpoint since it's a
    unified gateway.
    """
    return (
        os.environ.get("OPENAI_API_KEY")
        or os.environ.get("ANTHROPIC_AUTH_TOKEN")
        or os.environ.get("ANTHROPIC_API_KEY")
        or ""
    )


def _resolve_base_url() -> str:
    """Pick the OpenAI-compatible base URL.

    Note we deliberately do NOT fall back to ``ANTHROPIC_BASE_URL`` — that
    env var typically points at the anthropic-shaped endpoint
    (``https://ai.flashapi.top`` without ``/v1``), which 401s when hit via
    the Responses API.
    """
    explicit = (os.environ.get("OPENAI_API_BASE") or "").strip()
    if explicit:
        return explicit.rstrip("/")
    return _DEFAULT_BASE_URL


def call_gpt5(
    messages: list[dict],
    max_tokens: int = 2000,
    temperature: float = 0,  # kept for interface parity; Responses API ignores
    reasoning_effort: str | None = None,
    model: str | None = None,
    timeout: int = _DEFAULT_TIMEOUT,
    max_retries: int = 2,
    backoff: int = 15,
) -> str:
    """Call GPT-5 via OpenAI Responses API and return response text.

    Accepts a chat-style ``messages`` list and flattens it to a single
    ``input`` string, since the Responses API does not take role-tagged
    turns the same way Chat Completions does. System content is folded
    as a leading ``[SYSTEM]`` block.
    """
    try:
        from openai import OpenAI
    except ImportError as e:
        raise RuntimeError(
            "gpt5_client requires the 'openai' package. Install with "
            "`pip install openai`."
        ) from e

    key = _resolve_key()
    if not key:
        raise RuntimeError(
            "No API key available for GPT-5. Set OPENAI_API_KEY or "
            "ANTHROPIC_AUTH_TOKEN."
        )

    model = model or os.environ.get("GPT5_MODEL", _DEFAULT_MODEL)
    effort = reasoning_effort or os.environ.get(
        "GPT5_REASONING_EFFORT", _DEFAULT_REASONING_EFFORT
    )

    input_text = _flatten_messages(messages)

    # Budget reasoning tokens on top of caller's requested output size.
    headroom = _REASONING_HEADROOM.get(effort, 1024)
    effective_max = max(max_tokens + headroom, _MIN_OUTPUT_FLOOR)

    base_url = _resolve_base_url()
    client = OpenAI(api_key=key, base_url=base_url)

    last_err: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            if attempt == 0:
                print(
                    f"  [gpt5] routing via responses API "
                    f"(model={model!r}, effort={effort!r}, "
                    f"max_output_tokens={effective_max})"
                )
            resp = client.responses.create(
                model=model,
                input=input_text,
                reasoning={"effort": effort},
                max_output_tokens=effective_max,
                timeout=timeout,
            )
            text = (getattr(resp, "output_text", None) or "").strip()
            if text:
                return text
            # Empty output_text: probe status/incomplete_details so caller
            # gets a retryable signal instead of a stringified Response repr.
            status = getattr(resp, "status", "")
            incomplete = getattr(resp, "incomplete_details", None)
            reason = getattr(incomplete, "reason", "") if incomplete else ""
            raise RuntimeError(
                f"GPT-5 returned empty output (status={status!r}, "
                f"reason={reason!r}, max_output_tokens={effective_max})"
            )
        except Exception as e:
            last_err = e
            err_str = str(e).lower()
            is_retryable = any(kw in err_str for kw in _RETRYABLE_KEYWORDS)
            if not is_retryable or attempt == max_retries:
                raise
            wait = backoff * (attempt + 1)
            print(
                f"  [GPT5 Retry] {type(e).__name__}: waiting {wait}s "
                f"before retry {attempt + 1}/{max_retries}"
            )
            time.sleep(wait)
    raise last_err  # pragma: no cover


def call_gpt5_json(
    messages: list[dict],
    max_tokens: int = 2000,
    temperature: float = 0,
    reasoning_effort: str | None = None,
) -> dict:
    """Call GPT-5 and parse the response as JSON.

    Uses the same ``_extract_json`` helper as ``llm_utils`` so callers
    get identical handling of code fences / wrapper text.
    """
    from spatial_explorer.agents.llm_utils import _extract_json

    text = call_gpt5(
        messages,
        max_tokens=max_tokens,
        temperature=temperature,
        reasoning_effort=reasoning_effort,
    )
    return _extract_json(text)


def _flatten_messages(messages: list[dict]) -> str:
    """Turn chat-style messages into a single Responses API input string."""
    if not messages:
        return ""
    if len(messages) == 1 and messages[0].get("role") in (None, "user"):
        return str(messages[0].get("content", ""))
    parts: list[str] = []
    for m in messages:
        role = (m.get("role") or "user").lower()
        content = str(m.get("content", "")).strip()
        if not content:
            continue
        tag = {"system": "[SYSTEM]", "user": "[USER]",
               "assistant": "[ASSISTANT]"}.get(role, f"[{role.upper()}]")
        parts.append(f"{tag}\n{content}")
    return "\n\n".join(parts)
