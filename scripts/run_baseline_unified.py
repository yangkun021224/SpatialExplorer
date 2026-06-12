#!/usr/bin/env python
"""Unified baseline dispatcher — picks the right env/runner per tool.

Wraps both:
  - the in-venv tools (graphst, stagate, banksy, novae) → calls scripts/run_baseline.py inline
  - the conda-isolated tools (cellcharter, deepst, sedr, staligner, ccst,
    const, spaceflow, mender, nicheformer) → calls baselines/runners/<tool>_runner.py
    via `conda run -n <env_name>`
  - the R tools (bayesspace, precast, spatialpca) → calls Rscript inside r_spatial

Each invocation honors the same canonical contract:
  - --dataset KEY  (e.g. dlpfc_151673)
  - --seed INT
  - --out DIR
  - writes result.json with {dataset, tool, ari, nmi, n_clusters_*, elapsed_sec, ...}

This is the single entry point for the 16-tool Nature Methods baseline grid.
Existing `scripts/run_baseline.py` keeps working unchanged for the original 4.

Usage:
  python scripts/run_baseline_unified.py --tool graphst --dataset dlpfc_151673 \
      --seed 42 --out outputs/baselines/dlpfc_151673/graphst

  python scripts/run_baseline_unified.py --tool cellcharter --dataset dlpfc_151673 \
      --seed 42 --out outputs/baselines/dlpfc_151673/cellcharter

  python scripts/run_baseline_unified.py --tool bayesspace --dataset dlpfc_151673 \
      --seed 42 --out outputs/baselines/dlpfc_151673/bayesspace
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
RUNNERS_DIR = REPO / "baselines/runners"
CONDA_BASE = "/home/indulge/miniforge3"
HOST_VENV_PY = "/home/indulge/envs/spatial-explorer/bin/python"

# tool_id → (env_name, runner_path_or_callable)
# "venv" = the spatial-explorer venv (uses scripts/run_baseline.py inline)
# Otherwise (env_name, runner_script) means `conda run -n env_name python runner_script`
TOOL_ROUTES: dict[str, tuple[str, str]] = {
    # main venv standalone runners. These honor SE_RUNNER_H5AD_PATH and write
    # directly to --out, which is required for bounded Agent contracts using
    # retained adata subsets that are not registered DATASETS keys.
    "graphst":    ("venv", "baselines/runners/graphst_runner.py"),
    "stagate":    ("venv", "baselines/runners/stagate_runner.py"),
    "banksy":     ("venv", "baselines/runners/banksy_runner.py"),
    "novae":      ("venv", "baselines/runners/novae_runner.py"),
    "spagcn":     ("venv", "baselines/runners/spagcn_runner.py"),
    "stlearn":    ("venv", "baselines/runners/stlearn_runner.py"),

    # conda-isolated Python tools
    "cellcharter": ("cellcharter_env", "baselines/runners/cellcharter_runner.py"),
    "deepst":      ("modern_pyg",      "baselines/runners/deepst_runner.py"),
    "sedr":        ("modern_pyg",      "baselines/runners/sedr_runner.py"),
    "staligner":   ("modern_pyg",      "baselines/runners/staligner_runner.py"),
    "ccst":        ("legacy_pyg",      "baselines/runners/ccst_runner.py"),
    "const":       ("legacy_pyg",      "baselines/runners/const_runner.py"),
    "spaceflow":   ("legacy_pyg",      "baselines/runners/spaceflow_runner.py"),
    "adept":       ("legacy_pyg",      "baselines/runners/adept_runner.py"),
    "spacel":      ("legacy_pyg",      "baselines/runners/spacel_runner.py"),
    "spatialmgcn": ("legacy_pyg",      "baselines/runners/spatialmgcn_runner.py"),
    "mender":      ("mender_env",      "baselines/runners/mender_runner.py"),
    "nicheformer": ("nicheformer_env", "baselines/runners/nicheformer_runner.py"),

    # R tools (r_tool_runner.py is the generic R dispatcher)
    "bayesspace":  ("r_spatial", "baselines/runners/r_tool_runner.py:bayesspace"),
    "precast":     ("r_spatial", "baselines/runners/r_tool_runner.py:precast"),
    "spatialpca":  ("r_spatial", "baselines/runners/r_tool_runner.py:spatialpca"),
    "bass":        ("r_spatial", "baselines/runners/bass_runner.py"),
}


def dispatch(tool: str, dataset: str, seed: int, out_dir: Path,
             no_h5ad: bool = False) -> int:
    if tool not in TOOL_ROUTES:
        raise SystemExit(f"unknown tool: {tool}\nKnown: {sorted(TOOL_ROUTES)}")
    env_name, runner = TOOL_ROUTES[tool]
    out_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    if env_name == "venv":
        # Call the standalone runner with the host venv.
        cmd = [HOST_VENV_PY, str(REPO / runner),
               "--dataset", dataset,
               "--seed", str(seed), "--out", str(out_dir)]
        if no_h5ad:
            cmd.append("--no-h5ad")
        env = {**os.environ}

    elif env_name == "r_spatial":
        # r_tool_runner.py is the dispatcher; pass tool id as positional
        script, sub = runner.split(":") if ":" in runner else (runner, tool)
        env_path = f"{CONDA_BASE}/envs/r_spatial"
        if not Path(env_path).exists():
            raise SystemExit(f"r_spatial env not provisioned: {env_path}")
        cmd = [f"{CONDA_BASE}/bin/conda", "run", "-n", "r_spatial", "--no-capture-output",
               "python", str(REPO / script)]
        if ":" in runner:
            cmd.extend(["--tool", sub])
        cmd.extend(["--dataset", dataset, "--seed", str(seed), "--out", str(out_dir)])
        if no_h5ad:
            cmd.append("--no-h5ad")
        env = {**os.environ,
               "PYTHONNOUSERSITE": "1",
               "R_ENVIRON_USER": "/dev/null",
               "R_LIBS_USER": f"{env_path}/lib/R/library",
               "GITHUB_PAT": ""}

    else:
        env_path = f"{CONDA_BASE}/envs/{env_name}"
        if not Path(env_path).exists():
            raise SystemExit(f"env not provisioned: {env_path}")
        cmd = [f"{CONDA_BASE}/bin/conda", "run", "-n", env_name, "--no-capture-output",
               "python", str(REPO / runner),
               "--dataset", dataset, "--seed", str(seed), "--out", str(out_dir)]
        if no_h5ad:
            cmd.append("--no-h5ad")
        env = {**os.environ, "PYTHONNOUSERSITE": "1"}

    print(f"[dispatch] tool={tool} env={env_name}")
    print(f"[dispatch] cmd={' '.join(cmd[:6])} ...")
    proc = subprocess.run(cmd, env=env)
    elapsed = time.time() - t0
    print(f"[dispatch] elapsed={elapsed:.1f}s rc={proc.returncode}")
    return proc.returncode


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", required=True, choices=list(TOOL_ROUTES))
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--out", required=True, type=Path)
    ap.add_argument("--no-h5ad", action="store_true",
                    help="skip writing labels.h5ad where supported")
    args = ap.parse_args()
    rc = dispatch(args.tool, args.dataset, args.seed, args.out, no_h5ad=args.no_h5ad)
    raise SystemExit(rc)


if __name__ == "__main__":
    main()
