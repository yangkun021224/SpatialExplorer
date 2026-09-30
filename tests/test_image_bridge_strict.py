"""SE_IMAGE_STRICT=1 follows the huanling gateway's call rules (2026-09-29): one key per image, quality sent on every
request, the exact requested size or a *_REJECTED copy, and no retry of any kind — a failure stops every later
request and reports the server's request id. httpx is replaced by a recorder; no request leaves the machine."""
from __future__ import annotations

import base64
import io
import json

import pytest


def _png(w, h) -> bytes:
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (w, h), (250, 250, 250)).save(buf, format="PNG")
    return buf.getvalue()


class _Resp:
    def __init__(self, status, payload=None, headers=None, content=b""):
        self.status_code, self._payload, self.content = status, payload, content
        self.headers = headers or {"content-type": "application/json"}
        self.text = json.dumps(payload) if payload is not None else ""

    def json(self):
        if self._payload is None:
            raise ValueError("no json")
        return self._payload


@pytest.fixture
def bridge(monkeypatch):
    import httpx
    from spatial_explorer.bridges import image_bridge

    for k in [k for k in list(__import__("os").environ) if k.startswith("SE_IMAGE_")]:
        monkeypatch.delenv(k)
    for i in range(1, 6):
        monkeypatch.setenv(f"SE_IMAGE_API_{i}_BASE", "https://gw.invalid")
        monkeypatch.setenv(f"SE_IMAGE_API_{i}_KEY", f"sk-test{i:02d}" + "0" * 20)
    monkeypatch.setenv("SE_IMAGE_STRICT", "1")
    monkeypatch.setenv("SE_IMAGE_MODEL", "gpt-image-2-adobe")
    monkeypatch.setenv("SE_IMAGE_SIZE", "3840x2160")
    monkeypatch.setenv("SE_IMAGE_QUALITY", "high")
    image_bridge.reset_halt()
    sent: list[dict] = []
    replies: list = []

    def post(url, json=None, headers=None, timeout=None):
        sent.append({"url": url, "body": json, "key": headers["Authorization"].split()[-1], "timeout": timeout})
        r = replies.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    monkeypatch.setattr(httpx, "post", post)
    yield image_bridge, sent, replies
    image_bridge.reset_halt()


def test_one_request_on_the_panels_own_key_with_the_rule_parameters(bridge, tmp_path):
    image_bridge, sent, replies = bridge
    raw = _png(3840, 2160)
    replies.append(_Resp(200, {"data": [{"b64_json": base64.b64encode(raw).decode()}]}))
    res = image_bridge.generate_image("p", out_path=tmp_path / "a.png", provider_start=7)
    assert res["status"] == "ok" and res["key_index"] == 3
    assert (tmp_path / "a.png").read_bytes() == raw
    assert len(sent) == 1 and sent[0]["key"].startswith("sk-test03")
    assert sent[0]["url"] == "https://gw.invalid/v1/images/generations" and sent[0]["timeout"] == 900
    assert sent[0]["body"] == {"model": "gpt-image-2-adobe", "prompt": "p", "size": "3840x2160",
                               "quality": "high", "n": 1}


def test_an_image_body_is_saved_as_returned(bridge, tmp_path):
    image_bridge, sent, replies = bridge
    raw = _png(3840, 2160)
    replies.append(_Resp(200, headers={"content-type": "image/png"}, content=raw))
    assert image_bridge.generate_image("p", out_path=tmp_path / "a.png")["status"] == "ok"
    assert (tmp_path / "a.png").read_bytes() == raw


@pytest.mark.parametrize("reply", [
    _Resp(403, {"error": {"message": "forbidden", "request_id": "req-abc123"}}),
    _Resp(408, {"error": {"message": "Model is overloaded"}}, headers={"x-request-id": "rid-9f8e7d",
                                                                       "content-type": "application/json"}),
    _Resp(503, None),
])
def test_a_failure_is_not_retried_and_stops_every_later_request(bridge, tmp_path, reply):
    image_bridge, sent, replies = bridge
    replies.append(reply)
    first = image_bridge.generate_image("p", out_path=tmp_path / "a.png", provider_start=1)
    later = image_bridge.generate_image("q", out_path=tmp_path / "b.png", provider_start=2)
    assert first["status"] == later["status"] == "fail" and first["halted"] and later["halted"]
    assert len(sent) == 1, "the failed image was re-sent or a later one was sent anyway"
    assert f"HTTP {reply.status_code}" in image_bridge.halted()
    if reply.status_code != 503:
        assert any(r in image_bridge.halted() for r in ("req-abc123", "rid-9f8e7d"))
    assert "sk-test" not in image_bridge.halted()
    assert not (tmp_path / "a.png").exists() and not (tmp_path / "b.png").exists()


def test_a_timeout_stops_without_a_retry(bridge, tmp_path):
    import httpx
    image_bridge, sent, replies = bridge
    replies.append(httpx.ReadTimeout("slow"))
    assert image_bridge.generate_image("p", out_path=tmp_path / "a.png")["halted"]
    assert image_bridge.generate_image("q", out_path=tmp_path / "b.png")["halted"]
    assert len(sent) == 1 and "no response within 900s" in image_bridge.halted()


def test_a_wrong_size_is_kept_unchanged_as_rejected_and_stops(bridge, tmp_path):
    image_bridge, sent, replies = bridge
    raw = _png(2048, 1152)
    replies.append(_Resp(200, {"data": [{"b64_json": base64.b64encode(raw).decode()}]}))
    res = image_bridge.generate_image("p", out_path=tmp_path / "a.png")
    assert res["status"] == "fail" and not (tmp_path / "a.png").exists()
    assert (tmp_path / "a_REJECTED.png").read_bytes() == raw
    assert image_bridge.generate_image("q", out_path=tmp_path / "b.png")["halted"] and len(sent) == 1


def test_a_failed_panel_is_drawn_once(monkeypatch, tmp_path):
    """The Cartographer's refine rounds redraw an image the consistency check rejected; they must not re-send a
    request that failed."""
    import spatial_explorer.bridges.image_bridge as ib
    from spatial_explorer.agent_runtime import core8_visualization as cv

    calls = []
    monkeypatch.setattr(ib, "generate_image", lambda *a, **k: calls.append(k) or {"status": "fail", "error": "x"})
    cart = cv.Cartographer()
    view = next(v for v in cart.views if v.refine)
    res = cart._gen_panel({}, tmp_path, view, {}, "brain", 1)
    assert res["status"] == "fail" and len(calls) == 1


def test_a_proxy_html_error_page_is_reported_by_its_title_and_ray_id(bridge, tmp_path):
    """Cloudflare answers an origin timeout with HTTP 524 and a full HTML page (seen 2026-09-29 on key 1)."""
    image_bridge, sent, replies = bridge
    page = ("<!DOCTYPE html>\n<!--[if lt IE 7]> <html class=\"no-js ie6 oldie\"> <![endif]-->\n<head>\n"
            "<title>api.example | 524: A timeout occurred</title></head><body>" + "x" * 5000 + "</body></html>")
    r = _Resp(524, None, headers={"content-type": "text/html", "cf-ray": "a43018625a973e97-IAD"})
    r.text = page
    replies.append(r)
    assert image_bridge.generate_image("p", out_path=tmp_path / "a.png")["halted"]
    reason = image_bridge.halted()
    assert "HTTP 524" in reason and "524: A timeout occurred" in reason and "cf-ray=a43018625a973e97-IAD" in reason
    assert "<" not in reason and len(reason) < 200


def test_continue_mode_keeps_the_other_images_going_without_resending(bridge, tmp_path, monkeypatch):
    """SE_IMAGE_STRICT_ON_FAIL=continue (the user's choice, 2026-09-29): a failed image returns its request id and
    is not re-sent, the next image is still sent; a wrong size still stops everything (rule 4)."""
    image_bridge, sent, replies = bridge
    monkeypatch.setenv("SE_IMAGE_STRICT_ON_FAIL", "continue")
    ok = _png(3840, 2160)
    replies += [_Resp(408, {"error": {"message": "Model is overloaded", "request_id": "req-1"}}),
                _Resp(200, {"data": [{"b64_json": base64.b64encode(ok).decode()}]}),
                _Resp(200, {"data": [{"b64_json": base64.b64encode(_png(1024, 1024)).decode()}]})]
    first = image_bridge.generate_image("p", out_path=tmp_path / "a.png", provider_start=0)
    assert first["status"] == "fail" and first["sent"] and "req-1" in first["error"] and not image_bridge.halted()
    assert image_bridge.generate_image("q", out_path=tmp_path / "b.png", provider_start=1)["status"] == "ok"
    third = image_bridge.generate_image("r", out_path=tmp_path / "c.png", provider_start=2)
    assert third["halted"] and (tmp_path / "c_REJECTED.png").exists()
    assert image_bridge.generate_image("s", out_path=tmp_path / "d.png", provider_start=3)["sent"] is False
    assert [s["key"][:9] for s in sent] == ["sk-test01", "sk-test02", "sk-test03"]


def _cartographer_panel(tmp_path, monkeypatch, gen):
    import spatial_explorer.bridges.image_bridge as ib
    from spatial_explorer.agent_runtime import core8_visualization as cv
    calls = []
    monkeypatch.setattr(ib, "generate_image", lambda prompt, **k: calls.append(k) or gen(k))
    monkeypatch.setattr(cv, "_interpret_prediction", lambda *a, **k: "")
    cart = cv.Cartographer()
    view = next(v for v in cart.views if not v.refine)
    return cart, view, calls


def test_the_ledger_stops_a_panel_after_its_failed_send_limit(tmp_path, monkeypatch):
    monkeypatch.setenv("SE_IMAGE_MAX_FAILED_SENDS", "2")
    cart, view, calls = _cartographer_panel(
        tmp_path, monkeypatch, lambda k: {"status": "fail", "error": "key 1: HTTP 524 [cf-ray=x]", "sent": True})
    for _ in range(3):                                     # three passes
        res = cart._gen_panel({}, tmp_path, view, {}, "brain", 1)
    assert len(calls) == 2 and res["status"] == "fail" and "limit is 2" in res["error"]
    ledger = json.loads((tmp_path / "predicted_visualizations" / "send_ledger.json").read_text())
    assert ledger[view.key]["failed_sends"] == 2 and "cf-ray=x" in ledger[view.key]["errors"][-1]["error"]


def test_a_request_that_was_never_sent_does_not_count(tmp_path, monkeypatch):
    monkeypatch.setenv("SE_IMAGE_MAX_FAILED_SENDS", "2")
    cart, view, calls = _cartographer_panel(
        tmp_path, monkeypatch, lambda k: {"status": "fail", "error": "not sent", "sent": False})
    for _ in range(3):
        cart._gen_panel({}, tmp_path, view, {}, "brain", 1)
    assert len(calls) == 3 and not (tmp_path / "predicted_visualizations" / "send_ledger.json").exists()


def test_a_drawn_panel_is_reused_under_a_different_number(tmp_path, monkeypatch):
    monkeypatch.setenv("SE_PREDICT_SKIP_EXISTING", "1")
    cart, view, calls = _cartographer_panel(tmp_path, monkeypatch, lambda k: {"status": "ok"})
    (tmp_path / "predicted_visualizations").mkdir()
    drawn = tmp_path / "predicted_visualizations" / f"05_{view.key}.png"
    drawn.write_bytes(b"\x89PNG")
    res = cart._gen_panel({}, tmp_path, view, {}, "brain", 3)
    assert res["status"] == "ok" and res["reused"] and res["path"] == str(drawn) and calls == []
