"""K_eval batch harness for benchmark statistics.

Where ``bless`` produces ONE blessed deployment artifact, ``eval``
produces a benchmark distribution. The plan calls for K_eval = 30
independent runs per dataset; the eval workflow:

1. Plans output directories ``outputs/.eval/<dataset>/run_{NNN}/``.
2. Detects ``.state.json`` for resume — completed runs are skipped.
3. Launches each run as a subprocess (CUDA isolation), respecting the
   same adaptive-parallelism math as bless.
4. After each run, scores it via
   :func:`spatial_explorer.reproducibility.scoring.score_run` and
   appends a row to ``aggregate.csv`` (incremental — survives crashes).
5. After all K runs complete, computes ``aggregate_stats.json`` with
   mean / std / median / IQR / best.

Returns True iff at least one run produced a non-zero score.
"""
from __future__ import annotations

import csv
import datetime
import json
import os
import shutil
import statistics
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from spatial_explorer.reproducibility import OUTPUTS_EVAL_DIR
from spatial_explorer.reproducibility.bless import (
    _has_complete_result,
    _launch_subprocess,
    _project_root,
    _wait_for_slot,
    compute_adaptive_parallelism,
)
from spatial_explorer.reproducibility.scoring import score_run


# Columns of aggregate.csv. Kept stable so downstream notebooks /
# benchmark scripts can pin against them.
_CSV_COLUMNS = (
    "run_id",
    "completed",
    "score",
    "ari",
    "nmi",
    "real_tool_ratio",
    "fix_count",
    "elapsed_sec",
    "result_path",
    "timestamp",
)


def _load_state(state_path: Path) -> dict[str, Any]:
    if not state_path.exists():
        return {"completed_runs": [], "started_at": None}
    try:
        with open(state_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data.get("completed_runs"), list):
            data["completed_runs"] = []
        return data
    except (OSError, json.JSONDecodeError):
        return {"completed_runs": [], "started_at": None}


def _save_state(state_path: Path, state: dict[str, Any]) -> None:
    state_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = state_path.with_suffix(".json.tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, default=str)
    os.replace(tmp, state_path)


def _ensure_csv_header(csv_path: Path) -> None:
    if csv_path.exists() and csv_path.stat().st_size > 0:
        return
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(_CSV_COLUMNS)


def _append_csv_row(csv_path: Path, row: dict[str, Any]) -> None:
    _ensure_csv_header(csv_path)
    with open(csv_path, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([row.get(col, "") for col in _CSV_COLUMNS])


def _score_run_to_row(
    *, run_id: int, result_path: Path, elapsed_sec: float,
) -> dict[str, Any]:
    """Score a finished run; tolerate missing/corrupt result.json."""
    if not result_path.exists():
        return {
            "run_id": run_id,
            "completed": False,
            "score": 0.0,
            "ari": 0.0,
            "nmi": 0.0,
            "real_tool_ratio": 0.0,
            "fix_count": 0,
            "elapsed_sec": round(elapsed_sec, 2),
            "result_path": str(result_path),
            "timestamp": datetime.datetime.now(
                datetime.timezone.utc).isoformat(),
        }
    scored = score_run(str(result_path))
    bd = scored.get("breakdown") or {}
    return {
        "run_id": run_id,
        "completed": True,
        "score": scored.get("score", 0.0),
        "ari": bd.get("ari_raw", 0.0),
        "nmi": bd.get("nmi_raw", 0.0),
        "real_tool_ratio": bd.get("real_tool_ratio", 0.0),
        "fix_count": bd.get("fix_count", 0),
        "elapsed_sec": round(elapsed_sec, 2),
        "result_path": str(result_path),
        "timestamp": datetime.datetime.now(
            datetime.timezone.utc).isoformat(),
    }


def _summarize_rows(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Compute mean/std/median/IQR/best summary for a numeric column set."""
    if not rows:
        return {"runs": 0}
    completed = [r for r in rows if r.get("completed")]

    def _col(name: str) -> list[float]:
        return [float(r.get(name) or 0.0) for r in completed]

    def _stats(vals: list[float]) -> dict[str, float] | None:
        if not vals:
            return None
        mean = statistics.fmean(vals)
        std = statistics.pstdev(vals) if len(vals) > 1 else 0.0
        median = statistics.median(vals)
        sorted_vals = sorted(vals)
        # IQR via the closest-rank percentile (sklearn-style for small N).
        def _pct(p: float) -> float:
            if len(sorted_vals) == 1:
                return sorted_vals[0]
            idx = int(round(p * (len(sorted_vals) - 1)))
            return sorted_vals[idx]
        q1 = _pct(0.25)
        q3 = _pct(0.75)
        return {
            "mean": round(mean, 6),
            "std": round(std, 6),
            "median": round(median, 6),
            "q1": round(q1, 6),
            "q3": round(q3, 6),
            "iqr": round(q3 - q1, 6),
            "min": round(min(vals), 6),
            "max": round(max(vals), 6),
            "n": len(vals),
        }

    return {
        "runs": len(rows),
        "completed": len(completed),
        "failed": len(rows) - len(completed),
        "score": _stats(_col("score")),
        "ari": _stats(_col("ari")),
        "nmi": _stats(_col("nmi")),
        "real_tool_ratio": _stats(_col("real_tool_ratio")),
        "fix_count": _stats(_col("fix_count")),
        "elapsed_sec": _stats(_col("elapsed_sec")),
        "best_run": (
            max(completed, key=lambda r: r.get("score", 0.0)).get("run_id")
            if completed else None
        ),
    }


def _read_csv_rows(csv_path: Path) -> list[dict[str, Any]]:
    if not csv_path.exists():
        return []
    out: list[dict[str, Any]] = []
    with open(csv_path, "r", encoding="utf-8", newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            for col in ("score", "ari", "nmi", "real_tool_ratio", "elapsed_sec"):
                try:
                    row[col] = float(row.get(col) or 0.0)
                except (TypeError, ValueError):
                    row[col] = 0.0
            for col in ("run_id", "fix_count"):
                try:
                    row[col] = int(row.get(col) or 0)
                except (TypeError, ValueError):
                    row[col] = 0
            row["completed"] = str(row.get("completed", "")).lower() in ("true", "1")
            out.append(row)
    return out


def run_eval(args) -> bool:
    """Run K_eval independent pipelines and report distribution statistics.

    Honors ``--no-resume`` to force a clean batch and ``--k`` to override
    the configured K_eval. Returns True iff at least one run completed
    with a positive score.
    """
    from spatial_explorer.config import CONFIG

    rc = CONFIG.reproducibility
    k_target = int(getattr(args, "k", None) or rc.k_eval)
    if k_target < 1:
        print(f"[eval] invalid --k {k_target}; must be >= 1")
        return False
    resume = not bool(getattr(args, "no_resume", False))

    explicit_parallel = getattr(args, "parallel", None)
    parallelism_debug = compute_adaptive_parallelism(
        k_target=k_target,
        gpu_mem_per_run_gb=rc.gpu_mem_per_run_gb,
        ram_per_run_gb=rc.ram_per_run_gb,
        max_parallel=rc.max_parallel,
    )
    if explicit_parallel and explicit_parallel >= 1:
        parallel = int(explicit_parallel)
        parallelism_debug["explicit_override"] = parallel
    else:
        parallel = parallelism_debug["k_actual"]

    dataset_key = str(args.dataset)
    project_root = _project_root()
    eval_root = project_root / OUTPUTS_EVAL_DIR / dataset_key
    eval_root.mkdir(parents=True, exist_ok=True)
    state_path = eval_root / ".state.json"
    csv_path = eval_root / "aggregate.csv"
    stats_path = eval_root / "aggregate_stats.json"
    state = _load_state(state_path) if resume else {
        "completed_runs": [], "started_at": None,
    }
    if state.get("started_at") is None:
        state["started_at"] = datetime.datetime.now(
            datetime.timezone.utc).isoformat()
    completed_set = set(int(x) for x in state.get("completed_runs") or [])

    print("=" * 70)
    print("  EVAL workflow")
    print(f"  Dataset:    {dataset_key}")
    print(f"  K target:   {k_target}")
    print(f"  Parallel:   {parallel}")
    print(f"  Resume:     {resume}")
    print(f"  Eval dir:   {eval_root}")
    print(f"  Done so far: {len(completed_set)}/{k_target}")
    print("=" * 70)

    _ensure_csv_header(csv_path)

    run_dirs: list[tuple[int, Path]] = [
        (i, eval_root / f"run_{i:03d}") for i in range(1, k_target + 1)
    ]
    running: list[tuple[int, subprocess.Popen, Path, float]] = []  # (id, proc, dir, t0)

    def _reap(running_list, force_one: bool = False) -> None:
        """Reap finished children, score them, append CSV rows."""
        nonlocal completed_set
        target_size = 0 if force_one else parallel
        while len(running_list) > target_size:
            for i in range(len(running_list) - 1, -1, -1):
                run_id, proc, rdir, t0 = running_list[i]
                rc_ = proc.poll()
                if rc_ is None:
                    continue
                elapsed = time.time() - t0
                running_list.pop(i)
                tag = "ok" if rc_ == 0 else f"exit={rc_}"
                print(f"  [eval] run_{run_id:03d} finished ({tag}) "
                      f"in {elapsed:.0f}s")
                row = _score_run_to_row(
                    run_id=run_id,
                    result_path=rdir / "result.json",
                    elapsed_sec=elapsed,
                )
                _append_csv_row(csv_path, row)
                completed_set.add(run_id)
                state["completed_runs"] = sorted(completed_set)
                _save_state(state_path, state)
            if len(running_list) > target_size:
                time.sleep(2.0)

    for run_id, rdir in run_dirs:
        if run_id in completed_set:
            continue
        if resume and _has_complete_result(rdir):
            print(f"  [eval] run_{run_id:03d} already complete — resume")
            completed_set.add(run_id)
            state["completed_runs"] = sorted(completed_set)
            _save_state(state_path, state)
            row = _score_run_to_row(
                run_id=run_id,
                result_path=rdir / "result.json",
                elapsed_sec=0.0,
            )
            _append_csv_row(csv_path, row)
            continue
        if rdir.exists():
            for entry in rdir.iterdir():
                try:
                    if entry.is_dir():
                        shutil.rmtree(entry, ignore_errors=True)
                    else:
                        entry.unlink()
                except OSError:
                    pass
        # Wait for slot.
        while len(running) >= parallel:
            _reap(running)
        t0 = time.time()
        proc = _launch_subprocess(args, rdir)
        running.append((run_id, proc, rdir, t0))

    # Drain remaining processes.
    _reap(running, force_one=True)

    rows = _read_csv_rows(csv_path)
    stats = _summarize_rows(rows)
    stats["parallelism"] = parallelism_debug
    stats["dataset"] = dataset_key
    stats["k_target"] = k_target
    stats["completed_at"] = datetime.datetime.now(
        datetime.timezone.utc).isoformat()
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, indent=2, default=str)
    print(f"\n[eval] wrote {stats_path}")

    completed_n = stats.get("completed") or 0
    score_stats = stats.get("score") or {}
    if completed_n == 0:
        print("[eval] no runs completed — eval failed")
        return False
    print("=" * 70)
    print(f"[eval] DONE — {completed_n}/{k_target} runs completed")
    if isinstance(score_stats, dict):
        print(
            f"  score: mean={score_stats.get('mean')} "
            f"std={score_stats.get('std')} "
            f"median={score_stats.get('median')} "
            f"best={score_stats.get('max')}"
        )
    print(f"  aggregate.csv:        {csv_path}")
    print(f"  aggregate_stats.json: {stats_path}")
    print("=" * 70)
    return True
