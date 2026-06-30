"""The Cartographer's built-in CODE default must be a TRUE native-2K size.

Direct API probe (2026-06-29, scripts/probe_image_sizes.py) found gpt-image-2 renders true native 2K
ONLY at the square 2048x2048 — every other large aspect (2048x1365, 2048x1536, 1792x1024 …) silently
degrades to ~1254x1254. So the native-2K default is the square. The live render pool sets SE_IMAGE_SIZE
in .env.local; these tests isolate from it to assert the true code default. No upscaling anywhere
(deleted _maybe_upscale) — a render that comes back small is fixed at the API, never enlarged.
"""
from spatial_explorer.agent_runtime.core8_visualization import Cartographer


def test_default_resolution_is_native_2k_square(monkeypatch):
    # 2048x2048 is the ONLY size gpt-image-2 honors at 2K (others degrade to ~1254) — verified by probe.
    monkeypatch.delenv("SE_IMAGE_SIZE", raising=False)
    assert Cartographer().cfg.size == "2048x2048"


def test_target_px_at_least_2k(monkeypatch):
    # the long side must be at least the native 2K (2048); never downscale below it
    monkeypatch.delenv("SE_IMAGE_SIZE", raising=False)
    assert Cartographer().cfg.target_px >= 2048
