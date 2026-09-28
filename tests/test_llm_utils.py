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


def test_completion_with_retry_escalates_tokens_on_length_cutoff(monkeypatch):
    """A thinking upstream can spend the whole budget on reasoning and get cut
    off (finish_reason='length') with empty content. We must escalate
    max_tokens on the SAME provider before declaring it empty / failing over."""
    from types import SimpleNamespace

    import spatial_explorer.agents.llm_utils as llm_utils

    cut_off = SimpleNamespace(
        choices=[SimpleNamespace(
            message=SimpleNamespace(content=None), finish_reason="length",
        )]
    )
    good = SimpleNamespace(
        choices=[SimpleNamespace(
            message=SimpleNamespace(content='{"topology_label": "layered"}'),
            finish_reason="stop",
        )]
    )
    calls = []

    def fake_completion(**kwargs):
        calls.append((kwargs["api_base"], kwargs.get("max_tokens")))
        # First (small budget) is cut off mid-thinking; escalated retry succeeds.
        return cut_off if len(calls) == 1 else good

    monkeypatch.setenv("SE_API_1_BASE", "https://only.example")
    monkeypatch.setenv("SE_API_1_KEY", "k1")
    for index in range(2, 10):
        monkeypatch.delenv(f"SE_API_{index}_BASE", raising=False)
        monkeypatch.delenv(f"SE_API_{index}_KEY", raising=False)

    import litellm

    monkeypatch.setattr(litellm, "completion", fake_completion)

    resp = llm_utils._completion_with_retry(
        model="m", messages=[{"role": "user", "content": "x"}], max_tokens=500,
    )

    assert resp is good
    # Same provider both times; second call escalated the budget (no failover).
    assert [c[0] for c in calls] == ["https://only.example", "https://only.example"]
    assert calls[0][1] == 500 and calls[1][1] >= 4000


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


def _stream_harness(monkeypatch, providers=("https://p1.example", "https://p2.example")):
    """Fake litellm: plain calls return one response; stream=True yields text chunks; the chunk builder joins them."""
    from types import SimpleNamespace

    import litellm

    for i, base in enumerate(providers, start=1):
        monkeypatch.setenv(f"SE_API_{i}_BASE", base)
        monkeypatch.setenv(f"SE_API_{i}_KEY", f"k{i}")
    calls = []
    behaviour = {}                                 # base -> list of chunk texts, or an Exception raised mid-stream

    def fake_completion(**kwargs):
        calls.append((kwargs["api_base"], bool(kwargs.get("stream"))))
        if not kwargs.get("stream"):
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="plain answer"),
                                                            finish_reason="stop")])
        plan = behaviour[kwargs["api_base"]]

        def gen():
            for piece in plan:
                if isinstance(piece, Exception):
                    raise piece
                yield piece
        return gen()

    def fake_builder(chunks, messages=None):
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="".join(chunks)),
                                                        finish_reason="stop")])

    monkeypatch.setattr(litellm, "completion", fake_completion)
    monkeypatch.setattr(litellm, "stream_chunk_builder", fake_builder)
    return calls, behaviour


def test_short_prompt_keeps_the_plain_call(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.delenv("SE_LLM_STREAM_MIN_CHARS", raising=False)
    calls, _ = _stream_harness(monkeypatch)
    resp = llm_utils._completion_with_retry(model="m", messages=[{"role": "user", "content": "short"}])
    assert resp.choices[0].message.content == "plain answer"
    assert calls == [("https://p1.example", False)]


def test_long_prompt_is_streamed_and_reassembled(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.delenv("SE_LLM_STREAM_MIN_CHARS", raising=False)
    calls, behaviour = _stream_harness(monkeypatch)
    behaviour["https://p1.example"] = ["This step ", "computes ", "domains."]
    resp = llm_utils._completion_with_retry(model="m", messages=[{"role": "user", "content": "x" * 25000}])
    assert resp.choices[0].message.content == "This step computes domains."
    assert calls == [("https://p1.example", True)]


def test_broken_stream_drops_the_partial_text_and_fails_over(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.delenv("SE_LLM_STREAM_MIN_CHARS", raising=False)
    calls, behaviour = _stream_harness(monkeypatch)
    behaviour["https://p1.example"] = ["half an ans", ConnectionError("connection reset by peer")]
    behaviour["https://p2.example"] = ["complete answer"]
    resp = llm_utils._completion_with_retry(model="m", messages=[{"role": "user", "content": "x" * 25000}])
    assert resp.choices[0].message.content == "complete answer"
    assert calls == [("https://p1.example", True), ("https://p2.example", True)]


def test_streaming_can_be_switched_off(monkeypatch):
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.setenv("SE_LLM_STREAM_MIN_CHARS", "off")
    calls, _ = _stream_harness(monkeypatch)
    resp = llm_utils._completion_with_retry(model="m", messages=[{"role": "user", "content": "x" * 25000}])
    assert resp.choices[0].message.content == "plain answer"
    assert calls == [("https://p1.example", False)]


def test_plain_call_cut_off_by_the_gateway_is_retried_streamed(monkeypatch):
    """A short prompt can still run past the gateway's ~100 s limit at high reasoning effort (HTTP 524); the next
    attempt at the same request streams."""
    import spatial_explorer.agents.llm_utils as llm_utils

    monkeypatch.delenv("SE_LLM_STREAM_MIN_CHARS", raising=False)
    calls, behaviour = _stream_harness(monkeypatch)
    import litellm
    plain = litellm.completion

    def cut_off_first(**kwargs):
        if not kwargs.get("stream") and kwargs["api_base"] == "https://p1.example":
            calls.append((kwargs["api_base"], False))
            raise RuntimeError("litellm.Timeout: OpenAIException - Error code: 524")
        return plain(**kwargs)

    monkeypatch.setattr(litellm, "completion", cut_off_first)
    behaviour["https://p2.example"] = ["streamed ", "answer"]
    resp = llm_utils._completion_with_retry(model="m", messages=[{"role": "user", "content": "short prompt"}])
    assert resp.choices[0].message.content == "streamed answer"
    assert calls == [("https://p1.example", False), ("https://p2.example", True)]
