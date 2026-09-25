"""gpt-image-2 image-generation bridge (Phase 5 — predictive visualization).

Generates an AI image from a text prompt via the OpenAI-compatible
``/v1/images/generations`` endpoint, with an N-key failover pool
(``SE_IMAGE_API_<n>_BASE`` / ``SE_IMAGE_API_<n>_KEY``). Stdlib-only (urllib),
no new dependency.

Contract: NEVER raises — always returns a status dict. The caller treats image
generation as best-effort and must never let it block the pipeline.

Two render paths, selected by SE_IMAGE_PENDING_AWARE (default OFF -> legacy):
  * legacy  — original single-shot POST (kept as the always-available fallback).
  * pending-aware — for endpoints that return HTTP 202 / ``image_task_pending``
    while still generating: polls the SAME task (fixed body + X-Client-Request-ID)
    within a wait window, with gateway-5xx backoff and b64-or-url success.
    With SE_IMAGE_TASK_POLL=1 a 202 that carries a task ``id`` is followed the way the
    ccgoai gateway documents it instead (GET /v1/images/tasks/{id} until 'succeeded',
    then GET its result_url for the image bytes). Off by default (2026-09-25).
ALL endpoint-specific tuning (size, wait window, poll interval, the flag itself)
is read from env (.env.local) so swapping the API needs NO code change and the
code's built-in defaults stay conservative/general.

IMPORTANT (scientific honesty): the output is an AI-GENERATED conceptual /
illustrative figure, NOT a data-derived plot and NOT a validated prediction.
Callers must label it as such. The product's real, data-grounded figures are
the matplotlib outputs produced by each function's adapter.
"""

from __future__ import annotations

import base64
import json
import os
import socket
import time
import urllib.error
import urllib.request
import uuid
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


def _rotate(pool: list[dict], provider_start: int) -> list[dict]:
    """Round-robin start so concurrent panels begin on DIFFERENT keys, then fail over."""
    if provider_start and len(pool) > 1:
        s = provider_start % len(pool)
        return pool[s:] + pool[:s]
    return pool


def _long_edge(path: Path) -> int:
    """Longest pixel side of a saved image (0 if unreadable). Used to REJECT degraded sub-2K renders —
    a hard floor so a wrong-size API degrade (e.g. 2048x2048 → 1254) is caught, never silently shipped.
    This is a REJECT (drop + retry/fail), NEVER an upscale (upscaling is strictly forbidden, project rule)."""
    try:
        from PIL import Image
        with Image.open(path) as im:
            return max(im.size)
    except Exception:  # noqa: BLE001
        return 0


def _img_body(model: str, prompt, n: int, size: str, quality: str | None) -> bytes:
    """Build the /images/generations JSON body. Adds `quality` when set (AZ group REQUIRES quality=high —
    the gateway does NOT auto-add it; without it, high-res/4K requests degrade). Quality is omitted when None."""
    d = {"model": model, "prompt": str(prompt)[: int(os.getenv("SE_IMAGE_PROMPT_MAX", "8000"))],
         "n": n, "size": size}
    if quality:
        d["quality"] = quality
    return json.dumps(d).encode("utf-8")


def _save_image(out_path: Path, *, b64: str | None, url: str | None, timeout: float) -> bool:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    if b64:
        out_path.write_bytes(base64.b64decode(b64))
        return True
    if url:
        with urllib.request.urlopen(url, timeout=timeout) as r:  # noqa: S310
            out_path.write_bytes(r.read())
        return True
    return False


def _is_pending(status: int, payload: dict | None) -> bool:
    """True if the response means 'still generating' (async gpt-image-2) — NOT a failure."""
    if status == 202:
        return True
    err = (payload or {}).get("error") or {}
    if str(err.get("type")) == "image_task_pending":
        return True
    msg = str(err.get("message") or (payload or {}).get("message") or "")
    # "生成中" / "仍在生成" = Chinese "generating" / "still generating" (kept: matches API response text)
    return ("pending" in msg.lower()) or ("生成中" in msg) or ("仍在生成" in msg)


def _is_success(status: int, payload: dict | None) -> bool:
    if not (200 <= status < 300):
        return False
    data = (payload or {}).get("data") or []
    return bool(data and (data[0].get("b64_json") or data[0].get("url")))


def _post_image_once(provider: dict, body: bytes, client_req_id: str, per_req_timeout: float):
    """One POST. Returns (status_code, payload_dict). Never raises. status<=0 == local error."""
    req = urllib.request.Request(
        f"{provider['base']}/v1/images/generations", data=body,
        headers={"Authorization": f"Bearer {provider['key']}", "Content-Type": "application/json",
                 "X-Client-Request-ID": client_req_id}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=per_req_timeout) as resp:  # noqa: S310
            status = int(getattr(resp, "status", 200) or 200)
            raw = resp.read()
            return status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        try:
            payload = json.loads(e.read() or b"{}")
        except Exception:  # noqa: BLE001
            payload = {}
        return int(e.code), payload
    except (TimeoutError, socket.timeout):
        return -1, {"error": {"type": "local_request_timeout"}}
    except urllib.error.URLError as e:
        reason = getattr(e, "reason", None)
        if isinstance(reason, (TimeoutError, socket.timeout)):
            return -1, {"error": {"type": "local_request_timeout"}}
        return -2, {"error": {"message": str(reason or e)[:80]}}
    except Exception as e:  # noqa: BLE001
        return -3, {"error": {"message": f"{type(e).__name__}: {str(e)[:80]}"}}


def _task_poll_enabled() -> bool:
    """SE_IMAGE_TASK_POLL=1: on 202 follow the gateway's documented task protocol (GET /v1/images/tasks/{id}, then
    GET its result_url) instead of re-POSTing the same body. Off by default (the re-POST behaviour is unchanged)."""
    return os.getenv("SE_IMAGE_TASK_POLL", "0").strip().lower() in ("1", "true", "yes")


def _get_once(provider: dict, path: str, timeout: float):
    """One authenticated GET on the provider. Returns (status, body_bytes). Never raises; status<=0 = local error."""
    url = path if path.startswith("http") else f"{provider['base']}{path}"
    req = urllib.request.Request(url, headers={"Authorization": f"Bearer {provider['key']}"}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return int(getattr(resp, "status", 200) or 200), resp.read()
    except urllib.error.HTTPError as e:
        try:
            return int(e.code), e.read() or b""
        except Exception:  # noqa: BLE001
            return int(e.code), b""
    except (TimeoutError, socket.timeout):
        return -1, b""
    except Exception:  # noqa: BLE001
        return -2, b""


def _poll_image_task(provider: dict, task_id: str, out_path: Path, *, deadline: float, poll_interval: float,
                     per_req_timeout: float, first_wait: float = 0.0) -> tuple[str, str]:
    """Follow one image task to its result (gateway doc: 202 -> GET /v1/images/tasks/{id} until status 'succeeded',
    then GET result_url, which returns the image bytes). Returns ('ok', ''), ('fail', why) or ('timeout', '')."""
    time.sleep(max(0.0, first_wait))
    while time.monotonic() < deadline:
        status, raw = _get_once(provider, f"/v1/images/tasks/{task_id}", per_req_timeout)
        if 200 <= status < 300:
            try:
                task = json.loads(raw or b"{}")
            except Exception:  # noqa: BLE001
                task = {}
            state = str(task.get("status", "")).lower()
            if state == "succeeded":
                rs, img = _get_once(provider, str(task.get("result_url") or f"/v1/images/tasks/{task_id}/result"),
                                    per_req_timeout)
                if 200 <= rs < 300 and img:
                    out_path.parent.mkdir(parents=True, exist_ok=True)
                    out_path.write_bytes(img)
                    return "ok", ""
                return "fail", f"task result HTTP {rs}"
            if state in ("failed", "error", "canceled", "cancelled", "expired"):
                err = (task.get("error") or {}).get("message") if isinstance(task.get("error"), dict) else task.get("error")
                return "fail", f"task {state}: {str(err or '')[:80]}"
            wait = float(task.get("poll_after_ms") or 0) / 1000.0 or poll_interval
            time.sleep(wait)
            continue
        if 400 <= status < 500:
            return "fail", f"task HTTP {status}"
        time.sleep(poll_interval)                               # gateway 5xx / local transient: keep polling
    return "timeout", ""


def _generate_image_async_aware(prompt, out_path, *, size, model, fallback_size, n, pool,
                                provider_start, window, per_req_timeout, poll_interval,
                                min_long_edge=0, quality=None) -> dict[str, Any]:
    """Pending-aware render: poll the SAME task (fixed body + X-Client-Request-ID) within a
    `window`-second budget per key; gateway-5xx backoff; b64-or-url success. For endpoints that
    return HTTP 202 / image_task_pending while generating."""
    out_path = Path(out_path)
    pool = _rotate(pool, provider_start)
    gw_backoff = (3, 8, 15)
    current_size = size
    errors: list[str] = []
    attempts = 0
    for provider in pool:
        client_req_id = uuid.uuid4().hex                       # one stable ID per task/key
        body = _img_body(model, prompt, n, current_size, quality)          # FIXED across retries
        deadline = time.monotonic() + window
        gw = 0
        timed_out = True
        while time.monotonic() < deadline:
            attempts += 1
            status, payload = _post_image_once(provider, body, client_req_id, per_req_timeout)
            if _is_success(status, payload):
                item = (payload.get("data") or [{}])[0]
                if _save_image(out_path, b64=item.get("b64_json"), url=item.get("url"),
                               timeout=per_req_timeout):
                    le = _long_edge(out_path)
                    if min_long_edge and le and le < min_long_edge:   # API degraded the size → REJECT (never upscale)
                        try: out_path.unlink()
                        except Exception: pass  # noqa: BLE001,E722
                        errors.append(f"degraded {le}<{min_long_edge}@{current_size}")
                        timed_out = False; break   # same size degrades on every key → next key, then fail (no sub-2K shipped)
                    return {"status": "ok", "path": str(out_path), "model": model,
                            "size": current_size, "attempts": attempts, "long_edge": le,
                            "revised_prompt": item.get("revised_prompt", "")}
                errors.append("2xx-no-image"); timed_out = False; break
            if _is_pending(status, payload):
                task_id = (payload or {}).get("id")
                if task_id and _task_poll_enabled():             # documented protocol: poll the task, fetch result
                    outcome, why = _poll_image_task(
                        provider, str(task_id), out_path, deadline=deadline, poll_interval=poll_interval,
                        per_req_timeout=per_req_timeout,
                        first_wait=float((payload or {}).get("poll_after_ms") or 0) / 1000.0)
                    if outcome == "ok":
                        le = _long_edge(out_path)
                        if min_long_edge and le and le < min_long_edge:   # degraded size -> REJECT (never upscale)
                            try: out_path.unlink()
                            except Exception: pass  # noqa: BLE001,E722
                            errors.append(f"degraded {le}<{min_long_edge}@{current_size}")
                            timed_out = False; break
                        return {"status": "ok", "path": str(out_path), "model": model, "size": current_size,
                                "attempts": attempts, "long_edge": le, "task_id": str(task_id)}
                    if outcome == "fail":
                        errors.append(why); timed_out = False; break
                    break                                        # window spent polling the task -> timed out
                time.sleep(poll_interval); continue            # keep waiting the SAME task
            if status in (502, 503, 504) or status < 0:        # gateway 5xx / local transient
                if gw < len(gw_backoff):
                    time.sleep(gw_backoff[gw]); gw += 1; continue
                errors.append(f"gw {status}"); timed_out = False; break
            if 400 <= status < 500:                            # unrecoverable (auth/param) -> next key
                errors.append(f"HTTP {status}"); timed_out = False; break
            errors.append(f"status {status}"); timed_out = False; break
        if timed_out:                                          # window exhausted -> 2K floor, next key
            errors.append(f"window-timeout@{current_size}")
            if fallback_size and current_size != fallback_size:
                current_size = fallback_size
    return {"status": "fail", "error": "; ".join(errors[:5]), "attempts": attempts}


def _generate_image_legacy(prompt, out_path, *, size, model, timeout, max_retries_per_key,
                           fallback_size, provider_start, pool, min_long_edge=0, quality=None) -> dict[str, Any]:
    """Original single-shot render (no pending poll). Preserved as the always-available fallback."""
    out_path = Path(out_path)
    pool = _rotate(pool, provider_start)
    current_size = size

    def _body(sz: str) -> bytes:
        return _img_body(model, prompt, 1, sz, quality)

    def _drop_to_floor() -> None:
        nonlocal current_size
        if fallback_size and current_size != fallback_size:
            current_size = fallback_size

    errors: list[str] = []
    attempts = 0
    for provider in pool:
        for _ in range(max_retries_per_key + 1):
            attempts += 1
            try:
                req = urllib.request.Request(
                    f"{provider['base']}/v1/images/generations", data=_body(current_size),
                    headers={"Authorization": f"Bearer {provider['key']}",
                             "Content-Type": "application/json"}, method="POST")
                with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
                    payload = json.loads(resp.read())
                item = (payload.get("data") or [{}])[0]
                if _save_image(out_path, b64=item.get("b64_json"), url=item.get("url"), timeout=timeout):
                    le = _long_edge(out_path)
                    if min_long_edge and le and le < min_long_edge:   # API degraded → REJECT (never upscale)
                        try: out_path.unlink()
                        except Exception: pass  # noqa: BLE001,E722
                        errors.append(f"degraded {le}<{min_long_edge}"); break
                    return {"status": "ok", "path": str(out_path),
                            "revised_prompt": item.get("revised_prompt", ""),
                            "model": model, "size": current_size, "attempts": attempts, "long_edge": le}
                errors.append("response had no b64_json/url")
            except (TimeoutError, socket.timeout):
                errors.append(f"timeout@{current_size}"); _drop_to_floor()
            except urllib.error.HTTPError as e:
                errors.append(f"HTTP {e.code}")
                if e.code < 500:
                    break
                _drop_to_floor()
            except urllib.error.URLError as e:
                if isinstance(getattr(e, "reason", None), (TimeoutError, socket.timeout)):
                    errors.append(f"timeout@{current_size}"); _drop_to_floor()
                else:
                    errors.append(f"URLError: {str(getattr(e, 'reason', e))[:60]}")
            except Exception as e:  # noqa: BLE001
                errors.append(f"{type(e).__name__}: {str(e)[:80]}")
            time.sleep(1.0)
    return {"status": "fail", "error": "; ".join(errors[:4]), "attempts": attempts}


def generate_image(
    prompt: str,
    *,
    out_path: str | Path,
    size: str | None = None,
    model: str | None = None,
    timeout: int | None = None,
    max_retries_per_key: int = 1,
    fallback_size: str | None = None,
    provider_start: int = 0,
) -> dict[str, Any]:
    """Generate an image; save to out_path. Never raises.

    Dispatches to the pending-aware async path when SE_IMAGE_PENDING_AWARE is enabled (set in
    .env.local for the current async gpt-image-2 endpoint); otherwise the original legacy path.
    Built-in defaults are conservative/general (1024x1024, 180s) — endpoint-specific tuning (4K
    size, 340s window, poll interval) comes from env so swapping the API needs no code change.
    Returns ``{"status": "ok"|"fail", "path"?, ...}``.
    """
    model = model or os.getenv("SE_IMAGE_MODEL", "gpt-image-2")
    size = size or os.getenv("SE_IMAGE_SIZE", "2048x2048")       # native-2K default (square); only size gpt-image-2 honors at 2K
    if fallback_size is None:
        fallback_size = os.getenv("SE_IMAGE_FALLBACK_SIZE") or None
    pool = _load_image_pool()
    if not pool:
        return {"status": "fail", "error": "no SE_IMAGE_API_<n> pool configured"}

    # Hard 2K floor: reject (never upscale) any render whose long edge < SE_IMAGE_MIN_LONG_EDGE.
    # Set to 2048 in .env.local so a wrong-size API degrade (2048x2048 → 1254) is caught, not shipped.
    min_long_edge = int(os.getenv("SE_IMAGE_MIN_LONG_EDGE", "0") or 0)
    # Quality tier, and it is gateway-specific — do not hard-code a value here.
    # The AZ-group keys REQUIRED quality=high for 4K. The ccgoai gateway is the opposite:
    # measured 2026-09-12, quality=high returns HTTP 503 on every key, while low / medium /
    # omitted all return a TRUE native 3840x2160 (5.5 / 5.3 / 4.7 MB, no upscaling). So the
    # tier belongs in .env.local per endpoint; SE_IMAGE_QUALITY unset simply omits the field.
    quality = os.getenv("SE_IMAGE_QUALITY") or None
    if os.getenv("SE_IMAGE_PENDING_AWARE", "0").strip().lower() in ("1", "true", "yes"):
        try:
            return _generate_image_async_aware(
                prompt, out_path, size=size, model=model, fallback_size=fallback_size, n=1,
                pool=pool, provider_start=provider_start,
                window=float(os.getenv("SE_IMAGE_WAIT_WINDOW", "240")),
                per_req_timeout=float(os.getenv("SE_IMAGE_REQ_TIMEOUT", "90")),
                poll_interval=float(os.getenv("SE_IMAGE_POLL_INTERVAL", "6")),
                min_long_edge=min_long_edge, quality=quality)
        except Exception:  # noqa: BLE001 — any bug in the new path -> fall through to legacy
            pass
    if timeout is None:
        timeout = int(os.getenv("SE_IMAGE_TIMEOUT", "180"))
    return _generate_image_legacy(
        prompt, out_path, size=size, model=model, timeout=timeout,
        max_retries_per_key=max_retries_per_key, fallback_size=fallback_size,
        provider_start=provider_start, pool=pool, min_long_edge=min_long_edge, quality=quality)
