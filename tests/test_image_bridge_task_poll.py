"""The gateway's documented 202 protocol (ccgoai-api.md section 5): poll GET /v1/images/tasks/{id}, then fetch its
result_url. Behind SE_IMAGE_TASK_POLL=1; the default re-POST path is unchanged. No request leaves the process:
urllib.request.urlopen is replaced by a fake gateway."""
import io
import json
import sys
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from spatial_explorer.bridges import image_bridge as ib  # noqa: E402

POOL = [{"base": "https://gateway.invalid", "key": "test-key"}]


class _Resp:
    def __init__(self, status, body):
        self.status, self._body = status, body

    def read(self):
        return self._body

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def _png(w=64, h=36):
    from PIL import Image

    buf = io.BytesIO()
    Image.new("RGB", (w, h), (0, 0, 255)).save(buf, format="PNG")
    return buf.getvalue()


class FakeGateway:
    """POST -> 202 with a task id; GET task -> running N times, then the final state; GET result -> PNG bytes."""

    def __init__(self, running_polls=2, final="succeeded"):
        self.running_polls, self.final = running_polls, final
        self.posts = self.task_gets = self.result_gets = 0
        self.auth = set()

    def __call__(self, req, timeout=None):
        url, method = req.full_url, req.get_method()
        self.auth.add(req.get_header("Authorization"))
        if method == "POST" and url.endswith("/v1/images/generations"):
            self.posts += 1
            return _Resp(202, json.dumps({"id": "imgtask_1", "status": "running", "poll_after_ms": 1,
                                          "error": {"type": "image_task_pending"}}).encode())
        if method == "GET" and url.endswith("/v1/images/tasks/imgtask_1"):
            self.task_gets += 1
            if self.task_gets <= self.running_polls:
                return _Resp(200, json.dumps({"id": "imgtask_1", "status": "running", "poll_after_ms": 1}).encode())
            if self.final == "succeeded":
                return _Resp(200, json.dumps({"id": "imgtask_1", "status": "succeeded",
                                              "result_url": "/v1/images/tasks/imgtask_1/result"}).encode())
            return _Resp(200, json.dumps({"id": "imgtask_1", "status": "failed",
                                          "error": {"message": "content blocked"}}).encode())
        if method == "GET" and url.endswith("/v1/images/tasks/imgtask_1/result"):
            self.result_gets += 1
            return _Resp(200, _png())
        raise AssertionError(f"unexpected request: {method} {url}")


def _render(out, window=5.0):
    return ib._generate_image_async_aware(
        "a blue circle", out, size="1024x1024", model="gpt-image-2", fallback_size=None, n=1, pool=POOL,
        provider_start=0, window=window, per_req_timeout=5, poll_interval=0.01, min_long_edge=0, quality=None)


def test_task_polling_fetches_the_result_without_reposting(tmp_path, monkeypatch):
    gw = FakeGateway(running_polls=2)
    monkeypatch.setattr(urllib.request, "urlopen", gw)
    monkeypatch.setenv("SE_IMAGE_TASK_POLL", "1")
    out = tmp_path / "img.png"
    r = _render(out)
    assert r["status"] == "ok" and r["task_id"] == "imgtask_1" and r["long_edge"] == 64
    assert out.read_bytes() == _png()
    assert (gw.posts, gw.task_gets, gw.result_gets) == (1, 3, 1)   # one task, polled, result fetched once
    assert gw.auth == {"Bearer test-key"}


def test_a_failed_task_is_reported_not_retried(tmp_path, monkeypatch):
    gw = FakeGateway(running_polls=1, final="failed")
    monkeypatch.setattr(urllib.request, "urlopen", gw)
    monkeypatch.setenv("SE_IMAGE_TASK_POLL", "1")
    r = _render(tmp_path / "img.png")
    assert r["status"] == "fail" and "task failed: content blocked" in r["error"]
    assert gw.posts == 1 and gw.result_gets == 0


def test_without_the_flag_the_old_repost_path_is_unchanged(tmp_path, monkeypatch):
    gw = FakeGateway()
    monkeypatch.setattr(urllib.request, "urlopen", gw)
    monkeypatch.delenv("SE_IMAGE_TASK_POLL", raising=False)
    r = _render(tmp_path / "img.png", window=0.3)
    assert r["status"] == "fail" and "window-timeout" in r["error"]
    assert gw.posts >= 2 and gw.task_gets == 0                     # re-POSTs the same body, never polls the task
