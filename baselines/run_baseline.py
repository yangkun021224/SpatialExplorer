#!/usr/bin/env python
"""Unified 16-tool baseline dispatcher.

Picks the right env (conda for the 12 in-env tools, the spatial-explorer venv
for the original 4) and shells out to the matching per-tool runner.

Usage:
    python baselines/run_baseline.py --dataset dlpfc_151673 --tool graphst
    python baselines/run_baseline.py --dataset dlpfc_151673 --tool all
    python baselines/run_baseline.py --dataset dlpfc_151673 --tool list

Output:
    outputs/baselines/<dataset>/<tool>/result.json   (ari, nmi, elapsed, ...)
    outputs/baselines/<dataset>/<tool>/labels.h5ad   (unless --no-h5ad)
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

_REPO = Path(__file__).resolve().parent.parent

# Per-tool dispatch: (runner_path, env_kind, env_name)
#   env_kind = "venv"      → use absolute python path (spatial-explorer)
#   env_kind = "conda"     → use `conda run -n <name>` from miniforge
#   env_kind = "r_wrapper" → use `conda run -n r_spatial python r_tool_runner.py --tool <name>`
TOOLS: dict[str, tuple[str, str, str]] = {
    # ─── Original 4 (spatial-explorer venv) ──────────────────────────
    "graphst":     ("baselines/runners/graphst_runner.py",     "venv",  "spatial-explorer"),
    "stagate":     ("baselines/runners/stagate_runner.py",     "venv",  "spatial-explorer"),
    "banksy":      ("baselines/runners/banksy_runner.py",      "venv",  "spatial-explorer"),
    "novae":       ("baselines/runners/novae_runner.py",       "venv",  "spatial-explorer"),
    # ─── 12 standalone tools in 6 conda envs ─────────────────────────
    "cellcharter": ("baselines/runners/cellcharter_runner.py", "conda", "cellcharter_env"),
    "deepst":      ("baselines/runners/deepst_runner.py",      "conda", "modern_pyg"),
    "sedr":        ("baselines/runners/sedr_runner.py",        "conda", "modern_pyg"),
    "staligner":   ("baselines/runners/staligner_runner.py",   "conda", "modern_pyg"),
    "ccst":        ("baselines/runners/ccst_runner.py",        "conda", "legacy_pyg"),
    "const":       ("baselines/runners/const_runner.py",       "conda", "legacy_pyg"),
    "spaceflow":   ("baselines/runners/spaceflow_runner.py",   "conda", "legacy_pyg"),
    "mender":      ("baselines/runners/mender_runner.py",      "conda", "mender_env"),
    "nicheformer": ("baselines/runners/nicheformer_runner.py", "conda", "nicheformer_env"),
    "bayesspace":  ("baselines/runners/r_tool_runner.py",      "r_wrapper", "bayesspace"),
    "precast":     ("baselines/runners/r_tool_runner.py",      "r_wrapper", "precast"),
    "spatialpca":  ("baselines/runners/r_tool_runner.py",      "r_wrapper", "spatialpca"),
}

VENV_PYTHON = "/home/indulge/envs/spatial-explorer/bin/python"
CONDA_BASE = "/home/indulge/miniforge3"


def build_cmd(tool: str, dataset: str, seed: int, out: Path,
              no_h5ad: bool) -> list[str]:
    runner_path, env_kind, env_name = TOOLS[tool]
    runner_abs = str(_REPO / runner_path)
    common = ["--dataset", dataset, "--seed", str(seed), "--out", str(out)]
    if no_h5ad:
        common.append("--no-h5ad")

    if env_kind == "venv":
        return [VENV_PYTHON, runner_abs, *common]
    if env_kind == "conda":
        return [
            f"{CONDA_BASE}/bin/conda", "run", "-n", env_name,
            "--no-capture-output", "python", runner_abs, *common,
        ]
    if env_kind == "r_wrapper":
        # r_tool_runner.py takes an extra --tool flag for which R script to run
        return [
            f"{CONDA_BASE}/bin/conda", "run", "-n", "r_spatial",
            "--no-capture-output", "python", runner_abs,
            "--tool", env_name, *common,
        ]
    raise ValueError(f"unknown env_kind: {env_kind}")


def run_one(tool: str, dataset: str, seed: int = 42,
            output_root: Path | None = None, no_h5ad: bool = True) -> dict:
    """Run a single tool. Returns the parsed result.json or an error stub."""
    if output_root is None:
        output_root = _REPO / "outputs" / "baselines"
    out = output_root / dataset / tool
    out.mkdir(parents=True, exist_ok=True)

    cmd = build_cmd(tool, dataset, seed, out, no_h5ad)
    print(f"[run_baseline] {tool}/{dataset}: {' '.join(cmd[:4])}...")
    t0 = time.time()
    try:
        proc = subprocess.run(cmd, check=False, capture_output=True, text=True,
                              timeout=3600)
    except subprocess.TimeoutExpired:
        return {"tool": tool, "dataset": dataset, "error": "timeout (>1h)",
                "elapsed_sec": round(time.time() - t0, 2)}

    if proc.returncode != 0:
        # Runner already wrote result.json with the error; surface it.
        print(f"[run_baseline] FAIL {tool}/{dataset}: returncode={proc.returncode}",
              file=sys.stderr)
        print(proc.stderr[-500:], file=sys.stderr)

    res_path = out / "result.json"
    if res_path.exists():
        with open(res_path) as f:
            return json.load(f)
    return {"tool": tool, "dataset": dataset,
            "error": f"no result.json (rc={proc.returncode})",
            "stderr_tail": proc.stderr[-500:],
            "elapsed_sec": round(time.time() - t0, 2)}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--tool", required=True,
                    help="tool id, comma-separated list, 'all', or 'list'")
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--output-root", default=None,
                    help="override outputs/baselines/ root")
    ap.add_argument("--no-h5ad", action="store_true",
                    help="skip writing labels.h5ad")
    args = ap.parse_args()

    if args.tool == "list":
        for t, (rp, ek, en) in TOOLS.items():
            print(f"  {t:<13} {ek:<10} {en}")
        return

    requested = (list(TOOLS.keys()) if args.tool == "all"
                 else args.tool.split(","))
    unknown = [t for t in requested if t not in TOOLS]
    if unknown:
        sys.exit(f"unknown tool(s): {unknown}; run --tool list for valid ids")

    out_root = Path(args.output_root) if args.output_root else None
    summary = []
    for tool in requested:
        res = run_one(tool, args.dataset, args.seed, out_root,
                      no_h5ad=args.no_h5ad)
        summary.append({
            "tool": tool, "ari": res.get("ari"), "nmi": res.get("nmi"),
            "elapsed_sec": res.get("elapsed_sec"),
            "error": res.get("error"),
        })

    print("\n=== Summary ===")
    for r in summary:
        if r.get("error"):
            print(f"  {r['tool']:<13} FAIL  ({r['error'][:60]})")
        else:
            print(f"  {r['tool']:<13} ari={r.get('ari')} nmi={r.get('nmi')} "
                  f"elapsed={r.get('elapsed_sec')}s")


if __name__ == "__main__":
    main()
