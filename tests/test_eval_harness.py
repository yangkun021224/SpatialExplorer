"""Unit tests for reproducibility.eval_harness (pure-logic helpers).

End-to-end K_eval runs (subprocess launching, parallelism) are
exercised in Stage 8. This file covers the helpers that don't spawn
real subprocesses:

- ``_load_state`` / ``_save_state`` round-trip + corruption tolerance
- CSV header / append correctness
- ``_score_run_to_row`` on missing / corrupt / valid result.json
- ``_summarize_rows`` mean / std / IQR
- ``_read_csv_rows`` type coercion
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from spatial_explorer.reproducibility.eval_harness import (
    _CSV_COLUMNS,
    _append_csv_row,
    _ensure_csv_header,
    _load_state,
    _read_csv_rows,
    _save_state,
    _score_run_to_row,
    _summarize_rows,
)


# ---------------------------------------------------------------------------
# state.json round-trip
# ---------------------------------------------------------------------------

def test_load_state_missing_returns_default(tmp_path: Path) -> None:
    out = _load_state(tmp_path / "absent.json")
    assert out == {"completed_runs": [], "started_at": None}


def test_load_state_corrupt_returns_default(tmp_path: Path) -> None:
    p = tmp_path / "s.json"
    p.write_text("{not json", encoding="utf-8")
    out = _load_state(p)
    assert out["completed_runs"] == []


def test_state_round_trip(tmp_path: Path) -> None:
    p = tmp_path / "s.json"
    _save_state(p, {"completed_runs": [1, 2, 3], "started_at": "2026-05-21T12:00:00Z"})
    out = _load_state(p)
    assert out["completed_runs"] == [1, 2, 3]
    assert out["started_at"] == "2026-05-21T12:00:00Z"


def test_save_state_atomic(tmp_path: Path) -> None:
    """Tmpfile must not linger after a successful save."""
    p = tmp_path / "s.json"
    _save_state(p, {"completed_runs": [], "started_at": None})
    leftover = list(tmp_path.glob("*.tmp"))
    assert leftover == []


# ---------------------------------------------------------------------------
# CSV write/read
# ---------------------------------------------------------------------------

def test_ensure_csv_header_creates_with_columns(tmp_path: Path) -> None:
    p = tmp_path / "a.csv"
    _ensure_csv_header(p)
    text = p.read_text(encoding="utf-8")
    for col in _CSV_COLUMNS:
        assert col in text


def test_ensure_csv_header_idempotent(tmp_path: Path) -> None:
    p = tmp_path / "a.csv"
    _ensure_csv_header(p)
    before = p.read_text(encoding="utf-8")
    _ensure_csv_header(p)   # second call must not duplicate.
    assert p.read_text(encoding="utf-8") == before


def test_append_csv_row_writes(tmp_path: Path) -> None:
    p = tmp_path / "a.csv"
    _append_csv_row(p, {
        "run_id": 1,
        "completed": True,
        "score": 0.42,
        "ari": 0.55,
        "nmi": 0.50,
        "real_tool_ratio": 1.0,
        "fix_count": 0,
        "elapsed_sec": 123.45,
        "result_path": "/x/run_001/result.json",
        "timestamp": "2026-05-21T12:00:00Z",
    })
    rows = _read_csv_rows(p)
    assert len(rows) == 1
    r = rows[0]
    assert r["run_id"] == 1
    assert r["completed"] is True
    assert r["score"] == pytest.approx(0.42)
    assert r["ari"] == pytest.approx(0.55)


def test_read_csv_rows_handles_missing_file(tmp_path: Path) -> None:
    assert _read_csv_rows(tmp_path / "nope.csv") == []


def test_read_csv_rows_coerces_types(tmp_path: Path) -> None:
    p = tmp_path / "a.csv"
    # Hand-write header + a row with stringy values.
    p.write_text(
        ",".join(_CSV_COLUMNS) + "\n"
        + "5,False,0.1,0.2,0.3,0.4,2,7.5,/x/result.json,t\n",
        encoding="utf-8",
    )
    rows = _read_csv_rows(p)
    assert rows[0]["run_id"] == 5
    assert rows[0]["completed"] is False
    assert rows[0]["score"] == pytest.approx(0.1)
    assert rows[0]["fix_count"] == 2


# ---------------------------------------------------------------------------
# _score_run_to_row
# ---------------------------------------------------------------------------

def _write_result(tmp_path: Path, ari: float, nmi: float) -> Path:
    p = tmp_path / "result.json"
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
    p.write_text(json.dumps(payload), encoding="utf-8")
    return p


def test_score_run_to_row_missing_file(tmp_path: Path) -> None:
    row = _score_run_to_row(
        run_id=3, result_path=tmp_path / "missing.json", elapsed_sec=1.5,
    )
    assert row["run_id"] == 3
    assert row["completed"] is False
    assert row["score"] == 0.0
    assert row["elapsed_sec"] == pytest.approx(1.5)


def test_score_run_to_row_valid_result(tmp_path: Path) -> None:
    rp = _write_result(tmp_path, ari=0.6, nmi=0.6)
    row = _score_run_to_row(run_id=7, result_path=rp, elapsed_sec=42.0)
    assert row["completed"] is True
    assert row["ari"] == pytest.approx(0.6)
    assert row["nmi"] == pytest.approx(0.6)
    assert 0.0 < row["score"] <= 1.0


def test_score_run_to_row_corrupt_result(tmp_path: Path) -> None:
    rp = tmp_path / "result.json"
    rp.write_text("not json", encoding="utf-8")
    row = _score_run_to_row(run_id=2, result_path=rp, elapsed_sec=1.0)
    # File exists, so completed=True (we did "run something"), but score=0.
    assert row["completed"] is True
    assert row["score"] == 0.0


# ---------------------------------------------------------------------------
# _summarize_rows
# ---------------------------------------------------------------------------

def test_summarize_rows_empty() -> None:
    s = _summarize_rows([])
    assert s["runs"] == 0


def test_summarize_rows_mean_std_iqr() -> None:
    rows = [
        {"run_id": i, "completed": True, "score": float(s),
         "ari": float(s), "nmi": float(s), "real_tool_ratio": 1.0,
         "fix_count": 0, "elapsed_sec": 10.0}
        for i, s in enumerate([0.3, 0.4, 0.5, 0.6, 0.7], start=1)
    ]
    s = _summarize_rows(rows)
    assert s["runs"] == 5
    assert s["completed"] == 5
    score_s = s["score"]
    assert score_s["mean"] == pytest.approx(0.5, abs=1e-6)
    assert score_s["median"] == pytest.approx(0.5, abs=1e-6)
    assert score_s["min"] == pytest.approx(0.3, abs=1e-6)
    assert score_s["max"] == pytest.approx(0.7, abs=1e-6)
    # IQR >= 0 always; for this symmetric set q3=0.6, q1=0.4
    assert score_s["iqr"] == pytest.approx(0.2, abs=1e-6)
    assert s["best_run"] == 5


def test_summarize_rows_mixes_completed_failed() -> None:
    rows = [
        {"run_id": 1, "completed": True, "score": 0.5, "ari": 0.5, "nmi": 0.5,
         "real_tool_ratio": 1.0, "fix_count": 0, "elapsed_sec": 1.0},
        {"run_id": 2, "completed": False, "score": 0.0, "ari": 0.0, "nmi": 0.0,
         "real_tool_ratio": 0.0, "fix_count": 0, "elapsed_sec": 1.0},
        {"run_id": 3, "completed": True, "score": 0.7, "ari": 0.7, "nmi": 0.7,
         "real_tool_ratio": 1.0, "fix_count": 0, "elapsed_sec": 1.0},
    ]
    s = _summarize_rows(rows)
    assert s["completed"] == 2
    assert s["failed"] == 1
    # Stats use only completed rows.
    assert s["score"]["n"] == 2
    assert s["score"]["mean"] == pytest.approx(0.6, abs=1e-6)


def test_summarize_rows_all_failed() -> None:
    rows = [
        {"run_id": 1, "completed": False, "score": 0.0, "ari": 0.0, "nmi": 0.0,
         "real_tool_ratio": 0.0, "fix_count": 0, "elapsed_sec": 1.0},
    ]
    s = _summarize_rows(rows)
    assert s["completed"] == 0
    assert s["failed"] == 1
    assert s["best_run"] is None
