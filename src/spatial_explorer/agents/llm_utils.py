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
    return os.getenv("ANTHROPIC_MODEL", os.getenv("OPENAI_MODEL", "gpt-5.6-sol"))


def _litellm_model(model: str | None) -> str | None:
    """Route the custom OpenAI-compatible model through LiteLLM's OpenAI adapter."""
    if model and model == "gpt-5.6-sol":
        return "openai/gpt-5.6-sol"
    return model


_RETRYABLE_KEYWORDS = (
    # HTTP 5xx
    "500", "502", "503", "504", "524",
    "internal_server_error", "bad_gateway", "badgateway",
    "service_unavailable", "gateway_timeout", "gatewaytimeout",
    # Cloudflare / Anthropic-specific
    "overloaded", "rate_limit", "no available channel",
    "model_not_found", "context canceled",
    # litellm exception class name fragments
    "apiconnection", "api_connection", "connectionerror",
    "internalservererror", "bad_response_status",
    # Generic transport
    "connection", "timeout", "timed out", "reset by peer",
    "remote disconnected", "max retries exceeded",
    # Provider returned a syntactically valid response with no text.
    "empty message.content", "emptyllmresponseerror",
)

# Provider-side bot / client detection. Same upstream model behind a different
# proxy will accept the request, so these MUST fail over to the next provider —
# but retrying the SAME provider is pointless, so they never trigger a backoff
# cycle (see _completion_with_retry). A common shape is a 400 BadRequestError
# whose body says the client looks non-standard (Chinese-proxy gateways).
_FAILOVER_ONLY_KEYWORDS = (
    "客户端存在异常",      # "abnormal client detected"
    "标准 claude code",    # "use the standard Claude Code client"
    "client error",
)


class EmptyLLMResponseError(RuntimeError):
    """Provider returned a completion choice with empty message content."""


def _load_provider_pool(provider_start: int | None = None) -> list[dict]:
    """Build the ordered API-provider pool from SE_API_<n>_BASE/_KEY env vars.

    Providers are numbered 1..N in .env.local. ``SE_API_PROVIDER_START``
    (0-based) rotates the pool so each parallel run can start on a different
    provider while still being able to fail over to all the others.

    Returns a list of ``{"base", "key", "label"}`` dicts. Falls back to a
    single provider built from ANTHROPIC_BASE_URL / ANTHROPIC_API_KEY when no
    SE_API_* pool is configured (preserves legacy single-provider behaviour).
    """
    if os.getenv("SE_API_DISABLE_POOL", "").strip().lower() in {"1", "true", "yes", "on"}:
        base = os.getenv("ANTHROPIC_BASE_URL")
        key = os.getenv("ANTHROPIC_API_KEY")
        return [{"base": base, "key": key, "label": base}] if base and key else []

    pool: list[dict] = []
    i = 1
    while True:
        base = os.getenv(f"SE_API_{i}_BASE")
        key = os.getenv(f"SE_API_{i}_KEY")
        if not base or not key:
            break
        pool.append({"base": base, "key": key, "label": base})
        i += 1

    if not pool:
        base = os.getenv("ANTHROPIC_BASE_URL")
        key = os.getenv("ANTHROPIC_API_KEY")
        if base and key:
            pool.append({"base": base, "key": key, "label": base})
        return pool

    # Rotate so different processes/threads start on different providers.
    # Callers that run in parallel should pass provider_start explicitly instead
    # of mutating process-wide environment variables.
    if provider_start is None:
        try:
            start = int(os.getenv("SE_API_PROVIDER_START", "0")) % len(pool)
        except ValueError:
            start = 0
    else:
        start = int(provider_start) % len(pool)
    if start:
        pool = pool[start:] + pool[:start]
    return pool


def _stream_min_chars() -> int | None:
    """Prompt size (characters) from which a call is streamed; None = never.

    With reasoning_effort=xhigh a ~32,000-character prompt took 97 s to answer unstreamed on 2026-09-28, right at
    the gateway's ~100 s cut-off (HTTP 524 twice in the D1 end-to-end run); streamed, the first bytes came at 46 s.
    Streaming only changes how the answer arrives, not what is generated. Short calls keep the plain path.
    SE_LLM_STREAM_MIN_CHARS overrides the 20,000 default; "off" disables streaming.
    """
    raw = os.getenv("SE_LLM_STREAM_MIN_CHARS", "20000").strip().lower()
    if raw in {"off", "none", "disable", "disabled"}:
        return None
    try:
        return int(raw)
    except ValueError:
        return 20000


def _prompt_chars(messages) -> int:
    total = 0
    for m in messages or []:
        content = m.get("content") if isinstance(m, dict) else None
        if isinstance(content, str):
            total += len(content)
        elif isinstance(content, list):   # multimodal parts: count the text parts
            total += sum(len(str(part.get("text", ""))) for part in content if isinstance(part, dict))
    return total


def _complete(litellm, call_kwargs: dict, stream: bool):
    """One provider attempt. A streamed answer is rebuilt into the same response shape as an unstreamed one; if the
    stream breaks midway the exception propagates, so the partial text is discarded and the caller fails over."""
    if not stream:
        return litellm.completion(**call_kwargs)
    chunks = list(litellm.completion(stream=True, **call_kwargs))
    resp = litellm.stream_chunk_builder(chunks, messages=call_kwargs.get("messages"))
    if resp is None:
        raise EmptyLLMResponseError("empty message.content (stream produced no chunks)")
    return resp


def _completion_with_retry(
    max_retries: int = 4,
    backoff: int = 30,
    provider_start: int | None = None,
    **kwargs,
):
    """Call litellm.completion with multi-provider failover + retry.

    On a transient error (5xx / proxy / connection / timeout) the call
    immediately fails over to the NEXT provider in the pool (no wait). Only
    after every provider in the pool has failed within a cycle do we back off
    (30s, 60s, …) and start another cycle, up to *max_retries* cycles. Does
    NOT retry/fail-over on 4xx (bad request, auth) — those re-raise at once.

    The provider pool comes from SE_API_<n>_BASE/_KEY (see _load_provider_pool).
    Any api_base/api_key the caller passed in kwargs is overridden per attempt.
    """
    # The process inherits the machine's proxy settings exactly as configured; nothing here reads,
    # removes or overrides a proxy variable (a helper that dropped a socks ALL_PROXY when socksio
    # was missing was removed on 2026-09-25 -- socksio is installed, so httpx uses it as set).
    import litellm

    pool = _load_provider_pool(provider_start=provider_start)
    if "model" in kwargs:
        kwargs["model"] = _litellm_model(kwargs.get("model"))
    reasoning_effort = (
        os.getenv("OPENAI_REASONING_EFFORT")
        or os.getenv("ANTHROPIC_REASONING_EFFORT")
    )
    if reasoning_effort and "reasoning_effort" not in kwargs:
        kwargs["reasoning_effort"] = reasoning_effort
    # Strip caller-supplied creds; we inject per-provider below.
    kwargs.pop("api_base", None)
    kwargs.pop("api_key", None)

    threshold = _stream_min_chars()
    n_chars = _prompt_chars(kwargs.get("messages"))
    stream = threshold is not None and n_chars >= threshold
    if stream:
        print(f"  [LLM] long prompt ({n_chars} chars): streaming the answer")

    if not pool:
        # No provider configured anywhere — let litellm read its own env.
        return _complete(litellm, kwargs, stream)

    last_err: Exception | None = None
    for cycle in range(max_retries + 1):
        cycle_had_retryable = False  # did any provider give a wait-worthy error?
        for p_idx, provider in enumerate(pool):
            call_kwargs = dict(kwargs)
            call_kwargs["api_base"] = provider["base"]
            call_kwargs["api_key"] = provider["key"]
            try:
                resp = _complete(litellm, call_kwargs, stream)
                choice = resp.choices[0]
                content = getattr(choice.message, "content", None)
                if content is None or not str(content).strip():
                    # A thinking-enabled upstream can spend the ENTIRE max_tokens
                    # budget on internal reasoning and get cut off
                    # (finish_reason="length") before emitting any visible
                    # content. That is not a provider failure — the request just
                    # needs a larger budget. Escalate max_tokens on the SAME
                    # provider before treating it as empty / failing over.
                    finish = getattr(choice, "finish_reason", None)
                    if finish == "length":
                        for bump in (4000, 8000, 16000):
                            if int(call_kwargs.get("max_tokens") or 0) >= bump:
                                continue
                            retry_kwargs = dict(call_kwargs)
                            retry_kwargs["max_tokens"] = bump
                            resp = _complete(litellm, retry_kwargs, stream)
                            choice = resp.choices[0]
                            content = getattr(choice.message, "content", None)
                            if content is not None and str(content).strip():
                                return resp
                    raise EmptyLLMResponseError(
                        f"empty message.content (finish_reason={finish})"
                    )
                return resp
            except Exception as e:
                last_err = e
                err_str = (str(e) + " " + type(e).__name__).lower()
                is_failover_only = any(kw in err_str for kw in _FAILOVER_ONLY_KEYWORDS)
                is_retryable = any(kw in err_str for kw in _RETRYABLE_KEYWORDS)
                if not (is_failover_only or is_retryable):
                    raise  # genuine 4xx / auth — don't waste other providers
                if not is_failover_only:
                    cycle_had_retryable = True
                # A plain call that the gateway cut off (HTTP 524, ~100 s) is long-running whatever its prompt size:
                # on 2026-09-28 the step-5 interpretation (a ~2,000-character prompt at reasoning_effort=xhigh) hit it
                # in D1. The next attempts at this request stream, which keeps the connection alive.
                if not stream and ("524" in err_str or "timeout" in err_str or "timed out" in err_str):
                    stream = True
                    print("  [LLM] gateway timed out on a plain call: the next attempt streams this request")
                kind = "bot-detect" if is_failover_only else type(e).__name__
                more_providers = p_idx < len(pool) - 1
                if more_providers:
                    nxt = pool[p_idx + 1]["label"]
                    print(
                        f"  [Failover] {provider['label']} failed "
                        f"({kind}: {str(e)[:70]}) → trying {nxt}"
                    )
                    continue  # immediate failover, no wait
                # End of pool this cycle. Only back off if some provider gave a
                # transient (recoverable) error — pure bot-detection won't heal
                # by waiting, so re-raise instead of sleeping pointlessly.
                if cycle == max_retries or not cycle_had_retryable:
                    raise
                wait = backoff * (cycle + 1)  # 30s, 60s, 90s, 120s
                print(
                    f"  [Retry] All {len(pool)} providers failed, waiting {wait}s "
                    f"before cycle {cycle + 1}/{max_retries}: "
                    f"{type(e).__name__}: {str(e)[:80]}"
                )
                time.sleep(wait)
    raise last_err  # type: ignore[misc]


def llm_call(
    messages: list[dict],
    max_tokens: int = 2000,
    temperature: float = 0,
    system: str | None = None,
    model: str | None = None,
    provider_start: int | None = None,
) -> str:
    """Call LLM via litellm and return the response text."""
    import litellm
    litellm.drop_params = True

    kwargs = dict(
        model=model or _get_model(),
        messages=messages,
        max_tokens=max_tokens,
        temperature=temperature,
    )
    reasoning_effort = (
        os.getenv("OPENAI_REASONING_EFFORT")
        or os.getenv("ANTHROPIC_REASONING_EFFORT")
    )
    if reasoning_effort:
        kwargs["reasoning_effort"] = reasoning_effort

    base_url = os.getenv("ANTHROPIC_BASE_URL")
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if base_url:
        kwargs["api_base"] = base_url
    if api_key:
        kwargs["api_key"] = api_key

    resp = _completion_with_retry(provider_start=provider_start, **kwargs)
    content = resp.choices[0].message.content
    if content is None:
        return ""
    return str(content).strip()


def llm_call_json(
    messages: list[dict],
    max_tokens: int = 2000,
    temperature: float = 0,
    model: str | None = None,
    provider_start: int | None = None,
) -> dict:
    """Call LLM and parse the response as JSON.

    Strips markdown code fences and extracts the JSON object.
    """
    text = llm_call(
        messages,
        max_tokens,
        temperature,
        model=model,
        provider_start=provider_start,
    )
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
