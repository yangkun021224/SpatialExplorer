"""User request: keep the Cartographer's built-in CODE default at a conservative 2K.

The skill's 2K landscape is 2048x1152 (scientific/landscape figures); the API accepts it
natively (verified live). The live render pool may opt into 4K via .env.local (SE_IMAGE_SIZE),
but that API-specific resolution must stay OUT of the global code default (temporary-config
rule). These tests therefore isolate from SE_IMAGE_SIZE to assert the true code default.
"""
from spatial_explorer.agent_runtime.core8_visualization import Cartographer


def test_default_resolution_is_2k_landscape(monkeypatch):
    monkeypatch.delenv("SE_IMAGE_SIZE", raising=False)
    assert Cartographer().cfg.size == "2048x1152"


def test_target_px_at_least_2k(monkeypatch):
    # the post-gen upscale target should not downscale below the native 2K long side
    monkeypatch.delenv("SE_IMAGE_SIZE", raising=False)
    assert Cartographer().cfg.target_px >= 2048
