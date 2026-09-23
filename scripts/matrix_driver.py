#!/usr/bin/env python3
"""Fill the tool x dataset matrix, one cell per subprocess, serially.

Protocol: docs/tier2/prereg/tool_dataset_matrix_and_robustness_metric.md

Why serial: a single slice has peaked around 26 GB on this 58 GB machine, so
two cells in parallel is how the box dies. Why one subprocess per cell: see the
module docstring of `matrix_cell.py` -- it removes the cold-start confounder by
construction.

Ordering is rep-major on purpose. Every cell's rep 0 runs before any cell's
rep 1, so the complete matrix -- the asset the robustness claim needs -- exists
as early as possible, and the repetitions that build the noise model accumulate
after it. An interrupted run therefore leaves a usable matrix rather than a
thoroughly measured corner of one.

    python scripts/matrix_driver.py --plan     # enumerate + freeze PLAN.json
    python scripts/matrix_driver.py            # run whatever is still pending
    python scripts/matrix_driver.py --status   # what is done, what is left
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

RUN_DIR = ROOT / "outputs/run20_trace_st_20260913"
OUT_ROOT = ROOT / "outputs/tool_dataset_matrix"
PLAN_PATH = OUT_ROOT / "PLAN.json"
PYTHON = os.path.expanduser("~/envs/spatial-explorer/bin/python")

TOOLS = ("graphst", "stagate", "banksy", "novae")

# Which tools actually touch the GPU. banksy's runner contains no torch/cuda/
# device reference at all; the other three pick their device from
# `torch.cuda.is_available()`. That is what would let a banksy-only pass run
# while the GPU is down without mixing devices.
#
# Reading the source is not the same as knowing, though -- banksy could reach a
# GPU through a dependency without naming one. So it was measured: the
# celltype_merfish_retina banksy cell recorded while the GPU was up was re-run
# with the GPU down, and all five restart label vectors came back POINT-WISE
# IDENTICAL (delivered ARI 0.211495 both times). banksy is GPU-independent here.
# The other three are not re-checked this way -- their runners select a device
# explicitly, and that is the whole reason this set exists.
GPU_TOOLS = frozenset({"graphst", "stagate", "novae"})

N_REPS = 3
CELL_TIMEOUT_SEC = 3600 * 3   # a cell is 5 restarts; the prereg's 3600 s is per restart

# Study grouping, fixed here before any score is looked at. The 12 DLPFC slices
# come from one study (spatialLIBD, 3 donors x 4 sections) and are pseudo-
# replicates, not 12 independent datasets; grouped aggregation stops them from
# carrying 80% of the weight in a claim about generality. The reason is the
# study design, not any number, which is why it can be fixed now.
GROUPS = {"dlpfc": "spatialLIBD_DLPFC"}


def _group_of(dataset: str) -> str:
    for prefix, g in GROUPS.items():
        if dataset.startswith(prefix):
            return g
    return dataset


def build_plan() -> dict:
    """Enumerate the cells. Datasets in scope = run20 datasets with domain truth."""
    import anndata as ad
    from score_blind_run import DOMAIN_TRUTH_COLS

    datasets = []
    for d in sorted(p.name for p in RUN_DIR.iterdir() if p.is_dir()):
        cache = RUN_DIR / d / "data" / "adata_cache.h5ad"
        if not cache.is_file():
            continue
        try:
            a = ad.read_h5ad(str(cache), backed="r")
        except Exception as e:
            print(f"  [plan] {d}: cache unreadable ({type(e).__name__}) -- excluded")
            continue
        truth = next((t for t in DOMAIN_TRUTH_COLS if t in a.obs.columns), None)
        if truth is None:
            print(f"  [plan] {d}: no domain truth column -- out of scope")
            continue
        datasets.append({
            "dataset": d, "truth_col": truth, "group": _group_of(d),
            "n_obs": int(a.n_obs), "n_vars": int(a.n_vars),
            "run20_has": [t for t in TOOLS if f"{t}_domains" in a.obs.columns],
        })

    cells = [
        {"dataset": ds["dataset"], "tool": t, "rep": r}
        for r in range(N_REPS) for ds in datasets for t in TOOLS
    ]
    return {
        "frozen_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "prereg": "docs/tier2/prereg/tool_dataset_matrix_and_robustness_metric.md",
        "source_run": str(RUN_DIR.relative_to(ROOT)),
        "tools": list(TOOLS), "n_reps": N_REPS,
        "datasets": datasets, "cells": cells,
    }


def cell_dir(c: dict) -> Path:
    return OUT_ROOT / c["dataset"] / c["tool"] / f"rep{c['rep']}"


def cell_state(c: dict) -> str:
    f = cell_dir(c) / "cell.json"
    if not f.is_file():
        return "pending"
    try:
        return json.loads(f.read_text()).get("status", "pending")
    except Exception:
        return "pending"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", action="store_true", help="enumerate and freeze PLAN.json")
    ap.add_argument("--status", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="stop after N cells")
    ap.add_argument("--tools", default="", help="comma-separated subset, e.g. 'banksy'")
    args = ap.parse_args()
    only = {t.strip() for t in args.tools.split(",") if t.strip()}
    if only - set(TOOLS):
        print(f"unknown tool(s): {sorted(only - set(TOOLS))}; known: {list(TOOLS)}")
        return 1

    OUT_ROOT.mkdir(parents=True, exist_ok=True)

    if args.plan or not PLAN_PATH.is_file():
        if PLAN_PATH.is_file():
            print(f"PLAN.json already frozen at {json.loads(PLAN_PATH.read_text())['frozen_at']}"
                  f" -- refusing to overwrite. Delete it deliberately to re-plan.")
            if args.plan:
                return 1
        else:
            plan = build_plan()
            PLAN_PATH.write_text(json.dumps(plan, indent=2, ensure_ascii=False),
                                 encoding="utf-8")
            print(f"froze {PLAN_PATH.relative_to(ROOT)}: "
                  f"{len(plan['datasets'])} datasets x {len(TOOLS)} tools x "
                  f"{N_REPS} reps = {len(plan['cells'])} cells")
            for ds in plan["datasets"]:
                missing = [t for t in TOOLS if t not in ds["run20_has"]]
                print(f"  {ds['dataset']:<32}{ds['n_obs']:>7} spots  group={ds['group']:<20}"
                      f"run20 lacked: {','.join(missing) or '-'}")
            if args.plan:
                return 0

    plan = json.loads(PLAN_PATH.read_text())
    cells = list(plan["cells"])

    # Pool expansion (prereg/pool_expansion.md stage 2) adds tools without
    # touching the frozen PLAN.json -- that manifest is the record of what the
    # first adjudication was run on, and rewriting it would quietly change what
    # earlier verdicts refer to. The extension is its own frozen manifest.
    exp_path = OUT_ROOT / "PLAN_EXPANSION.json"
    if exp_path.is_file():
        exp = json.loads(exp_path.read_text())
        cells += exp["cells"]
        print(f"expansion manifest: +{len(exp['cells'])} cells for "
              f"{sorted({c['tool'] for c in exp['cells']})}")

    cells = [c for c in cells if not only or c["tool"] in only]
    if only:
        print(f"restricted to tools: {sorted(only)} "
              f"({len(cells)} of {len(plan['cells'])} cells)")
    states = [cell_state(c) for c in cells]
    done = sum(1 for s in states if s in ("ok", "skipped"))
    failed = [c for c, s in zip(cells, states) if s == "failed"]
    partial = [c for c, s in zip(cells, states) if s == "partial"]
    # "partial" means some restarts died mid-cell. Those cells must be redone,
    # not counted: re-running is cheap, and a cell holding the restarts that
    # happened to run before a crash is a biased subset, not a smaller sample.
    pending = [c for c, s in zip(cells, states) if s in ("pending", "partial")]

    print(f"matrix: {len(cells)} cells | done {done} | failed {len(failed)} | "
          f"partial(redo) {len(partial)} | pending {len(pending)}")

    # Every cell must run under the same conditions, or the matrix is a mixture
    # of two instruments. The tools fall back to CPU without saying so, which is
    # how three cells in the first run silently became CPU measurements after
    # the GPU dropped out mid-batch. Decline in the open instead.
    try:
        import torch
        cuda = bool(torch.cuda.is_available())
    except Exception as e:
        cuda = False
        print(f"  cannot even ask torch about CUDA: {type(e).__name__}: {e}")
    needs_gpu = sorted({c["tool"] for c in pending} & GPU_TOOLS)
    if not cuda and needs_gpu and not args.status:
        print(f"\nREFUSING TO RUN: CUDA is not available, and {', '.join(needs_gpu)}\n"
              "would fall back to CPU and produce cells that are not comparable\n"
              "with the ones already measured on GPU (and ~20x slower).\n"
              "Fix the GPU, then re-run this driver; finished cells are skipped.\n"
              f"To make progress meanwhile, restrict to CPU-only tools: "
              f"--tools {','.join(sorted(set(TOOLS) - GPU_TOOLS))}\n"
              "Pass --status to inspect without running.")
        return 2
    if not cuda and not needs_gpu and pending:
        print(f"CUDA is down, but none of the pending cells use it "
              f"({sorted({c['tool'] for c in pending})}) -- proceeding.")
    if args.status:
        for c, s in zip(cells, states):
            if s != "ok":
                print(f"  {s:<9}{c['dataset']:<32}{c['tool']:<10}rep{c['rep']}")
        return 0

    # Execution order, not scope: every cell in the manifest still runs, and
    # nothing about how a cell is scored depends on when it ran. DLPFC first
    # because the decisive question (does a new tool beat graphst there?) lives
    # on those slices, and because they are the cheap ones -- retina at 10842
    # spots costs ~15 min per cell against ~2 min for a DLPFC section. Running
    # the slow non-DLPFC datasets first would put the answer 10 hours later and
    # leave an interrupted run with nothing to adjudicate.
    pending.sort(key=lambda c: (0 if c["dataset"].startswith("dlpfc") else 1,
                                c["dataset"], c["tool"], c["rep"]))

    if args.limit:
        pending = pending[: args.limit]

    t_start = time.time()
    for i, c in enumerate(pending, 1):
        # The start-up check is not enough: the GPU dropped out MID-BATCH once,
        # and every cell after it silently became a CPU measurement. Re-ask
        # before each cell that needs it, in a subprocess -- this process cached
        # its own answer at import time and would keep saying yes.
        if c["tool"] in GPU_TOOLS:
            probe = subprocess.run(
                [PYTHON, "-c", "import torch;print(int(torch.cuda.is_available()))"],
                capture_output=True, text=True, timeout=180)
            if probe.stdout.strip() != "1":
                print(f"\nSTOPPING at cell {i}/{len(pending)}: CUDA disappeared "
                      f"mid-batch. {i-1} cells done this pass; the rest stay "
                      f"pending. Fix the GPU and re-run -- nothing is lost.")
                break
        d = cell_dir(c)
        d.mkdir(parents=True, exist_ok=True)
        cmd = [PYTHON, str(ROOT / "scripts/matrix_cell.py"),
               "--dataset", c["dataset"], "--tool", c["tool"],
               "--rep", str(c["rep"]), "--out", str(d),
               "--run-dir", plan["source_run"]]
        env = dict(os.environ, PYTHONPATH=str(ROOT / "src"))
        t0 = time.time()
        print(f"[{i}/{len(pending)}] {c['dataset']} {c['tool']} rep{c['rep']} ...",
              flush=True)
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), env=env, timeout=CELL_TIMEOUT_SEC,
                               capture_output=True, text=True)
            (d / "stdout.log").write_text(p.stdout[-200000:], encoding="utf-8")
            (d / "stderr.log").write_text(p.stderr[-200000:], encoding="utf-8")
            st = cell_state(c)
        except subprocess.TimeoutExpired:
            (d / "cell.json").write_text(json.dumps(
                {**c, "status": "failed", "error": f"timeout >{CELL_TIMEOUT_SEC}s"},
                indent=2), encoding="utf-8")
            st = "failed"
        el = time.time() - t0
        print(f"      -> {st}  {el:.0f}s   (elapsed {(time.time()-t_start)/60:.0f} min)",
              flush=True)

    print(f"\ndone. {sum(1 for c in cells if cell_state(c) == 'ok')}/{len(cells)} cells ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
