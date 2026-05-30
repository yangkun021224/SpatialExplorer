"""Tests for shared LLM utility edge cases."""
from __future__ import annotations


def test_llm_call_treats_none_content_as_empty_string(monkeypatch):
    """Some proxy responses contain a choice with message.content=None."""
    from types import SimpleNamespace

    import spatial_explorer.agents.llm_utils as llm_utils

    resp = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(content=None),
            ),
        ],
    )

    monkeypatch.setattr(llm_utils, "_completion_with_retry", lambda **kw: resp)

    assert llm_utils.llm_call([{"role": "user", "content": "x"}]) == ""


def test_completion_with_retry_fails_over_on_empty_content(monkeypatch):
    """A provider can return an empty choice; try the next configured provider."""
    from types import SimpleNamespace

    import spatial_explorer.agents.llm_utils as llm_utils

    empty = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=None))]
    )
    good = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content="{}"))]
    )
    calls = []

    def fake_completion(**kwargs):
        calls.append(kwargs["api_base"])
        return empty if len(calls) == 1 else good

    monkeypatch.setenv("SE_API_1_BASE", "https://empty.example")
    monkeypatch.setenv("SE_API_1_KEY", "k1")
    monkeypatch.setenv("SE_API_2_BASE", "https://good.example")
    monkeypatch.setenv("SE_API_2_KEY", "k2")

    import litellm

    monkeypatch.setattr(litellm, "completion", fake_completion)

    resp = llm_utils._completion_with_retry(
        model="m", messages=[{"role": "user", "content": "x"}],
    )

    assert resp is good
    assert calls == ["https://empty.example", "https://good.example"]
