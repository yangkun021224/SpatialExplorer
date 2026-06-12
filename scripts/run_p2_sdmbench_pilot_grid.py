#!/usr/bin/env python3
"""Run the SDMBench P2 pilot grid with resumable per-job logs.

This script intentionally stays small: it wraps `run_baseline_unified.py`,
records each tool/dataset pair independently, skips successful existing jobs,
and writes a summary CSV aligned to the SDMBench paper target matrix.
"""

from __future__ import annotations

import argparse
import concurrent.futures as futures
import csv
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


REPO = Path(__file__).resolve().parent.parent
RUNNER = REPO / "scripts" / "run_baseline_unified.py"
DEFAULT_OUT = REPO / "outputs" / "p2_sdmbench_pilot_20260531"
TARGETS = REPO / "docs" / "benchmark_target_matrices" / "sdmbench_data1_34_method_summary.csv"

PILOT_GRID: dict[str, list[str]] = {
    "sdmbench_09_151673": ["const", "stagate", "bass", "ccst", "sedr"],
    "sdmbench_18_e10_5_e1s1_mosta": ["sedr", "bass", "spaceflow", "stagate", "deepst"],
    "sdmbench_22_slice_1": ["bass", "ccst", "spaceflow", "deepst", "stagate"],
    "sdmbench_25_merfish_0_04": ["bass", "spaceflow", "ccst", "deepst", "sedr"],
    "sdmbench_34_starmap_20180505_by3_1k": ["bass", "ccst", "deepst", "spaceflow", "stagate"],
}

TOOL_TO_PAPER = {
    "bass": "BASS",
    "ccst": "CCST",
    "const": "conST",
    "deepst": "DeepST",
    "sedr": "SEDR",
    "spaceflow": "SpaceFlow",
    "stagate": "STAGATE",
}


def _data_id(dataset_key: str) -> int:
    return int(dataset_key.split("_", 2)[1])


def _parse_only_jobs(items: list[str]) -> set[tuple[str, str]]:
    jobs: set[tuple[str, str]] = set()
    for item in items:
        sep = ":" if ":" in item else "/"
        parts = item.split(sep)
        if len(parts) != 2 or not parts[0] or not parts[1]:
            raise SystemExit(f"--only must be DATASET:TOOL or DATASET/TOOL, got {item!r}")
        jobs.add((parts[0], parts[1]))
    return jobs


def load_paper_nmi() -> dict[tuple[int, str], float]:
    out: dict[tuple[int, str], float] = {}
    with TARGETS.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            data_id = int(row["manifest_data_id"])
            method = row["method"]
            value = row.get("mean_NMI")
            if value not in (None, ""):
                out[(data_id, method)] = float(value)
    return out


def read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def write_timeout_result(out_dir: Path, dataset: str, tool: str, seed: int, timeout_sec: int) -> None:
    result_path = out_dir / "result.json"
    if result_path.exists():
        return
    result = {
        "dataset": dataset,
        "tool": tool,
        "seed": seed,
        "error": f"timeout after {timeout_sec}s",
        "elapsed_sec": timeout_sec,
        "gated_out": False,
        "gating_reason": None,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    result_path.write_text(json.dumps(result, indent=2), encoding="utf-8")


def run_job(dataset: str, tool: str, out_root: Path, seed: int, timeout_sec: int, force: bool) -> dict[str, Any]:
    out_dir = out_root / dataset / tool
    result_path = out_dir / "result.json"
    if result_path.exists() and not force:
        existing = read_json(result_path) or {}
        if existing.get("error") in (None, ""):
            return {"dataset": dataset, "tool": tool, "status": "skipped_ok", "returncode": 0}
    if force and result_path.exists():
        try:
            result_path.unlink()
        except Exception:
            pass

    out_dir.mkdir(parents=True, exist_ok=True)
    log_path = out_dir / "run_stdout.log"
    cmd = [
        sys.executable,
        str(RUNNER),
        "--tool",
        tool,
        "--dataset",
        dataset,
        "--seed",
        str(seed),
        "--out",
        str(out_dir),
        "--no-h5ad",
    ]

    started = time.time()
    with log_path.open("w", encoding="utf-8") as log:
        log.write("# command: " + " ".join(cmd) + "\n")
        log.flush()
        try:
            proc = subprocess.run(
                cmd,
                cwd=str(REPO),
                stdout=log,
                stderr=subprocess.STDOUT,
                timeout=timeout_sec,
            )
            rc = proc.returncode
        except subprocess.TimeoutExpired:
            rc = 124
            log.write(f"\n# timeout after {timeout_sec}s\n")
            write_timeout_result(out_dir, dataset, tool, seed, timeout_sec)

    elapsed = round(time.time() - started, 1)
    return {"dataset": dataset, "tool": tool, "status": "done", "returncode": rc, "elapsed_sec": elapsed}


def summarize(
    out_root: Path,
    paper_nmi: dict[tuple[int, str], float],
    default_seed: int,
) -> Path:
    summary_path = out_root / "summary.csv"
    rows: list[dict[str, Any]] = []
    for dataset, tools in PILOT_GRID.items():
        data_id = _data_id(dataset)
        for tool in tools:
            result_path = out_root / dataset / tool / "result.json"
            result = read_json(result_path) or {}
            paper_method = TOOL_TO_PAPER.get(tool)
            paper_value = paper_nmi.get((data_id, paper_method)) if paper_method else None
            nmi = result.get("nmi")
            delta = None
            if nmi is not None and paper_value is not None:
                delta = round(float(nmi) - float(paper_value), 6)
            if result_path.exists():
                status = "ok" if result and not result.get("error") else "failed"
            else:
                status = "pending"
            rows.append(
                {
                    "dataset_key": dataset,
                    "manifest_data_id": data_id,
                    "tool_id": tool,
                    "paper_method": paper_method or "",
                    "seed": result.get("seed", default_seed),
                    "status": status,
                    "error": result.get("error", ""),
                    "n_obs": result.get("n_obs", ""),
                    "n_vars": result.get("n_vars", ""),
                    "ari": result.get("ari", ""),
                    "nmi": nmi if nmi is not None else "",
                    "paper_nmi_mean": paper_value if paper_value is not None else "",
                    "delta_nmi_vs_paper_method": delta if delta is not None else "",
                    "elapsed_sec": result.get("elapsed_sec", ""),
                    "ground_truth_col": result.get("ground_truth_col", ""),
                    "method": result.get("method", ""),
                }
            )

    with summary_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return summary_path


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-root", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--max-workers", type=int, default=3)
    ap.add_argument("--timeout-min", type=int, default=180)
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument(
        "--only",
        action="append",
        default=[],
        help="Limit run to one DATASET:TOOL job. Repeat for multiple targeted reruns.",
    )
    args = ap.parse_args()

    jobs = [(dataset, tool) for dataset, tools in PILOT_GRID.items() for tool in tools]
    if args.only:
        allowed = _parse_only_jobs(args.only)
        unknown = allowed - set(jobs)
        if unknown:
            bad = ", ".join(f"{dataset}:{tool}" for dataset, tool in sorted(unknown))
            raise SystemExit(f"--only job(s) not in PILOT_GRID: {bad}")
        jobs = [job for job in jobs if job in allowed]

    print(f"[pilot-grid] jobs={len(jobs)} out={args.out_root} workers={args.max_workers}")
    if args.dry_run:
        for dataset, tool in jobs:
            print(dataset, tool)
        return 0

    timeout_sec = args.timeout_min * 60
    args.out_root.mkdir(parents=True, exist_ok=True)
    paper_nmi = load_paper_nmi()

    with futures.ThreadPoolExecutor(max_workers=args.max_workers) as pool:
        futs = [
            pool.submit(run_job, dataset, tool, args.out_root, args.seed, timeout_sec, args.force)
            for dataset, tool in jobs
        ]
        for fut in futures.as_completed(futs):
            info = fut.result()
            print(
                f"[pilot-grid] {info['dataset']}/{info['tool']} "
                f"status={info['status']} rc={info['returncode']} "
                f"elapsed={info.get('elapsed_sec', '')}"
            )
            summarize(args.out_root, paper_nmi, args.seed)

    summary = summarize(args.out_root, paper_nmi, args.seed)
    print(f"[pilot-grid] summary={summary}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
