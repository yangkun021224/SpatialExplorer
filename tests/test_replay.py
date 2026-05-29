"""Unit tests for reproducibility.replay (pure-logic helpers).

End-to-end ``replay --strict`` integration belongs in Stage 8 (it
needs a real LLM-generated golden notebook). This file covers the
pure-logic surface:

- ``_diff_cli_args``
- ``_age_days``
- ``_prior_unresolved_failures``
- ``gate_check`` (each gate exercised in isolation)
- ``_execute_notebook`` on a small synthetic notebook
- ``_append_replay_history`` round-trip
"""
from __future__ import annotations

import datetime
import json
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from spatial_explorer.reproducibility.replay import (
    _GATING_CLI_KEYS,
    _age_days,
    _append_replay_history,
    _diff_cli_args,
    _execute_notebook,
    _prior_unresolved_failures,
    _summarize_args,
    gate_check,
)


# ---------------------------------------------------------------------------
# _diff_cli_args
# ---------------------------------------------------------------------------

def test_diff_cli_args_returns_empty_when_equal() -> None:
    g = {k: "x" for k in _GATING_CLI_KEYS}
    c = dict(g)
    assert _diff_cli_args(g, c) == {}


def test_diff_cli_args_reports_only_differing_keys() -> None:
    g = {k: "x" for k in _GATING_CLI_KEYS}
    c = dict(g)
    c["max_steps"] = "y"
    c["platform"] = "visium"
    g["platform"] = "auto"
    d = _diff_cli_args(g, c)
    assert set(d.keys()) == {"max_steps", "platform"}
    assert d["max_steps"] == {"golden": "x", "current": "y"}


def test_diff_cli_args_ignores_non_gating_keys() -> None:
    g = {"max_steps": 4, "output_dir": "/a"}
    c = {"max_steps": 4, "output_dir": "/b"}
    assert _diff_cli_args(g, c) == {}


# ---------------------------------------------------------------------------
# _age_days
# ---------------------------------------------------------------------------

def test_age_days_returns_none_for_missing() -> None:
    assert _age_days(None) is None
    assert _age_days("") is None
    assert _age_days("not a date") is None


def test_age_days_handles_utc_iso() -> None:
    past = (datetime.datetime.now(datetime.timezone.utc)
            - datetime.timedelta(days=42))
    age = _age_days(past.isoformat())
    assert age is not None
    assert 41.9 < age < 42.1


def test_age_days_treats_naive_as_utc() -> None:
    past = datetime.datetime.utcnow() - datetime.timedelta(days=5)
    age = _age_days(past.isoformat())
    assert age is not None
    assert 4.9 < age < 5.1


# ---------------------------------------------------------------------------
# _prior_unresolved_failures
# ---------------------------------------------------------------------------

def test_prior_unresolved_failures_filters_correctly() -> None:
    meta = {"replay_history": [
        {"status": "ok", "resolved": True},
        {"status": "failed", "resolved": True},
        {"status": "failed", "resolved": False, "first_failing_cell": 3},
        {"status": "gate_failed", "resolved": False},
    ]}
    out = _prior_unresolved_failures(meta)
    # Only entries with status=='failed' AND not resolved.
    assert len(out) == 1
    assert out[0]["first_failing_cell"] == 3


def test_prior_unresolved_failures_no_history() -> None:
    assert _prior_unresolved_failures({}) == []
    assert _prior_unresolved_failures({"replay_history": None}) == []


# ---------------------------------------------------------------------------
# gate_check — exercise each gate in isolation
# ---------------------------------------------------------------------------

def _make_args(**over):
    base = dict(
        dataset="dlpfc",
        max_debate_rounds=3,
        max_iterations=3,
        max_steps=4,
        fast_mode=False,
        direct_mode=False,
        tool_selection_mode="hybrid",
        clean_obs=True,
        platform="auto",
        no_scout=False,
    )
    base.update(over)
    return SimpleNamespace(**base)


def _write_h5ad_lookalike(tmp_path: Path, content: bytes) -> Path:
    p = tmp_path / "data.h5"
    p.write_bytes(content)
    return p


def _baseline_meta(env_snapshot: dict[str, Any], sha: str | None = "deadbeef",
                   created_at: str | None = None,
                   cli_args: dict[str, Any] | None = None) -> dict[str, Any]:
    if created_at is None:
        created_at = datetime.datetime.now(datetime.timezone.utc).isoformat()
    if cli_args is None:
        cli_args = _summarize_args(_make_args())
    return {
        "golden_version": "1.0.0",
        "dataset": "dlpfc",
        "created_at": created_at,
        "data_fingerprint": {"sha256": sha, "path": "data.h5"},
        "environment_snapshot": env_snapshot,
        "cli_args": cli_args,
        "replay_history": [],
    }


def test_gate_check_all_pass(monkeypatch, tmp_path) -> None:
    """When everything matches → empty failures dict."""
    import spatial_explorer.reproducibility.replay as replay_mod
    h5 = _write_h5ad_lookalike(tmp_path, b"data-bytes-A")
    # Stub env capture to match the golden snapshot exactly.
    env = {"python": {"version": "3.10.14"}, "key_packages": {"numpy": "1.26.0"}}
    monkeypatch.setattr(
        "spatial_explorer.reproducibility.environment.capture_environment_snapshot",
        lambda: env,
    )
    # Inject matching fingerprint by computing it once.
    from spatial_explorer.reproducibility.environment import compute_data_fingerprint
    fp = compute_data_fingerprint(h5)
    meta = _baseline_meta(env, sha=fp["sha256"])

    failures = gate_check(
        meta,
        current_h5ad=h5,
        current_args=_summarize_args(_make_args()),
        golden_max_age_days=180,
    )
    assert failures == {}


def test_gate_check_data_sha_mismatch(monkeypatch, tmp_path) -> None:
    import spatial_explorer.reproducibility.replay as replay_mod
    h5 = _write_h5ad_lookalike(tmp_path, b"current-data")
    env = {"python": {"version": "3.10.14"}, "key_packages": {}}
    monkeypatch.setattr(
        "spatial_explorer.reproducibility.environment.capture_environment_snapshot",
        lambda: env,
    )
    meta = _baseline_meta(env, sha="not-matching-sha")
    failures = gate_check(
        meta, current_h5ad=h5,
        current_args=_summarize_args(_make_args()),
        golden_max_age_days=180,
    )
    assert "data_sha" in failures
    assert failures["data_sha"]["golden"] == "not-matching-sha"


def test_gate_check_python_minor_mismatch(monkeypatch, tmp_path) -> None:
    """Different minor version (3.10 vs 3.11) → python_minor failure."""
    h5 = _write_h5ad_lookalike(tmp_path, b"x")
    from spatial_explorer.reproducibility.environment import compute_data_fingerprint
    fp = compute_data_fingerprint(h5)

    golden_env = {"python": {"version": "3.10.14"}, "key_packages": {}}
    current_env = {"python": {"version": "3.11.5"}, "key_packages": {}}
    monkeypatch.setattr(
        "spatial_explorer.reproducibility.environment.capture_environment_snapshot",
        lambda: current_env,
    )
    meta = _baseline_meta(golden_env, sha=fp["sha256"])
    failures = gate_check(
        meta, current_h5ad=h5,
        current_args=_summarize_args(_make_args()),
        golden_max_age_days=180,
    )
    assert "python_minor" in failures
    assert failures["python_minor"]["golden"] == "3.10.14"


def test_gate_check_python_patch_does_not_trip(monkeypatch, tmp_path) -> None:
    """Different patch version (3.10.14 vs 3.10.15) → no failure."""
    h5 = _write_h5ad_lookalike(tmp_path, b"x")
    from spatial_explorer.reproducibility.environment import compute_data_fingerprint
    fp = compute_data_fingerprint(h5)
    golden_env = {"python": {"version": "3.10.14"}, "key_packages": {}}
    current_env = {"python": {"version": "3.10.15"}, "key_packages": {}}
    monkeypatch.setattr(
        "spatial_explorer.reproducibility.environment.capture_environment_snapshot",
        lambda: current_env,
    )
    meta = _baseline_meta(golden_env, sha=fp["sha256"])
    failures = gate_check(
        meta, current_h5ad=h5,
        current_args=_summarize_args(_make_args()),
        golden_max_age_days=180,
    )
    assert "python_minor" not in failures


def test_gate_check_key_package_diff(monkeypatch, tmp_path) -> None:
    h5 = _write_h5ad_lookalike(tmp_path, b"x")
    from spatial_explorer.reproducibility.environment import compute_data_fingerprint
    fp = compute_data_fingerprint(h5)
    golden_env = {"python": {"version": "3.10.14"},
                  "key_packages": {"numpy": "1.26.0", "scanpy": "1.10.0"}}
    current_env = {"python": {"version": "3.10.14"},
                   "key_packages": {"numpy": "1.26.4", "scanpy": "1.10.0"}}
    monkeypatch.setattr(
        "spatial_explorer.reproducibility.environment.capture_environment_snapshot",
        lambda: current_env,
    )
    meta = _baseline_meta(golden_env, sha=fp["sha256"])
    failures = gate_check(
        meta, current_h5ad=h5,
        current_args=_summarize_args(_make_args()),
        golden_max_age_days=180,
    )
    assert "key_packages" in failures
    assert "numpy" in failures["key_packages"]


def test_gate_check_cli_arg_diff(monkeypatch, tmp_path) -> None:
    h5 = _write_h5ad_lookalike(tmp_path, b"x")
    from spatial_explorer.reproducibility.environment import compute_data_fingerprint
    fp = compute_data_fingerprint(h5)
    env = {"python": {"version": "3.10.14"}, "key_packages": {}}
    monkeypatch.setattr(
        "spatial_explorer.reproducibility.environment.capture_environment_snapshot",
        lambda: env,
    )
    meta = _baseline_meta(env, sha=fp["sha256"])
    failures = gate_check(
        meta, current_h5ad=h5,
        current_args=_summarize_args(_make_args(max_steps=8)),
        golden_max_age_days=180,
    )
    assert "cli_args" in failures
    assert "max_steps" in failures["cli_args"]


def test_gate_check_age_expired(monkeypatch, tmp_path) -> None:
    h5 = _write_h5ad_lookalike(tmp_path, b"x")
    from spatial_explorer.reproducibility.environment import compute_data_fingerprint
    fp = compute_data_fingerprint(h5)
    env = {"python": {"version": "3.10.14"}, "key_packages": {}}
    monkeypatch.setattr(
        "spatial_explorer.reproducibility.environment.capture_environment_snapshot",
        lambda: env,
    )
    long_ago = (datetime.datetime.now(datetime.timezone.utc)
                - datetime.timedelta(days=200)).isoformat()
    meta = _baseline_meta(env, sha=fp["sha256"], created_at=long_ago)
    failures = gate_check(
        meta, current_h5ad=h5,
        current_args=_summarize_args(_make_args()),
        golden_max_age_days=180,
    )
    assert "age" in failures
    assert failures["age"]["age_days"] > 180


def test_gate_check_age_disabled_when_zero(monkeypatch, tmp_path) -> None:
    h5 = _write_h5ad_lookalike(tmp_path, b"x")
    from spatial_explorer.reproducibility.environment import compute_data_fingerprint
    fp = compute_data_fingerprint(h5)
    env = {"python": {"version": "3.10.14"}, "key_packages": {}}
    monkeypatch.setattr(
        "spatial_explorer.reproducibility.environment.capture_environment_snapshot",
        lambda: env,
    )
    long_ago = (datetime.datetime.now(datetime.timezone.utc)
                - datetime.timedelta(days=999)).isoformat()
    meta = _baseline_meta(env, sha=fp["sha256"], created_at=long_ago)
    failures = gate_check(
        meta, current_h5ad=h5,
        current_args=_summarize_args(_make_args()),
        golden_max_age_days=0,    # disabled
    )
    assert "age" not in failures


def test_gate_check_prior_failures(monkeypatch, tmp_path) -> None:
    h5 = _write_h5ad_lookalike(tmp_path, b"x")
    from spatial_explorer.reproducibility.environment import compute_data_fingerprint
    fp = compute_data_fingerprint(h5)
    env = {"python": {"version": "3.10.14"}, "key_packages": {}}
    monkeypatch.setattr(
        "spatial_explorer.reproducibility.environment.capture_environment_snapshot",
        lambda: env,
    )
    meta = _baseline_meta(env, sha=fp["sha256"])
    meta["replay_history"] = [
        {"status": "failed", "resolved": False, "error": "boom"},
    ]
    failures = gate_check(
        meta, current_h5ad=h5,
        current_args=_summarize_args(_make_args()),
        golden_max_age_days=180,
    )
    assert "prior_failures" in failures
    assert failures["prior_failures"]["count"] == 1


# ---------------------------------------------------------------------------
# _execute_notebook
# ---------------------------------------------------------------------------

def _write_synth_notebook(path: Path, cells: list[str]) -> None:
    import nbformat
    nb = nbformat.v4.new_notebook()
    nb.cells = [nbformat.v4.new_code_cell(c) for c in cells]
    with open(path, "w", encoding="utf-8") as f:
        nbformat.write(nb, f)


def test_execute_notebook_success(tmp_path: Path) -> None:
    src = tmp_path / "src.ipynb"
    dst = tmp_path / "dst.ipynb"
    _write_synth_notebook(src, ["x = 1 + 1", "print(x)"])
    out = _execute_notebook(src, dst, timeout_sec=60)
    assert out["success"] is True
    assert out["executed_cells"] == 2
    assert out["total_cells"] == 2
    assert out["first_failing_cell"] is None
    assert dst.exists()


def test_execute_notebook_failure_records_first_cell(tmp_path: Path) -> None:
    src = tmp_path / "src.ipynb"
    dst = tmp_path / "dst.ipynb"
    _write_synth_notebook(src, [
        "x = 1",
        "raise RuntimeError('boom')",
        "y = 2",
    ])
    out = _execute_notebook(src, dst, timeout_sec=60)
    assert out["success"] is False
    assert out["first_failing_cell"] == 1
    assert "boom" in (out["error"] or "") or "RuntimeError" in (out["error"] or "")
    assert dst.exists()


# ---------------------------------------------------------------------------
# _append_replay_history
# ---------------------------------------------------------------------------

def test_append_replay_history_roundtrip(tmp_path: Path) -> None:
    golden_dir = tmp_path / "golden"
    golden_dir.mkdir()
    meta_path = golden_dir / "golden_meta.json"
    meta_path.write_text(json.dumps({"replay_history": []}), encoding="utf-8")

    assert _append_replay_history(golden_dir, {"status": "ok"}) is True
    assert _append_replay_history(golden_dir, {"status": "failed"}) is True

    with open(meta_path, "r", encoding="utf-8") as f:
        meta = json.load(f)
    assert len(meta["replay_history"]) == 2
    assert meta["replay_history"][0]["status"] == "ok"


def test_append_replay_history_missing_meta(tmp_path: Path) -> None:
    """Returns False, does not raise, when golden_meta.json is missing."""
    assert _append_replay_history(tmp_path, {"x": 1}) is False


def test_append_replay_history_creates_list_when_absent(tmp_path: Path) -> None:
    meta_path = tmp_path / "golden_meta.json"
    meta_path.write_text(json.dumps({"other": "field"}), encoding="utf-8")
    assert _append_replay_history(tmp_path, {"status": "ok"}) is True
    meta = json.loads(meta_path.read_text())
    assert isinstance(meta["replay_history"], list)
    assert len(meta["replay_history"]) == 1


# ---------------------------------------------------------------------------
# _summarize_args
# ---------------------------------------------------------------------------

def test_summarize_args_projects_to_gating_keys() -> None:
    args = _make_args(max_steps=7, output_dir="/tmp/irrelevant")
    s = _summarize_args(args)
    assert set(s.keys()) == set(_GATING_CLI_KEYS)
    assert s["max_steps"] == 7
    assert "output_dir" not in s
