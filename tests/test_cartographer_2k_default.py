"""User request: default the Cartographer to 2K resolution (sharper VLM figures).

The skill's 2K landscape is 2048x1152 (scientific/landscape figures); the API accepts it
natively (verified live). Native 2K beats generating 1536x1024 then Lanczos-upscaling.
"""
from spatial_explorer.agent_runtime.core8_visualization import Cartographer


def test_default_resolution_is_2k_landscape():
    assert Cartographer().cfg.size == "2048x1152"


def test_target_px_at_least_2k():
    # the post-gen upscale target should not downscale below the native 2K long side
    assert Cartographer().cfg.target_px >= 2048
