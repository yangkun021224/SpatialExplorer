#!/usr/bin/env python3
"""Phase 5 P1-2 — probe GPT-5 via two transports.

Run once from PowerShell before implementing P1-2 (Planner/Moderator
GPT-5 swap). The output of the two branches decides the implementation
path:

  - Path A (litellm)        OK -> route planner/moderator via litellm;
                                 only tweak `_completion_with_retry`.
  - Path B (openai SDK)     OK -> wrap in a thin gpt5_client and select
                                 via env var; keep litellm for claude.
  - Both FAIL               -> shelve P1-2, log as tech debt.

Usage::

    $env:PYTHONUTF8 = "1"
    $env:PYTHONPATH = "src;vendored"
    $env:OPENAI_API_KEY = "<sk-...>"
    python -u scripts/_probe_gpt5.py

The script never raises; both paths are guarded by try/except and print
timing + reply/error. Copy the printed lines to the conversation when
reporting back.
"""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path


# Try .env.local first (covers the case where users have only populated
# ANTHROPIC_AUTH_TOKEN for the flashapi proxy — same key works for OpenAI
# path since flashapi is a unified gateway).
try:
    from dotenv import load_dotenv
    load_dotenv(Path(__file__).resolve().parent.parent / ".env.local", override=False)
except ImportError:
    pass

# Fallbacks: OPENAI_API_KEY > ANTHROPIC_AUTH_TOKEN > ANTHROPIC_API_KEY
_resolved_key = (
    os.environ.get("OPENAI_API_KEY")
    or os.environ.get("ANTHROPIC_AUTH_TOKEN")
    or os.environ.get("ANTHROPIC_API_KEY")
    or ""
)
if _resolved_key and not os.environ.get("OPENAI_API_KEY"):
    os.environ["OPENAI_API_KEY"] = _resolved_key
    print(f"[probe] Using fallback key from ANTHROPIC env var "
          f"(first 6 chars: {_resolved_key[:6]}...)")

API_BASE = os.environ.get("OPENAI_API_BASE", "https://ai.flashapi.top/v1")
MODEL_ID = os.environ.get("GPT5_MODEL", "gpt-5")
PROMPT = "Reply with exactly the word PONG (uppercase, no punctuation)."


def _probe_litellm() -> None:
    """Path A — route Responses-API style call through litellm."""
    print("\n=== Path A: litellm.completion(model='openai/gpt-5') ===")
    t0 = time.time()
    try:
        import litellm

        r = litellm.completion(
            model=f"openai/{MODEL_ID}",
            api_base=API_BASE,
            api_key=os.environ.get("OPENAI_API_KEY", ""),
            messages=[{"role": "user", "content": PROMPT}],
            extra_body={"reasoning": {"effort": "high"}},
            timeout=60,
        )
        content = r.choices[0].message.content
        print(f"[litellm] OK {time.time() - t0:.2f}s reply={content!r}")
    except Exception as e:
        print(f"[litellm] FAIL {type(e).__name__}: {e}")


def _probe_openai_responses() -> None:
    """Path B — use openai SDK Responses API directly."""
    print("\n=== Path B: openai.responses.create(model='gpt-5') ===")
    t0 = time.time()
    try:
        from openai import OpenAI

        cli = OpenAI(
            api_key=os.environ.get("OPENAI_API_KEY", ""),
            base_url=API_BASE,
        )
        r = cli.responses.create(
            model=MODEL_ID,
            input=PROMPT,
            reasoning={"effort": "high"},
        )
        out = getattr(r, "output_text", None) or str(r)
        print(f"[openai-responses] OK {time.time() - t0:.2f}s reply={out!r}")
    except Exception as e:
        print(f"[openai-responses] FAIL {type(e).__name__}: {e}")


def _probe_openai_chat() -> None:
    """Path C — fallback Chat Completions via openai SDK (diagnostic only)."""
    print("\n=== Path C: openai.chat.completions.create(model='gpt-5') ===")
    t0 = time.time()
    try:
        from openai import OpenAI

        cli = OpenAI(
            api_key=os.environ.get("OPENAI_API_KEY", ""),
            base_url=API_BASE,
        )
        r = cli.chat.completions.create(
            model=MODEL_ID,
            messages=[{"role": "user", "content": PROMPT}],
            timeout=60,
        )
        print(
            f"[openai-chat] OK {time.time() - t0:.2f}s "
            f"reply={r.choices[0].message.content!r}"
        )
    except Exception as e:
        print(f"[openai-chat] FAIL {type(e).__name__}: {e}")


def main() -> int:
    if not os.environ.get("OPENAI_API_KEY"):
        print("WARNING: OPENAI_API_KEY not set — probes will likely fail on auth")
    print(f"API base: {API_BASE}")
    print(f"Model:    {MODEL_ID}")

    _probe_litellm()
    _probe_openai_responses()
    _probe_openai_chat()

    print(
        "\nReport lines starting with [litellm], [openai-responses], "
        "[openai-chat] back to the conversation to decide P1-2 implementation "
        "path."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
