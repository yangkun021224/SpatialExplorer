"""gpt-image-2 image-generation bridge (Phase 5 — predictive visualization).

Generates an AI image from a text prompt via the OpenAI-compatible
``/v1/images/generations`` endpoint, with a 3-key failover pool
(``SE_IMAGE_API_<n>_BASE`` / ``SE_IMAGE_API_<n>_KEY``). Stdlib-only (urllib),
no new dependency.

Contract: NEVER raises — always returns a status dict. The caller treats image
generation as best-effort and must never let it block the pipeline.

IMPORTANT (scientific honesty): the output is an AI-GENERATED conceptual /
illustrative figure, NOT a data-derived plot and NOT a validated prediction.
Callers must label it as such. The product's real, data-grounded figures are
the matplotlib outputs produced by each function's adapter.
"""

from __future__ import annotations

import base64
import json
import os
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


def _load_image_pool() -> list[dict]:
    """Ordered SE_IMAGE_API_<n>_BASE/_KEY pool (n = 1..N)."""
    pool: list[dict] = []
    i = 1
    while True:
        base = os.getenv(f"SE_IMAGE_API_{i}_BASE")
        key = os.getenv(f"SE_IMAGE_API_{i}_KEY")
        if not base or not key:
            break
        pool.append({"base": base.rstrip("/"), "key": key})
        i += 1
    return pool


def _save_image(out_path: Path, *, b64: str | None, url: str | None, timeout: int) -> bool:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if b64:
        out_path.write_bytes(base64.b64decode(b64))
        return True
    if url:
        with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310
            out_path.write_bytes(r.read())
        return True
    return False


def generate_image(
    prompt: str,
    *,
    out_path: str | Path,
    size: str = "1024x1024",
    model: str | None = None,
    timeout: int = 180,
    max_retries_per_key: int = 1,
) -> dict[str, Any]:
    """Generate an image; save to out_path. Never raises.

    Returns ``{"status": "ok"|"fail", "path"?, "revised_prompt"?, "model"?,
    "error"?, "attempts"?}``.
    """
    model = model or os.getenv("SE_IMAGE_MODEL", "gpt-image-2")
    out_path = Path(out_path)
    pool = _load_image_pool()
    if not pool:
        return {"status": "fail", "error": "no SE_IMAGE_API_<n> pool configured"}

    body = json.dumps(
        {"model": model, "prompt": str(prompt)[:4000], "n": 1, "size": size}
    ).encode("utf-8")
    errors: list[str] = []
    attempts = 0
    for provider in pool:
        for _ in range(max_retries_per_key + 1):
            attempts += 1
            try:
                req = urllib.request.Request(
                    f"{provider['base']}/v1/images/generations",
                    data=body,
                    headers={
                        "Authorization": f"Bearer {provider['key']}",
                        "Content-Type": "application/json",
                    },
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                    payload = json.loads(resp.read())
                item = (payload.get("data") or [{}])[0]
                if _save_image(out_path, b64=item.get("b64_json"), url=item.get("url"), timeout=timeout):
                    return {
                        "status": "ok",
                        "path": str(out_path),
                        "revised_prompt": item.get("revised_prompt", ""),
                        "model": model,
                        "attempts": attempts,
                    }
                errors.append("response had no b64_json/url")
            except urllib.error.HTTPError as e:
                errors.append(f"HTTP {e.code}")
                # 4xx (auth/quota for this key) -> next key; transient 5xx -> retry then next
                if e.code < 500:
                    break
            except Exception as e:  # noqa: BLE001
                errors.append(f"{type(e).__name__}: {str(e)[:80]}")
            time.sleep(1.0)
    return {"status": "fail", "error": "; ".join(errors[:4]), "attempts": attempts}
