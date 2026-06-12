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


def test_provider_pool_can_be_disabled_for_ephemeral_override(monkeypatch):
    """A one-off run can bypass persisted SE_API_* pool without editing .env.local."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setenv("SE_API_DISABLE_POOL", "1")
    monkeypatch.setenv("SE_API_1_BASE", "https://old.example")
    monkeypatch.setenv("SE_API_1_KEY", "old-key")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "https://override.example")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "override-key")

    assert llm_utils._load_provider_pool() == [
        {
            "base": "https://override.example",
            "key": "override-key",
            "label": "https://override.example",
        }
    ]


def test_provider_pool_accepts_explicit_start_without_env_mutation(monkeypatch):
    """Parallel callers can rotate providers without changing process env."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setenv("SE_API_1_BASE", "https://one.example")
    monkeypatch.setenv("SE_API_1_KEY", "k1")
    monkeypatch.setenv("SE_API_2_BASE", "https://two.example")
    monkeypatch.setenv("SE_API_2_KEY", "k2")
    for index in range(3, 10):
        monkeypatch.delenv(f"SE_API_{index}_BASE", raising=False)
        monkeypatch.delenv(f"SE_API_{index}_KEY", raising=False)
    monkeypatch.setenv("SE_API_PROVIDER_START", "0")

    pool = llm_utils._load_provider_pool(provider_start=1)

    assert [item["base"] for item in pool] == [
        "https://two.example",
        "https://one.example",
    ]
    assert llm_utils.os.environ["SE_API_PROVIDER_START"] == "0"


def test_llm_call_json_forwards_model_and_provider_start(monkeypatch):
    """Callers can avoid mutating ANTHROPIC_MODEL / SE_API_PROVIDER_START."""
    from types import SimpleNamespace

    import spatial_explorer.agents.llm_utils as llm_utils

    captured = {}

    def fake_completion_with_retry(**kwargs):
        captured.update(kwargs)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))]
        )

    monkeypatch.setenv("ANTHROPIC_MODEL", "outer-model")
    monkeypatch.setenv("SE_API_PROVIDER_START", "7")
    monkeypatch.setattr(llm_utils, "_completion_with_retry", fake_completion_with_retry)

    payload = llm_utils.llm_call_json(
        [{"role": "user", "content": "x"}],
        model="inner-model",
        provider_start=3,
    )

    assert payload == {"ok": True}
    assert captured["model"] == "inner-model"
    assert captured["provider_start"] == 3
    assert llm_utils.os.environ["ANTHROPIC_MODEL"] == "outer-model"
    assert llm_utils.os.environ["SE_API_PROVIDER_START"] == "7"
