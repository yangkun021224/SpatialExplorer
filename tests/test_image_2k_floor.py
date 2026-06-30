"""The hard 2K floor: a render below SE_IMAGE_MIN_LONG_EDGE is REJECTED (never upscaled, never shipped).

This guards the exact failure that caused the "fake 2K" bug — gpt-image-2 silently degrading a wrong-size
request (2048x2048 → 1254). With the floor set, a degraded render is dropped and the call fails rather than
shipping a sub-2K image. No network: we monkeypatch the POST + save to simulate the API.
"""
from pathlib import Path

from PIL import Image

import spatial_explorer.bridges.image_bridge as ib


def _wire(monkeypatch, saved_size):
    monkeypatch.setattr(ib, "_load_image_pool", lambda: [{"base": "http://x", "key": "k"}])
    monkeypatch.setattr(ib, "_post_image_once", lambda *a, **k: (200, {"data": [{"b64_json": "x"}]}))
    monkeypatch.setattr(ib, "_is_success", lambda s, p: True)
    monkeypatch.setattr(ib, "_is_pending", lambda s, p: False)

    def fake_save(out_path, *, b64, url, timeout):
        Image.new("RGB", saved_size).save(out_path)
        return True

    monkeypatch.setattr(ib, "_save_image", fake_save)
    monkeypatch.setenv("SE_IMAGE_PENDING_AWARE", "1")
    monkeypatch.setenv("SE_IMAGE_MIN_LONG_EDGE", "2048")
    monkeypatch.setenv("SE_IMAGE_WAIT_WINDOW", "3")
    monkeypatch.setenv("SE_IMAGE_REQ_TIMEOUT", "1")


def test_rejects_degraded_sub_2k_render(monkeypatch, tmp_path):
    # API "succeeds" but returns a degraded 1254x1254 (the real-world failure mode) -> must be REJECTED.
    _wire(monkeypatch, (1254, 1254))
    out = tmp_path / "deg.png"
    res = ib.generate_image("p", out_path=out, size="2048x2048")
    assert res["status"] == "fail"          # sub-2K never shipped
    assert not out.exists()                 # the bad file was removed (no upscaling, just dropped)


def test_accepts_native_2k_render(monkeypatch, tmp_path):
    # A true 2048x2048 render passes the floor and is returned.
    _wire(monkeypatch, (2048, 2048))
    out = tmp_path / "ok.png"
    res = ib.generate_image("p", out_path=out, size="2048x2048")
    assert res["status"] == "ok"
    assert res["long_edge"] == 2048
    assert Path(out).exists() and max(Image.open(out).size) == 2048


def test_floor_off_by_default_keeps_legacy_behavior(monkeypatch, tmp_path):
    # With no SE_IMAGE_MIN_LONG_EDGE set, behavior is unchanged (backward compatible): a small render is kept.
    _wire(monkeypatch, (1254, 1254))
    monkeypatch.delenv("SE_IMAGE_MIN_LONG_EDGE", raising=False)
    out = tmp_path / "legacy.png"
    res = ib.generate_image("p", out_path=out, size="1024x1024")
    assert res["status"] == "ok"            # floor disabled -> not rejected
