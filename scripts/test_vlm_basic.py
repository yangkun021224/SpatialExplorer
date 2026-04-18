"""Task 4.2-a: verify Anthropic-proxy vision API availability.

Checks that the configured ANTHROPIC proxy supports image input via
litellm. A small PNG is synthesized (no external download), sent as a
base64-encoded vision message, and the response is printed.

Usage (PowerShell):
    cd F:\\Resource\\SpatialExplorer_Standalone
    $env:PYTHONUTF8 = "1"; $env:PYTHONPATH = "src;vendored"
    python scripts/test_vlm_basic.py

Pass criteria:
    * No exception during litellm.completion
    * Response text is non-empty
    * Response references the color/shape in the synthesized image
      (soft check; the main signal is "API accepted the image_url block")

If this script fails, Task 4.2 must pause and either swap vision provider
or adjust the proxy. Do NOT proceed to 4.2-b/c/d/e without this passing.
"""
from __future__ import annotations

import base64
import io
import json
import os
import sys
from pathlib import Path


def _load_env() -> None:
    """Load .env.local with override=True (same as run_agent.py).

    NOTE: must override pre-existing env vars; otherwise the parent shell's
    ANTHROPIC_* (e.g., the Claude Code proxy) wins and the test calls the
    wrong endpoint.
    """
    env_path = Path(__file__).resolve().parent.parent / ".env.local"
    if not env_path.exists():
        print(f"[vlm_test] WARNING: {env_path} not found")
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, val = line.partition("=")
        os.environ[key.strip()] = val.strip().strip('"').strip("'")
    if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
        os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]


def _make_test_image() -> bytes:
    """Create a small red square PNG (128x128) with text label."""
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        sys.stderr.write(
            "[vlm_test] FAIL: Pillow not installed. "
            "Run: pip install pillow\n"
        )
        sys.exit(2)

    img = Image.new("RGB", (128, 128), color=(220, 30, 40))  # red
    draw = ImageDraw.Draw(img)
    draw.rectangle([20, 20, 108, 108], outline=(255, 255, 255), width=4)
    draw.text((30, 50), "VLM TEST", fill=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _call_vision(png_bytes: bytes, model: str) -> dict:
    """Send png via litellm using OpenAI-compatible vision message format."""
    import litellm

    litellm.drop_params = True
    b64 = base64.b64encode(png_bytes).decode("ascii")

    messages = [
        {
            "role": "user",
            "content": [
                {
                    "type": "text",
                    "text": (
                        "Look at this image and answer in one sentence: "
                        "what is the dominant color and what text is visible?"
                    ),
                },
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/png;base64,{b64}"},
                },
            ],
        },
    ]

    kwargs: dict = dict(
        model=model,
        messages=messages,
        max_tokens=200,
        temperature=0,
    )
    if os.getenv("ANTHROPIC_BASE_URL"):
        kwargs["api_base"] = os.environ["ANTHROPIC_BASE_URL"]
    if os.getenv("ANTHROPIC_API_KEY"):
        kwargs["api_key"] = os.environ["ANTHROPIC_API_KEY"]

    resp = litellm.completion(**kwargs)
    content = resp.choices[0].message.content
    return {
        "ok": True,
        "content": content.strip() if content else "",
        "model": model,
    }


def main() -> int:
    _load_env()

    model = os.getenv("ANTHROPIC_MODEL", "claude-sonnet-4-6")
    base = os.getenv("ANTHROPIC_BASE_URL", "<default>")
    print(f"[vlm_test] model={model}  base_url={base}")

    print("[vlm_test] generating 128x128 test PNG ...")
    png = _make_test_image()
    print(f"[vlm_test] PNG bytes={len(png)}")

    print("[vlm_test] calling vision endpoint ...")
    try:
        result = _call_vision(png, model)
    except Exception as exc:
        print(f"[vlm_test] FAIL: {type(exc).__name__}: {exc}")
        return 1

    print("[vlm_test] response:")
    print(json.dumps(result, indent=2, ensure_ascii=False))

    txt = result.get("content", "").lower()
    soft_ok = any(k in txt for k in ("red", "vlm", "test", "square"))
    if not result.get("content"):
        print("[vlm_test] FAIL: empty response")
        return 1
    if not soft_ok:
        print(
            "[vlm_test] WARN: response did not mention red/vlm/test/square "
            "— API accepted image but may not have parsed it well. "
            "Proceeding (hard pass), but check the text above."
        )
    print("[vlm_test] PASS — vision API reachable and returned content.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
