"""Unit tests for the parallel + pending-aware predictive-render plumbing added for the
multi-key gpt-image-2 pool. All pure-logic / no-network: worker-count gating, the VLM-payload
downscale, async-pending detection, success detection, and round-robin key rotation.

These lock the GENERAL, env-gated behaviors (conservative code defaults) — the API-specific
tuning (4K size, 340s window, 5 keys) lives in .env.local, not here.
"""
from PIL import Image

from spatial_explorer.agent_runtime.core8_visualization import (
    _encode_png, _image_parallel_workers,
)
from spatial_explorer.bridges.image_bridge import _is_pending, _is_success, _rotate


# ── worker-count gating (SE_IMAGE_PARALLEL) ─────────────────────────────────
def test_workers_default_is_sequential(monkeypatch):
    monkeypatch.delenv("SE_IMAGE_PARALLEL", raising=False)
    assert _image_parallel_workers(6) == 1          # default = original sequential behavior


def test_workers_opt_in_capped_by_panels(monkeypatch):
    monkeypatch.setenv("SE_IMAGE_PARALLEL", "5")
    assert _image_parallel_workers(6) == 5          # min(5, 6, 8)
    assert _image_parallel_workers(3) == 3          # capped by panel count
    assert _image_parallel_workers(1) == 1          # a single panel never forks


def test_workers_hard_ceiling_and_bad_value(monkeypatch):
    monkeypatch.setenv("SE_IMAGE_PARALLEL", "100")
    assert _image_parallel_workers(50) == 8         # hard ceiling
    monkeypatch.setenv("SE_IMAGE_PARALLEL", "not-an-int")
    assert _image_parallel_workers(6) == 1          # malformed -> safe sequential


# ── VLM-payload downscale (_encode_png) ─────────────────────────────────────
def test_encode_png_downscale_shrinks_payload(tmp_path):
    p = tmp_path / "big.png"
    Image.new("RGB", (3000, 2000), (123, 200, 80)).save(p)
    full = _encode_png(p, max_px=0)
    small = _encode_png(p, max_px=1536)
    assert full and small
    assert len(small) < len(full)                   # downscaled copy is a smaller request


def test_encode_png_no_downscale_when_already_small(tmp_path):
    p = tmp_path / "small.png"
    Image.new("RGB", (800, 600), (10, 20, 30)).save(p)
    # max_px above the image's long side -> no resize, identical to full encode
    assert _encode_png(p, max_px=1536) == _encode_png(p, max_px=0)


def test_encode_png_missing_file_returns_none(tmp_path):
    assert _encode_png(tmp_path / "nope.png", max_px=1536) is None


# ── async-pending detection (HTTP 202 / image_task_pending) ─────────────────
def test_is_pending_http_202():
    assert _is_pending(202, {}) is True


def test_is_pending_error_type():
    assert _is_pending(200, {"error": {"type": "image_task_pending"}}) is True


def test_is_pending_message_keywords():
    assert _is_pending(200, {"error": {"message": "image still pending"}}) is True
    assert _is_pending(200, {"message": "生成中，请稍候"}) is True  # Chinese "generating, please wait" (kept: matches API response text)


def test_is_pending_false_on_real_error():
    assert _is_pending(400, {"error": {"type": "invalid_request"}}) is False
    assert _is_pending(500, {}) is False


# ── success detection ───────────────────────────────────────────────────────
def test_is_success_requires_2xx_and_image():
    assert _is_success(200, {"data": [{"b64_json": "abc"}]}) is True
    assert _is_success(200, {"data": [{"url": "http://x/y.png"}]}) is True
    assert _is_success(200, {"data": []}) is False          # 2xx but no image
    assert _is_success(202, {}) is False                    # bare 202 (pending) -> not success
    assert _is_success(500, {"data": [{"b64_json": "abc"}]}) is False


# ── round-robin key rotation (provider_start) ───────────────────────────────
def test_rotate_starts_on_different_key():
    pool = [{"k": 0}, {"k": 1}, {"k": 2}, {"k": 3}, {"k": 4}]
    assert _rotate(pool, 0) == pool                              # panel 0 -> key 0
    assert _rotate(pool, 2)[0]["k"] == 2                         # panel 2 -> key 2 first
    assert _rotate(pool, 5)[0]["k"] == 0                         # wraps (5 % 5)
    assert len(_rotate(pool, 3)) == len(pool)                    # still a full failover list


def test_rotate_noop_on_single_key():
    pool = [{"k": 0}]
    assert _rotate(pool, 3) == pool
