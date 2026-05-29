"""Smoke test for every baseline tool against DLPFC 151673.

Run with the main spatial-explorer venv:
    python baselines/tests/test_connectivity.py [--tool NAME]
or filter to a subset of tools.

Each tool is invoked via `conda run -n <env> python <runner>` with strict timeout.
SUCCESS criteria: result.json contains numeric ARI (not null) AND `error` is None.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent.parent
RUNNERS = REPO / "baselines" / "runners"
OUT_ROOT = REPO / "outputs" / "baselines" / "_connectivity"

CONDA = Path("/home/indulge/miniforge3/bin/conda")

# (tool_id, env_name, runner_script_or_R_tool, timeout_sec)
TOOLS = [
    ("cellcharter",  "cellcharter_env", "cellcharter_runner.py",  600),
    ("mender",       "mender_env",      "mender_runner.py",       600),
    ("ccst",         "legacy_pyg",      "ccst_runner.py",         900),
    ("const",        "legacy_pyg",      "const_runner.py",        900),
    ("spaceflow",    "legacy_pyg",      "spaceflow_runner.py",    900),
    ("deepst",       "modern_pyg",      "deepst_runner.py",       900),
    ("sedr",         "modern_pyg",      "sedr_runner.py",         900),
    ("staligner",    "modern_pyg",      "staligner_runner.py",    900),
    ("nicheformer",  "nicheformer_env", "nicheformer_runner.py",  600),
    # R-side tools share r_tool_runner.py with --tool flag
    ("bayesspace",   "r_spatial",       "r_tool_runner.py --tool bayesspace", 900),
    ("precast",      "r_spatial",       "r_tool_runner.py --tool precast",    900),
    ("spatialpca",   "r_spatial",       "r_tool_runner.py --tool spatialpca", 900),
]


def run_one(tool, env, runner, timeout, dataset="dlpfc_151673", seed=42):
    out_dir = OUT_ROOT / dataset / tool
    out_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        str(CONDA), "run", "-n", env, "--no-capture-output",
        "python", *(RUNNERS / runner).parts if isinstance(runner, str) and " " not in runner else [],
    ]
    # Handle "r_tool_runner.py --tool X" composite scripts
    if " " in runner:
        script, *extra = runner.split()
        cmd = [
            str(CONDA), "run", "-n", env, "--no-capture-output",
            "python", str(RUNNERS / script), *extra,
        ]
    cmd += ["--dataset", dataset, "--seed", str(seed),
            "--out", str(out_dir), "--no-h5ad"]
    t0 = time.time()
    print(f"\n=== {tool} (env={env}) ===")
    print(" ".join(cmd))
    try:
        proc = subprocess.run(cmd, timeout=timeout, capture_output=True, text=True)
    except subprocess.TimeoutExpired:
        return {"tool": tool, "ok": False, "reason": f"timeout > {timeout}s"}
    elapsed = round(time.time() - t0, 1)
    rj = out_dir / "result.json"
    if not rj.exists():
        return {"tool": tool, "ok": False, "reason": "no result.json",
                "elapsed": elapsed, "stderr_tail": proc.stderr[-300:]}
    res = json.loads(rj.read_text())
    err = res.get("error")
    ari = res.get("ari")
    if err or ari is None:
        return {"tool": tool, "ok": False, "reason": err or "ari is null",
                "elapsed": elapsed, "ari": ari, "method": res.get("method")}
    return {"tool": tool, "ok": True, "elapsed": elapsed, "ari": ari,
            "nmi": res.get("nmi"), "method": res.get("method")}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tool", default=None,
                    help="Run only this tool (default: all)")
    ap.add_argument("--dataset", default="dlpfc_151673")
    args = ap.parse_args()

    results = []
    for tool, env, runner, timeout in TOOLS:
        if args.tool and args.tool != tool:
            continue
        results.append(run_one(tool, env, runner, timeout, args.dataset))
        print(json.dumps(results[-1], indent=2))

    print("\n\n=== Summary ===")
    ok = sum(1 for r in results if r["ok"])
    print(f"PASS: {ok}/{len(results)}")
    print(f"{'tool':<14} {'ok':<5} {'ari':<8} {'nmi':<8} {'elapsed':<8} reason")
    for r in results:
        print(f"{r['tool']:<14} {str(r['ok']):<5} "
              f"{str(r.get('ari','-')):<8} {str(r.get('nmi','-')):<8} "
              f"{str(r.get('elapsed','-')):<8} "
              f"{r.get('reason','')}")

    OUT_ROOT.mkdir(parents=True, exist_ok=True)
    summary_path = OUT_ROOT / f"{args.dataset}_summary.json"
    summary_path.write_text(json.dumps(results, indent=2))
    print(f"\nWrote: {summary_path}")
    sys.exit(0 if ok == len(results) else 1)


if __name__ == "__main__":
    main()
