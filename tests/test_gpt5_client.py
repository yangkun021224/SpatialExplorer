"""Unit tests for gpt5_client (Phase 5 P1-2).

Mocks out the openai SDK so tests never hit the network. Covers:
- env var gating (PLANNER_MODEL / MODERATOR_MODEL)
- message flattening
- key resolution fallback chain
- retry on transient errors
- llm_utils.llm_call routing (agent="..." → GPT-5 path)
"""
from __future__ import annotations

import sys
import types

import pytest


# ----------------------------------------------------------------------
# is_gpt5_enabled
# ----------------------------------------------------------------------
def test_gating_enabled_by_env(monkeypatch):
    from spatial_explorer.agents.gpt5_client import is_gpt5_enabled
    monkeypatch.setenv("PLANNER_MODEL", "gpt-5")
    assert is_gpt5_enabled("planner") is True
    assert is_gpt5_enabled("PLANNER") is True


def test_gating_disabled_when_env_missing(monkeypatch):
    from spatial_explorer.agents.gpt5_client import is_gpt5_enabled
    monkeypatch.delenv("PLANNER_MODEL", raising=False)
    assert is_gpt5_enabled("planner") is False


def test_gating_disabled_for_non_gpt5_value(monkeypatch):
    from spatial_explorer.agents.gpt5_client import is_gpt5_enabled
    monkeypatch.setenv("MODERATOR_MODEL", "claude-sonnet-4-6")
    assert is_gpt5_enabled("moderator") is False


# ----------------------------------------------------------------------
# _flatten_messages
# ----------------------------------------------------------------------
def test_flatten_single_user_message():
    from spatial_explorer.agents.gpt5_client import _flatten_messages
    out = _flatten_messages([{"role": "user", "content": "hello"}])
    assert out == "hello"


def test_flatten_multi_turn_with_system():
    from spatial_explorer.agents.gpt5_client import _flatten_messages
    out = _flatten_messages([
        {"role": "system", "content": "be concise"},
        {"role": "user", "content": "what is 2+2?"},
        {"role": "assistant", "content": "4"},
    ])
    assert "[SYSTEM]" in out and "be concise" in out
    assert "[USER]" in out and "what is 2+2?" in out
    assert "[ASSISTANT]" in out and "4" in out


def test_flatten_empty_messages():
    from spatial_explorer.agents.gpt5_client import _flatten_messages
    assert _flatten_messages([]) == ""


# ----------------------------------------------------------------------
# Key resolution
# ----------------------------------------------------------------------
def test_key_resolution_prefers_openai_api_key(monkeypatch):
    from spatial_explorer.agents.gpt5_client import _resolve_key
    monkeypatch.setenv("OPENAI_API_KEY", "sk-openai-wins")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "sk-anthropic")
    assert _resolve_key() == "sk-openai-wins"


def test_key_resolution_fallback_to_anthropic(monkeypatch):
    from spatial_explorer.agents.gpt5_client import _resolve_key
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "sk-flashapi-shared")
    assert _resolve_key() == "sk-flashapi-shared"


# ----------------------------------------------------------------------
# call_gpt5 with mocked OpenAI client
# ----------------------------------------------------------------------
class _FakeResponse:
    def __init__(self, text="PONG"):
        self.output_text = text


class _FakeResponses:
    def __init__(self, reply="PONG", raise_times=0):
        self._reply = reply
        self._raise_times = raise_times
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        if self._raise_times > 0:
            self._raise_times -= 1
            raise RuntimeError("524 proxy timeout")
        return _FakeResponse(self._reply)


class _FakeClient:
    def __init__(self, reply="PONG", raise_times=0):
        self.responses = _FakeResponses(reply=reply, raise_times=raise_times)


def _install_fake_openai(monkeypatch, reply="PONG", raise_times=0):
    """Inject a minimal openai module with OpenAI(...) -> _FakeClient."""
    fake_mod = types.ModuleType("openai")
    holder = {"client": None}

    def _OpenAI(api_key, base_url):
        c = _FakeClient(reply=reply, raise_times=raise_times)
        holder["client"] = c
        return c

    fake_mod.OpenAI = _OpenAI
    monkeypatch.setitem(sys.modules, "openai", fake_mod)
    return holder


def test_call_gpt5_budgets_reasoning_headroom(monkeypatch):
    """Caller-provided max_tokens must be padded for reasoning overhead.

    A moderator/planner passing max_tokens=600 with effort='high' used to
    starve the output because reasoning tokens consumed the whole budget.
    """
    from spatial_explorer.agents.gpt5_client import call_gpt5
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    holder = _install_fake_openai(monkeypatch, reply="OK")

    call_gpt5([{"role": "user", "content": "x"}],
              max_tokens=600, reasoning_effort="high")
    # high-effort headroom is 2048, so effective budget must be >= 2048
    assert holder["client"].responses.calls[0]["max_output_tokens"] >= 2048


def test_call_gpt5_raises_on_empty_output(monkeypatch):
    """Empty output_text must raise a diagnostic error, not return garbage."""
    from spatial_explorer.agents.gpt5_client import call_gpt5
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    fake_mod = types.ModuleType("openai")

    class _IncompleteResp:
        output_text = ""
        status = "incomplete"
        class incomplete_details:  # noqa: N801
            reason = "max_output_tokens"

    class _R:
        def create(self, **kwargs):
            return _IncompleteResp()

    class _C:
        responses = _R()

    fake_mod.OpenAI = lambda api_key, base_url: _C()
    monkeypatch.setitem(sys.modules, "openai", fake_mod)

    with pytest.raises(RuntimeError, match="empty output"):
        call_gpt5([{"role": "user", "content": "x"}], max_retries=0)


def test_call_gpt5_happy_path(monkeypatch):
    from spatial_explorer.agents.gpt5_client import call_gpt5
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    holder = _install_fake_openai(monkeypatch, reply="PONG")

    out = call_gpt5([{"role": "user", "content": "ping"}])
    assert out == "PONG"
    calls = holder["client"].responses.calls
    assert len(calls) == 1
    assert calls[0]["model"] == "gpt-5-codex"
    assert calls[0]["reasoning"] == {"effort": "high"}
    assert calls[0]["input"] == "ping"


def test_call_gpt5_raises_without_key(monkeypatch):
    from spatial_explorer.agents.gpt5_client import call_gpt5
    for k in ("OPENAI_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_API_KEY"):
        monkeypatch.delenv(k, raising=False)
    _install_fake_openai(monkeypatch)
    with pytest.raises(RuntimeError, match="No API key"):
        call_gpt5([{"role": "user", "content": "x"}])


def test_call_gpt5_retries_on_transient_error(monkeypatch):
    from spatial_explorer.agents.gpt5_client import call_gpt5
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    monkeypatch.setattr("time.sleep", lambda s: None)  # no sleep in tests
    holder = _install_fake_openai(monkeypatch, reply="OK", raise_times=2)

    out = call_gpt5([{"role": "user", "content": "x"}],
                    max_retries=2, backoff=1)
    assert out == "OK"
    assert len(holder["client"].responses.calls) == 3  # 1 + 2 retries


def test_call_gpt5_does_not_retry_on_auth_error(monkeypatch):
    from spatial_explorer.agents.gpt5_client import call_gpt5
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")

    fake_mod = types.ModuleType("openai")

    class _AuthResponses:
        def __init__(self):
            self.calls = 0

        def create(self, **kwargs):
            self.calls += 1
            raise RuntimeError("401 unauthorized")

    class _C:
        def __init__(self):
            self.responses = _AuthResponses()

    fake_mod.OpenAI = lambda api_key, base_url: _C()
    monkeypatch.setitem(sys.modules, "openai", fake_mod)

    with pytest.raises(RuntimeError, match="401"):
        call_gpt5([{"role": "user", "content": "x"}], max_retries=3)


# ----------------------------------------------------------------------
# llm_utils.llm_call routing
# ----------------------------------------------------------------------
def test_llm_call_routes_to_gpt5_when_agent_enabled(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setenv("PLANNER_MODEL", "gpt-5")
    captured = {}

    def fake_call_gpt5(messages, max_tokens=2000, temperature=0):
        captured["routed"] = True
        captured["messages"] = messages
        return "GPT5_REPLY"

    import spatial_explorer.agents.gpt5_client as gpt5
    monkeypatch.setattr(gpt5, "call_gpt5", fake_call_gpt5)

    def fake_litellm_completion(**kwargs):
        raise AssertionError("litellm should NOT be called when routing to GPT-5")

    monkeypatch.setattr(llm_utils, "_completion_with_retry", fake_litellm_completion)

    out = llm_utils.llm_call(
        [{"role": "user", "content": "hi"}],
        agent="planner",
    )
    assert out == "GPT5_REPLY"
    assert captured["routed"] is True


def test_llm_call_falls_back_to_litellm_when_agent_disabled(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.delenv("PLANNER_MODEL", raising=False)

    class _FakeResp:
        class _Choice:
            class _Msg:
                content = "CLAUDE_REPLY"
            message = _Msg()
        choices = [_Choice()]

    def fake_retry(**kwargs):
        return _FakeResp()

    monkeypatch.setattr(llm_utils, "_completion_with_retry", fake_retry)

    out = llm_utils.llm_call(
        [{"role": "user", "content": "hi"}],
        agent="planner",
    )
    assert out == "CLAUDE_REPLY"


def test_llm_call_no_agent_uses_litellm(monkeypatch):
    """Calls without agent= must always use litellm (backwards compat)."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setenv("PLANNER_MODEL", "gpt-5")  # present but irrelevant

    class _FakeResp:
        class _Choice:
            class _Msg:
                content = "CLAUDE_REPLY"
            message = _Msg()
        choices = [_Choice()]

    def fake_retry(**kwargs):
        return _FakeResp()

    monkeypatch.setattr(llm_utils, "_completion_with_retry", fake_retry)

    out = llm_utils.llm_call([{"role": "user", "content": "hi"}])
    assert out == "CLAUDE_REPLY"
