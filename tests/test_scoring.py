"""Unit tests for reproducibility.scoring.

Covers:
- Ideal run (real tool produced canonical column, ARI/NMI good, no fixes)
- All-fallback run (real tool selected, no canonical column → score drops)
- No spatial-domain step (real_tool_ratio defaults to 1.0)
- Fix-count saturation
- Step-completion partial credit
- Missing-field tolerance (never raises)
- Weight override
- rank_candidates ordering and tie-stability
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from spatial_explorer.reproducibility.scoring import (
    FIX_CAP,
    rank_candidates,
    score_run,
)


_WEIGHTS = {
    "w_ari": 0.50,
    "w_nmi": 0.20,
    "w_real_tool": 0.15,
    "w_fix": 0.10,
    "w_step": 0.05,
}


def _write_result(tmp_path: Path, payload: dict, name: str = "result.json") -> str:
    p = tmp_path / name
    p.write_text(json.dumps(payload), encoding="utf-8")
    return str(p)


def test_weights_sum_to_one() -> None:
    assert abs(sum(_WEIGHTS.values()) - 1.0) < 1e-9


def test_ideal_run_max_score(tmp_path: Path) -> None:
    """ARI=1, NMI=1, real tool produced, no fixes, all steps done → score=1.0."""
    payload = {
        "metadata": {"dataset": "test"},
        "report": {
            "total_steps": 5,
            "completed_steps": 5,
            "replan_events": [],
            "step_results": [
                {"skill_category": "spatial_domain_detection",
                 "selected_tools": ["GraphST"]},
            ],
        },
        "accuracy": {
            "ari": 1.0,
            "nmi": 1.0,
            "results": [
                {"column": "graphst_domains", "ari": 1.0, "nmi": 1.0},
            ],
        },
    }
    out = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    assert out["score"] == pytest.approx(1.0, abs=1e-6)
    bd = out["breakdown"]
    assert bd["real_tool_ratio"] == 1.0
    assert "graphst" in bd["real_tool_debug"]["delivered_real_tools"]


def test_all_fallback_drops_real_tool_term(tmp_path: Path) -> None:
    """Real tool selected but no canonical column produced → real_tool_ratio=0."""
    payload = {
        "report": {
            "total_steps": 4,
            "completed_steps": 4,
            "replan_events": [],
            "step_results": [
                {"skill_category": "spatial_domain_detection",
                 "selected_tools": ["GraphST", "STAGATE"]},
            ],
        },
        "accuracy": {
            # Top-level numbers exist but no canonical real-tool column.
            "ari": 0.30,
            "nmi": 0.45,
            "results": [
                {"column": "graphst_leiden_fallback", "ari": 0.30, "nmi": 0.45},
            ],
        },
    }
    out = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    bd = out["breakdown"]
    assert bd["real_tool_ratio"] == 0.0
    # ARI falls back to top-level since no canonical column in accuracy.results
    assert bd["ari_raw"] == pytest.approx(0.30)
    expected = (
        0.50 * 0.30 + 0.20 * 0.45 + 0.15 * 0.0
        + 0.10 * 1.0 + 0.05 * 1.0
    )
    assert out["score"] == pytest.approx(expected, abs=1e-6)


def test_partial_real_tool_delivery(tmp_path: Path) -> None:
    """2 real tools selected, 1 produced canonical → ratio=0.5."""
    payload = {
        "report": {
            "total_steps": 5,
            "completed_steps": 5,
            "replan_events": [],
            "step_results": [
                {"skill_category": "spatial_domain_detection",
                 "selected_tools": ["GraphST", "STAGATE"]},
            ],
        },
        "accuracy": {
            "ari": 0.55,
            "nmi": 0.62,
            "results": [
                {"column": "stagate_domains", "ari": 0.55, "nmi": 0.62},
                {"column": "graphst_leiden_fallback", "ari": 0.35, "nmi": 0.41},
            ],
        },
    }
    out = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    bd = out["breakdown"]
    assert bd["real_tool_ratio"] == pytest.approx(0.5)
    assert bd["ari_raw"] == pytest.approx(0.55)
    assert bd["real_tool_debug"]["delivered_real_tools"] == ["stagate"]


def test_new_real_tool_delivery_counts(tmp_path: Path) -> None:
    """New SDD tools should count as real-tool canonical outputs."""
    payload = {
        "report": {
            "total_steps": 2,
            "completed_steps": 2,
            "replan_events": [],
            "step_results": [
                {"skill_category": "spatial_domain_detection",
                 "selected_tools": ["ADEPT", "SpatialMGCN"]},
            ],
        },
        "accuracy": {
            "ari": 0.58,
            "nmi": 0.60,
            "results": [
                {"column": "adept_domains", "ari": 0.58, "nmi": 0.60},
                {"column": "spatialmgcn_domains", "ari": 0.41, "nmi": 0.49},
            ],
        },
    }
    out = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    bd = out["breakdown"]
    assert bd["real_tool_ratio"] == 1.0
    assert bd["real_tool_debug"]["delivered_real_tools"] == ["adept", "spatialmgcn"]


def test_no_spatial_domain_step_neutral_ratio(tmp_path: Path) -> None:
    """Plan has no spatial_domain_detection step → real_tool_ratio defaults to 1.0."""
    payload = {
        "report": {
            "total_steps": 3,
            "completed_steps": 3,
            "replan_events": [],
            "step_results": [
                {"skill_category": "spatial_variable_genes",
                 "selected_tools": ["squidpy"]},
            ],
        },
        "accuracy": {"ari": 0.0, "nmi": 0.0, "results": []},
    }
    out = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    assert out["breakdown"]["real_tool_ratio"] == 1.0


def test_fix_count_saturation(tmp_path: Path) -> None:
    """fix_count >= FIX_CAP → fix_term = 0."""
    payload = {
        "report": {
            "total_steps": 5,
            "completed_steps": 5,
            "replan_events": [{"reason": f"r{i}"} for i in range(FIX_CAP + 3)],
            "step_results": [
                {"skill_category": "spatial_domain_detection",
                 "selected_tools": ["BANKSY"]},
            ],
        },
        "accuracy": {
            "ari": 0.50,
            "nmi": 0.50,
            "results": [{"column": "banksy_domains", "ari": 0.50, "nmi": 0.50}],
        },
    }
    out = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    assert out["breakdown"]["fix_term"] == 0.0
    # Score should still be > 0 from ARI/NMI/real_tool/step terms.
    assert 0.0 < out["score"] < 1.0


def test_step_completion_partial(tmp_path: Path) -> None:
    """2/5 steps complete → step_completion = 0.4."""
    payload = {
        "report": {
            "total_steps": 5,
            "completed_steps": 2,
            "replan_events": [],
            "step_results": [],
        },
        "accuracy": {"ari": 0.0, "nmi": 0.0, "results": []},
    }
    out = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    assert out["breakdown"]["step_completion"] == pytest.approx(0.4)


def test_missing_fields_no_raise(tmp_path: Path) -> None:
    """Empty payload still returns finite score in [0, 1]."""
    out = score_run(_write_result(tmp_path, {}), weights=_WEIGHTS)
    assert 0.0 <= out["score"] <= 1.0
    # With everything empty, real_tool defaults to 1.0, fix_term=1.0, step=1.0,
    # ARI=NMI=0 → score = 0.15 + 0.10 + 0.05 = 0.30
    assert out["score"] == pytest.approx(0.30, abs=1e-6)


def test_corrupt_json_returns_zero(tmp_path: Path) -> None:
    p = tmp_path / "result.json"
    p.write_text("{ not json", encoding="utf-8")
    out = score_run(str(p), weights=_WEIGHTS)
    assert out["score"] == 0.0
    assert "error" in out["breakdown"]


def test_nonexistent_path_returns_zero() -> None:
    out = score_run("/nonexistent/result.json", weights=_WEIGHTS)
    assert out["score"] == 0.0
    assert "error" in out["breakdown"]


def test_negative_ari_clipped_to_zero(tmp_path: Path) -> None:
    """Adjusted Rand Index can be negative — must be clipped, not negate score."""
    payload = {
        "report": {
            "total_steps": 1,
            "completed_steps": 1,
            "replan_events": [],
            "step_results": [],
        },
        "accuracy": {
            "ari": -0.10,
            "nmi": 0.0,
            "results": [{"column": "graphst_domains", "ari": -0.10, "nmi": 0.0}],
        },
    }
    out = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    assert out["breakdown"]["ari_norm"] == 0.0
    assert out["score"] >= 0.0


def test_weight_override(tmp_path: Path) -> None:
    payload = {
        "report": {
            "total_steps": 1, "completed_steps": 1,
            "replan_events": [], "step_results": [],
        },
        "accuracy": {
            "ari": 1.0, "nmi": 1.0,
            "results": [{"column": "graphst_domains", "ari": 1.0, "nmi": 1.0}],
        },
    }
    # All weight on ARI.
    custom = {"w_ari": 1.0, "w_nmi": 0.0, "w_real_tool": 0.0,
              "w_fix": 0.0, "w_step": 0.0}
    out = score_run(_write_result(tmp_path, payload), weights=custom)
    assert out["score"] == pytest.approx(1.0, abs=1e-6)


def test_rank_candidates_orders_descending(tmp_path: Path) -> None:
    def payload(ari: float) -> dict:
        return {
            "report": {
                "total_steps": 1, "completed_steps": 1,
                "replan_events": [], "step_results": [],
            },
            "accuracy": {
                "ari": ari, "nmi": ari,
                "results": [{"column": "stagate_domains", "ari": ari, "nmi": ari}],
            },
        }
    paths = [
        _write_result(tmp_path, payload(0.3), name="r1.json"),
        _write_result(tmp_path, payload(0.7), name="r2.json"),
        _write_result(tmp_path, payload(0.5), name="r3.json"),
    ]
    ranked = rank_candidates(paths, weights=_WEIGHTS)
    assert [r["result_path"].rsplit("/", 1)[-1] for r in ranked] == \
        ["r2.json", "r3.json", "r1.json"]


def test_rank_candidates_stable_on_ties(tmp_path: Path) -> None:
    def payload() -> dict:
        return {
            "report": {
                "total_steps": 1, "completed_steps": 1,
                "replan_events": [], "step_results": [],
            },
            "accuracy": {
                "ari": 0.5, "nmi": 0.5,
                "results": [{"column": "novae_domains", "ari": 0.5, "nmi": 0.5}],
            },
        }
    paths = [
        _write_result(tmp_path, payload(), name="a.json"),
        _write_result(tmp_path, payload(), name="b.json"),
        _write_result(tmp_path, payload(), name="c.json"),
    ]
    ranked = rank_candidates(paths, weights=_WEIGHTS)
    assert [r["result_path"].rsplit("/", 1)[-1] for r in ranked] == \
        ["a.json", "b.json", "c.json"]


def test_real_tool_credit_excludes_dummy_columns(tmp_path: Path) -> None:
    """``best_domains`` and ``spatial_leiden`` are NOT canonical real-tool names."""
    payload = {
        "report": {
            "total_steps": 1, "completed_steps": 1,
            "replan_events": [],
            "step_results": [
                {"skill_category": "spatial_domain_detection",
                 "selected_tools": ["GraphST"]},
            ],
        },
        "accuracy": {
            "ari": 0.9,
            "nmi": 0.9,
            "results": [
                {"column": "best_domains", "ari": 0.9, "nmi": 0.9},
                {"column": "spatial_leiden", "ari": 0.4, "nmi": 0.4},
            ],
        },
    }
    out = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    assert out["breakdown"]["real_tool_ratio"] == 0.0
    # ARI falls back to top-level since no canonical column in results.
    assert out["breakdown"]["ari_raw"] == pytest.approx(0.9)


def test_default_weights_match_config(tmp_path: Path) -> None:
    """When weights=None, scoring uses CONFIG.reproducibility values."""
    payload = {
        "report": {
            "total_steps": 1, "completed_steps": 1,
            "replan_events": [], "step_results": [],
        },
        "accuracy": {
            "ari": 1.0, "nmi": 1.0,
            "results": [{"column": "graphst_domains", "ari": 1.0, "nmi": 1.0}],
        },
    }
    out_default = score_run(_write_result(tmp_path, payload))
    out_explicit = score_run(_write_result(tmp_path, payload), weights=_WEIGHTS)
    assert out_default["score"] == pytest.approx(out_explicit["score"], abs=1e-6)
