"""Probe the gpt-image-2 endpoint: which sizes does it ACTUALLY support natively?

Honest capability test — sends a tiny prompt at several candidate sizes, polls the pending-aware
endpoint within a budget, and on success decodes the returned image to report its TRUE pixel
dimensions. No upscaling. Tells us whether native 2K is achievable from this API at all.
"""
from __future__ import annotations

import base64
import io
import os
import sys
import time
import uuid
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parent.parent
# SE_PROBE_ENV selects which env file to load (e.g. .env.adobe to probe the Adobe-group keys); default .env.local.
import os as _os  # noqa: E402
load_dotenv(REPO / _os.environ.get("SE_PROBE_ENV", ".env.local"), override=True)
sys.path.insert(0, str(REPO / "src"))

from spatial_explorer.bridges.image_bridge import (  # noqa: E402
    _load_image_pool, _post_image_once, _is_success, _is_pending,
)
from PIL import Image  # noqa: E402

CANDIDATES = ["2048x1365", "2048x2048", "2048x1152", "1792x1024", "1536x1024", "1024x1024", "auto"]
MODEL = os.getenv("SE_IMAGE_MODEL", "gpt-image-2")
WINDOW = float(os.getenv("SE_PROBE_WINDOW", "150"))
POLL = 6.0
PER_REQ = 90.0


def probe(size: str) -> str:
    import json
    pool = _load_image_pool()
    if not pool:
        return "NO POOL"
    prompt = "a colorful abstract geometric pattern, highly detailed, high resolution"
    payload = {"model": MODEL, "prompt": prompt, "n": 1, "size": size}
    q = os.getenv("SE_IMAGE_QUALITY")          # AZ group needs quality=high for 4K
    if q:
        payload["quality"] = q
    body = json.dumps(payload).encode()
    rid = uuid.uuid4().hex
    deadline = time.monotonic() + WINDOW
    ki = 0                       # rotate keys on gateway-busy so a 503 on one key tries another
    last = ""
    while time.monotonic() < deadline:
        provider = pool[ki % len(pool)]
        status, payload = _post_image_once(provider, body, rid, PER_REQ)
        if _is_success(status, payload):
            item = (payload.get("data") or [{}])[0]
            b64 = item.get("b64_json")
            url = item.get("url")
            if b64:
                im = Image.open(io.BytesIO(base64.b64decode(b64)))
                return f"OK  requested={size:>11}  -> ACTUAL {im.size[0]}x{im.size[1]}"
            if url:
                return f"OK  requested={size:>11}  -> url (skip-decode) {url[:50]}"
            return f"OK(no-image) requested={size}"
        if _is_pending(status, payload):
            time.sleep(POLL)
            continue
        if status in (502, 503, 504) or status < 0:          # gateway busy / transient → backoff + next key
            last = f"HTTP {status}"
            ki += 1
            time.sleep(8)
            continue
        err = (payload.get("error") or {})
        msg = str(err.get("message") or err.get("type") or payload)[:120]
        return f"REJECT requested={size:>11}  HTTP {status}  {msg}"        # 4xx = real param reject
    return f"TIMEOUT requested={size:>11} (last={last}; no result in {WINDOW:.0f}s)"


def main() -> None:
    sizes = sys.argv[1:] or CANDIDATES
    print(f"model={MODEL}  pool={len(_load_image_pool())} keys\n")
    for s in sizes:
        print(probe(s), flush=True)


if __name__ == "__main__":
    main()
