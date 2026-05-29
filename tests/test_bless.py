"""Unit tests for reproducibility.bless (pure-logic helpers only).

A full integration test (K=2 → replay → pass) belongs in Stage 8 and
needs a real LLM API. This file covers everything that does NOT
require running the pipeline:

- adaptive parallelism math
- argv serialization
- result.json completeness probe
- candidate scoring + winner selection
- golden meta builder
"""
from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from spatial_explorer.reproducibility.bless import (
    _build_golden_meta,
    _has_complete_result,
    _score_candidates,
    _serialize_run_args,
    compute_adaptive_parallelism,
)


# ---------------------------------------------------------------------------
# compute_adaptive_parallelism
# ---------------------------------------------------------------------------

def test_adaptive_parallelism_picks_min_constraint() -> None:
    d = compute_adaptive_parallelism(
        k_target=4,
        gpu_mem_per_run_gb=6.0,
        ram_per_run_gb=10.0,
        max_parallel=4,
        free_gpu_gb=24.0,   # → K_by_gpu = 4
        free_ram_gb=45.0,   # → K_by_ram = 4
    )
    assert d["k_actual"] == 4
    assert d["k_by_gpu"] == 4
    assert d["k_by_ram"] == 4


def test_adaptive_parallelism_gpu_bottleneck() -> None:
    d = compute_adaptive_parallelism(
        k_target=4,
        gpu_mem_per_run_gb=10.0,   # only 24/10 = 2 fits
        ram_per_run_gb=2.0,
        max_parallel=8,
        free_gpu_gb=24.0,
        free_ram_gb=45.0,
    )
    assert d["k_actual"] == 2
    assert d["k_by_gpu"] == 2


def test_adaptive_parallelism_ram_bottleneck() -> None:
    d = compute_adaptive_parallelism(
        k_target=4,
        gpu_mem_per_run_gb=1.0,
        ram_per_run_gb=20.0,
        max_parallel=8,
        free_gpu_gb=48.0,
        free_ram_gb=45.0,      # only 45/20 = 2 fits
    )
    assert d["k_actual"] == 2
    assert d["k_by_ram"] == 2


def test_adaptive_parallelism_max_parallel_cap() -> None:
    d = compute_adaptive_parallelism(
        k_target=8,
        gpu_mem_per_run_gb=1.0,
        ram_per_run_gb=1.0,
        max_parallel=2,            # hard ceiling
        free_gpu_gb=48.0,
        free_ram_gb=45.0,
    )
    assert d["k_actual"] == 2


def test_adaptive_parallelism_floor_at_one() -> None:
    d = compute_adaptive_parallelism(
        k_target=4,
        gpu_mem_per_run_gb=99.0,    # nothing fits
        ram_per_run_gb=99.0,
        max_parallel=4,
        free_gpu_gb=4.0,
        free_ram_gb=4.0,
    )
    assert d["k_actual"] == 1


def test_adaptive_parallelism_no_gpu_no_psutil(monkeypatch) -> None:
    """Both detectors fail → fall back to k_target / max_parallel only."""
    import spatial_explorer.reproducibility.bless as bless_mod
    monkeypatch.setattr(bless_mod, "_detect_free_gpu_mem_gb", lambda: None)
    monkeypatch.setattr(bless_mod, "_detect_free_ram_gb", lambda: None)
    d = compute_adaptive_parallelism(
        k_target=3,
        gpu_mem_per_run_gb=6.0,
        ram_per_run_gb=10.0,
        max_parallel=4,
    )
    assert d["k_actual"] == 3
    assert d["k_by_gpu"] is None
    assert d["k_by_ram"] is None


# ---------------------------------------------------------------------------
# _serialize_run_args
# ---------------------------------------------------------------------------

def _make_args(**over):
    base = dict(
        dataset="dlpfc",
        user_goal="x",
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


def test_serialize_run_args_minimal(tmp_path: Path) -> None:
    args = _make_args()
    argv = _serialize_run_args(args, tmp_path / "cand")
    assert "run_agent.py" in argv
    assert "run" in argv
    assert argv[argv.index("--dataset") + 1] == "dlpfc"
    assert "--output-dir" in argv
    assert str(tmp_path / "cand") in argv
    # Boolean flags absent when False.
    assert "--fast-mode" not in argv
    assert "--direct-mode" not in argv
    assert "--no-scout" not in argv
    assert "--no-clean-obs" not in argv


def test_serialize_run_args_with_flags(tmp_path: Path) -> None:
    args = _make_args(fast_mode=True, direct_mode=True, no_scout=True,
                      clean_obs=False)
    argv = _serialize_run_args(args, tmp_path / "c")
    assert "--fast-mode" in argv
    assert "--direct-mode" in argv
    assert "--no-scout" in argv
    assert "--no-clean-obs" in argv


def test_serialize_run_args_platform_passthrough(tmp_path: Path) -> None:
    args = _make_args(platform="visium")
    argv = _serialize_run_args(args, tmp_path / "c")
    assert argv[argv.index("--platform") + 1] == "visium"


# ---------------------------------------------------------------------------
# _has_complete_result
# ---------------------------------------------------------------------------

def test_has_complete_result_no_file(tmp_path: Path) -> None:
    assert _has_complete_result(tmp_path) is False


def test_has_complete_result_corrupt(tmp_path: Path) -> None:
    (tmp_path / "result.json").write_text("not json", encoding="utf-8")
    assert _has_complete_result(tmp_path) is False


def test_has_complete_result_zero_steps(tmp_path: Path) -> None:
    (tmp_path / "result.json").write_text(
        json.dumps({"report": {"total_steps": 0}}),
        encoding="utf-8",
    )
    assert _has_complete_result(tmp_path) is False


def test_has_complete_result_ok(tmp_path: Path) -> None:
    (tmp_path / "result.json").write_text(
        json.dumps({"report": {"total_steps": 4}}),
        encoding="utf-8",
    )
    assert _has_complete_result(tmp_path) is True


# ---------------------------------------------------------------------------
# _score_candidates + winner ordering
# ---------------------------------------------------------------------------

def _make_candidate_dir(parent: Path, idx: int, ari: float, nmi: float) -> Path:
    cdir = parent / f"candidate_{idx:02d}"
    cdir.mkdir(parents=True, exist_ok=True)
    payload = {
        "report": {
            "total_steps": 4, "completed_steps": 4,
            "replan_events": [], "step_results": [],
        },
        "accuracy": {
            "ari": ari, "nmi": nmi,
            "results": [{"column": "graphst_domains", "ari": ari, "nmi": nmi}],
        },
    }
    (cdir / "result.json").write_text(json.dumps(payload), encoding="utf-8")
    return cdir


def test_score_candidates_orders_correctly(tmp_path: Path) -> None:
    a = _make_candidate_dir(tmp_path, 1, ari=0.30, nmi=0.30)
    b = _make_candidate_dir(tmp_path, 2, ari=0.55, nmi=0.55)
    c = _make_candidate_dir(tmp_path, 3, ari=0.40, nmi=0.40)
    scored = _score_candidates([a, b, c])
    assert [s["candidate_id"] for s in scored] == [1, 2, 3]
    assert scored[1]["score"] > scored[2]["score"] > scored[0]["score"]


def test_score_candidates_handles_missing_result(tmp_path: Path) -> None:
    a = _make_candidate_dir(tmp_path, 1, ari=0.5, nmi=0.5)
    missing = tmp_path / "candidate_02"
    missing.mkdir()
    scored = _score_candidates([a, missing])
    assert scored[0]["score"] > 0.0
    assert scored[1]["score"] == 0.0
    assert "error" in scored[1]["breakdown"]


# ---------------------------------------------------------------------------
# _build_golden_meta
# ---------------------------------------------------------------------------

def test_build_golden_meta_schema(tmp_path: Path) -> None:
    args = _make_args()
    args.k = 2
    args.parallel = 1
    cdir1 = _make_candidate_dir(tmp_path, 1, ari=0.4, nmi=0.4)
    cdir2 = _make_candidate_dir(tmp_path, 2, ari=0.6, nmi=0.6)
    scored = _score_candidates([cdir1, cdir2])
    winner_idx = 1   # candidate_02 has higher ari
    meta = _build_golden_meta(
        args=args,
        dataset_key="dlpfc",
        scored=scored,
        winner_idx=winner_idx,
        candidate_dirs=[cdir1, cdir2],
        parallelism_debug={"k_actual": 1, "free_gpu_gb": None},
        data_h5ad_path=None,
    )
    # Mandatory keys.
    for key in (
        "golden_version", "dataset", "created_at",
        "selected_candidate", "scoring_breakdown",
        "environment_snapshot", "data_fingerprint",
        "cli_args", "parallelism", "replay_history",
    ):
        assert key in meta, f"missing key {key!r}"
    assert meta["dataset"] == "dlpfc"
    assert meta["selected_candidate"]["candidate_id"] == 2
    assert isinstance(meta["scoring_breakdown"], list)
    assert len(meta["scoring_breakdown"]) == 2
    assert meta["replay_history"] == []
    assert meta["cli_args"]["k"] == 2
    # Environment snapshot has at least git + python.
    env = meta["environment_snapshot"]
    assert isinstance(env, dict)
    assert "git" in env or "python_version" in env
