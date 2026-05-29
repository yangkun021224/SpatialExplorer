"""Unit tests for the unified runtime config loader."""
from __future__ import annotations

import os
from pathlib import Path

from spatial_explorer.config import (
    CONFIG,
    RuntimeConfig,
    load_config,
    reload_config,
)


def test_defaults_present():
    c = RuntimeConfig()
    assert c.api.model == "claude-sonnet-4-6"
    assert c.retry.jupyter_execution_max_attempts == 3
    assert c.retry.tool_call_max_attempts == 3
    assert c.retry.max_fix_steps_per_run == 2
    assert c.fidelity.detect_silent_tool_failure is True
    assert c.moderator.early_stop_threshold == 9.0


def test_yaml_overrides_defaults(tmp_path):
    yp = tmp_path / "runtime.yaml"
    yp.write_text(
        "retry:\n"
        "  tool_call_max_attempts: 7\n"
        "fidelity:\n"
        "  detect_silent_tool_failure: false\n"
        "moderator:\n"
        "  early_stop_threshold: 8.5\n"
    )
    c = load_config(yp)
    assert c.retry.tool_call_max_attempts == 7
    assert c.fidelity.detect_silent_tool_failure is False
    assert c.moderator.early_stop_threshold == 8.5
    # untouched fields keep defaults
    assert c.retry.jupyter_execution_max_attempts == 3


def test_yaml_unknown_section_ignored(tmp_path):
    yp = tmp_path / "runtime.yaml"
    yp.write_text("unknown_section:\n  foo: bar\nretry:\n  tool_call_max_attempts: 5\n")
    c = load_config(yp)
    assert c.retry.tool_call_max_attempts == 5


def test_yaml_unknown_key_ignored(tmp_path):
    yp = tmp_path / "runtime.yaml"
    yp.write_text("retry:\n  tool_call_max_attempts: 4\n  bogus_field: 99\n")
    c = load_config(yp)
    assert c.retry.tool_call_max_attempts == 4


def test_env_overrides_yaml(tmp_path, monkeypatch):
    yp = tmp_path / "runtime.yaml"
    yp.write_text("retry:\n  tool_call_max_attempts: 4\n")
    monkeypatch.setenv("SE_TOOL_RETRY_MAX", "9")
    c = load_config(yp)
    assert c.retry.tool_call_max_attempts == 9


def test_env_bool_parsing(monkeypatch):
    for truthy in ("1", "true", "TRUE", "yes", "on"):
        monkeypatch.setenv("SE_DETECT_SILENT_FAILURE", truthy)
        c = load_config()
        assert c.fidelity.detect_silent_tool_failure is True
    for falsy in ("0", "false", "no", "off"):
        monkeypatch.setenv("SE_DETECT_SILENT_FAILURE", falsy)
        c = load_config()
        assert c.fidelity.detect_silent_tool_failure is False


def test_env_invalid_int_falls_back(monkeypatch):
    monkeypatch.setenv("SE_TOOL_RETRY_MAX", "not-a-number")
    c = load_config()
    assert c.retry.tool_call_max_attempts == 3  # default


def test_reload_mutates_singleton(monkeypatch):
    monkeypatch.setenv("SE_TOOL_RETRY_MAX", "12")
    reload_config()
    assert CONFIG.retry.tool_call_max_attempts == 12


def test_missing_yaml_falls_back_to_defaults(tmp_path):
    missing = tmp_path / "nope.yaml"
    c = load_config(missing)
    # Should still produce valid defaults
    assert c.retry.tool_call_max_attempts == 3


def test_to_dict_roundtrip():
    c = RuntimeConfig()
    d = c.to_dict()
    assert "api" in d and "retry" in d and "fidelity" in d
    assert d["retry"]["tool_call_max_attempts"] == 3
