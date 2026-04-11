"""验证 .env.local 环境变量被 conftest.py 正确加载。"""
import os


def test_anthropic_auth_token_loaded():
    """验证 ANTHROPIC_AUTH_TOKEN 已加载，格式合理。"""
    token = os.getenv("ANTHROPIC_AUTH_TOKEN")
    assert token, "ANTHROPIC_AUTH_TOKEN not loaded from .env.local"
    assert len(token) >= 20, f"token too short: {len(token)} chars"
    assert " " not in token, "token contains whitespace"
    assert "\n" not in token, "token contains newline"
    # 不断言具体前缀，中转商可能用 sk-/oc-/mk- 等不同格式


def test_anthropic_base_url_loaded():
    """ANTHROPIC_BASE_URL 必须指向 openclaudecode.cn。"""
    url = os.getenv("ANTHROPIC_BASE_URL")
    assert url is not None, "ANTHROPIC_BASE_URL not loaded from .env.local"
    assert "autodl.art" in url, f"Unexpected ANTHROPIC_BASE_URL: {url}"


def test_all_models_consistent():
    """
    验证 4 个 model 环境变量值完全一致（全部 = claude-sonnet-4-6）。

    这是 Phase A 的核心约束：全程使用单一模型，任何不一致都说明配置错误。
    """
    expected = "claude-sonnet-4-6"
    model_vars = {
        "ANTHROPIC_MODEL": os.getenv("ANTHROPIC_MODEL"),
        "ANTHROPIC_DEFAULT_SONNET_MODEL": os.getenv("ANTHROPIC_DEFAULT_SONNET_MODEL"),
        "ANTHROPIC_DEFAULT_OPUS_MODEL": os.getenv("ANTHROPIC_DEFAULT_OPUS_MODEL"),
        "ANTHROPIC_DEFAULT_HAIKU_MODEL": os.getenv("ANTHROPIC_DEFAULT_HAIKU_MODEL"),
    }
    for var_name, value in model_vars.items():
        assert value == expected, (
            f"{var_name} = {value!r}, expected {expected!r}. "
            "Phase A requires all 4 model variables to equal claude-sonnet-4-6."
        )
