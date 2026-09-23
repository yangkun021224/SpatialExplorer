#!/usr/bin/env python3
"""Run ONE cell of the tool x dataset matrix, in its own process.

A cell = (dataset, tool, repetition). The process runs exactly one tool once
(over its fixed restart seeds) and exits. That is the point: E-9 found that a
tool's FIRST call in a process differs from its later calls, and the probe that
found it ran four tools in sequence in one process, so only the first was truly
cold. Here every cell is the first call in a fresh process, so cold-start stops
being a confounder by construction instead of being measured around.

Protocol, fixed in docs/tier2/prereg/tool_dataset_matrix_and_robustness_metric.md:

  * The adata is run20's own `data/adata_cache.h5ad` -- the exact matrix the
    tools saw in run20, with its preprocessing already applied. Re-deriving it
    here would introduce a difference that no comparison could then attribute.
  * Every `*_domains` column is dropped before the tool runs, so a tool can
    never see another tool's answer.
  * k comes from the truth column's class count, which is run20's existing
    protocol (`k_source: ground_truth`). Apart from k, truth is opened only
    after the tool has finished, to score what it already produced.
  * The tool runs over the same restart seeds the pipeline gives it, and BOTH
    the PAS-best partition (what the pipeline delivers) and every restart
    partition (what the consensus pools) are saved. Any policy can then be
    replayed offline from the labels without re-running anything.

Usage:
    python scripts/matrix_cell.py --dataset dlpfc151673_visium --tool graphst \
        --rep 0 --out outputs/tool_dataset_matrix/dlpfc151673_visium/graphst/rep0
"""
from __future__ import annotations

import argparse
import gc
import json
import os
import sys
import time
import traceback
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("CUBLAS_WORKSPACE_CONFIG", ":4096:8")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "baselines" / "runners"))
sys.path.insert(0, str(ROOT / "scripts"))

# The restart seeds the pipeline hands each tool. Repetitions re-run this SAME
# set in a fresh process: the question a repetition answers is "does a fixed
# seed give a fixed answer", not "what does another seed give".
RESTART_SEEDS = (0, 1, 2, 3, 4)

# The four tools the first matrix was built from. Pool expansion (see
# prereg/pool_expansion.md) adds more, so the accepted set is "anything with a
# runner" rather than this list -- but the list stays as the record of what the
# original 180-cell matrix contained.
TOOLS = ("graphst", "stagate", "banksy", "novae")


def _has_runner(tool: str) -> bool:
    return (ROOT / "baselines" / "runners" / f"{tool}_runner.py").is_file()


def _truth_col(obs) -> str | None:
    from score_blind_run import DOMAIN_TRUTH_COLS
    for c in DOMAIN_TRUTH_COLS:
        if c in obs.columns:
            return c
    return None


def _pas(labels, coords) -> float:
    """Spatial-autocorrelation proxy, lower = better. No ground truth involved."""
    if coords is None:
        return 1.0
    from spatial_explorer.ground_truth import compute_pas
    try:
        v = compute_pas(list(map(str, labels)), coords).get("pas")
        return float(v) if v is not None else 1.0
    except Exception:
        return 1.0



def _probe_cuda() -> tuple:
    """Ask a throwaway process whether this machine has a usable GPU.

    Out of process on purpose: see the call site. Returns
    (cuda_available, device_expected); cuda_available is None if the probe
    itself could not be run, which is recorded rather than guessed at.
    """
    import subprocess
    try:
        r = subprocess.run(
            [sys.executable, "-c",
             "import torch; print('1' if torch.cuda.is_available() else '0')"],
            capture_output=True, text=True, timeout=180,
        )
        tail = r.stdout.strip().splitlines()[-1].strip() if r.stdout.strip() else ""
        if tail == "1":
            return True, "cuda"
        if tail == "0":
            return False, "cpu"
        return None, f"unknown (probe rc={r.returncode})"
    except Exception as e:
        return None, f"unknown ({type(e).__name__})"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dataset", required=True)
    ap.add_argument("--tool", required=True)
    ap.add_argument("--rep", type=int, required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--run-dir", default="outputs/run20_trace_st_20260913")
    ap.add_argument("--n-clusters", type=int, default=None,
                    help="Override K instead of taking it from the truth column. "
                         "The benchmark convention is K = number of truth classes "
                         "(TRACE-ST's OPT-0, disclosed but not fixed); this flag "
                         "exists so a fully blind run can hand in an estimate that "
                         "read no labels. The truth column is still opened, but "
                         "ONLY after every decision, for scoring -- exactly as "
                         "before. Recorded as n_clusters_source.")
    ap.add_argument("--restart-seeds", default=None,
                    help="Comma-separated restart seeds; default is the pipeline's "
                         "0,1,2,3,4. A smaller set is for 'does it run' checks only "
                         "and is recorded in restart_seeds, so such a cell cannot "
                         "pass for a full measurement.")
    args = ap.parse_args()
    seeds = (tuple(int(s) for s in args.restart_seeds.split(",") if s.strip())
             if args.restart_seeds else RESTART_SEEDS)
    if not _has_runner(args.tool):
        print(f"no runner at baselines/runners/{args.tool}_runner.py", file=sys.stderr)
        return 2

    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cell: dict = {
        "dataset": args.dataset, "tool": args.tool, "rep": args.rep,
        "restart_seeds": list(seeds),
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "status": "running", "error": None,
    }

    def finish(code: int) -> int:
        cell["finished_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        (out / "cell.json").write_text(
            json.dumps(cell, indent=2, ensure_ascii=False), encoding="utf-8")
        print(json.dumps({k: v for k, v in cell.items()
                          if k not in ("traceback",)}, ensure_ascii=False)[:2000])
        return code

    import numpy as np
    import anndata as ad

    cache = ROOT / args.run_dir / args.dataset / "data" / "adata_cache.h5ad"
    if not cache.is_file():
        cell["status"] = "failed"
        cell["error"] = f"no adata_cache.h5ad at {cache}"
        return finish(2)

    t_load = time.time()
    adata = ad.read_h5ad(str(cache))
    cell["load_sec"] = round(time.time() - t_load, 1)
    cell["n_obs"], cell["n_vars"] = int(adata.n_obs), int(adata.n_vars)

    # A tool must not be able to read another tool's answer off the object.
    stale = [c for c in adata.obs.columns if c.endswith("_domains")]
    if stale:
        adata.obs.drop(columns=stale, inplace=True)
    cell["dropped_stale_columns"] = stale

    truth = _truth_col(adata.obs)
    cell["truth_col"] = truth
    if truth is None:
        cell["status"] = "skipped"
        cell["error"] = "no domain truth column -- not in scope for this matrix"
        return finish(0)

    tv = adata.obs[truth]
    k = int(tv[tv.notna() & (tv.astype(str) != "nan")].nunique())
    if k < 2:
        cell["status"] = "skipped"
        cell["error"] = f"truth column {truth!r} has {k} classes"
        return finish(0)
    if args.n_clusters is not None:
        if args.n_clusters < 2:
            cell["status"] = "failed"
            cell["error"] = f"--n-clusters {args.n_clusters} is not a usable K"
            return finish(2)
        cell["n_clusters_from_truth"] = k
        k = int(args.n_clusters)
        cell["n_clusters_source"] = "override"
    else:
        cell["n_clusters_source"] = "ground_truth"
    cell["n_clusters_target"] = k

    coords = adata.obsm["spatial"] if "spatial" in adata.obsm else None
    if coords is None:
        cell["pas_unavailable"] = True

    # Record the device, don't leave it to be grepped out of a log later. A cell
    # computed on CPU is not comparable with one computed on GPU -- different
    # reduction orders give different numbers -- and the whole point of one
    # process per cell is that every cell ran under the same conditions. When
    # the GPU disappears mid-run the tools fall back silently and the matrix
    # quietly becomes a mixture; this field is what makes that visible.
    # The probe runs in a SUBPROCESS, and that is the whole point. Importing
    # torch here initialises CUDA in THIS process, and five runners
    # (adept, ccst, const, spaceflow, spacel) set CUDA_VISIBLE_DEVICES="" at
    # module import precisely because their pinned torch has no sm_89 kernels
    # for this GPU. That assignment is a no-op once torch is already loaded, so
    # a parent-side `import torch` silently defeats every one of those guards
    # and hands the tool the exact device it was written to refuse. It cost two
    # tools a whole round of false "tool failed" records (adept: TypeError from
    # 'cuda:' + device_id; const: cpu/cuda:0 mismatch in Clusterator). The
    # instrumentation meant to make the device visible was changing it.
    cell["cuda_available"], cell["device_expected"] = _probe_cuda()

    import importlib
    try:
        runner = importlib.import_module(f"{args.tool}_runner")
    except Exception as e:
        cell["status"] = "failed"
        cell["error"] = f"cannot import {args.tool}_runner: {type(e).__name__}: {e}"
        cell["traceback"] = traceback.format_exc()
        return finish(1)

    from _common import set_seed

    restarts: dict[str, list[str]] = {}
    per_seed: list[dict] = []
    obs_names = list(map(str, adata.obs_names))

    for seed in seeds:
        rec: dict = {"seed": seed}
        t0 = time.time()
        try:
            set_seed(seed)
            work = adata.copy()
            pred_col, method = runner.run(work, k, seed)
            labels = work.obs[pred_col].astype(str).tolist()
            rec["method"] = method
            rec["n_domains"] = int(len(set(labels)))
            rec["pas"] = _pas(labels, coords)
            rec["elapsed_sec"] = round(time.time() - t0, 1)
            restarts[str(seed)] = labels
            del work
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"
            rec["traceback"] = traceback.format_exc()[-2000:]
            rec["elapsed_sec"] = round(time.time() - t0, 1)
            print(f"[cell] restart seed={seed} FAILED: {rec['error']}",
                  file=sys.stderr)
        per_seed.append(rec)
        gc.collect()

    # What the RUNNER actually got, as opposed to what this machine could have
    # offered it. `cuda_available` above is the machine's answer; this is the
    # tool's. They differ exactly when a runner switched the device off for
    # itself, which is the case the matrix has to be able to see.
    _torch = sys.modules.get("torch")
    cell["runner_cuda_visible_devices"] = os.environ.get("CUDA_VISIBLE_DEVICES")
    if _torch is not None:
        try:
            cell["device_used"] = "cuda" if _torch.cuda.is_available() else "cpu"
        except Exception as e:
            cell["device_used"] = f"unknown ({type(e).__name__})"
    else:
        cell["device_used"] = "no_torch"

    cell["restarts"] = per_seed
    if not restarts:
        cell["status"] = "failed"
        cell["error"] = "every restart failed"
        return finish(1)

    # What the pipeline delivers for this tool: the most spatially coherent
    # restart, chosen by PAS, which never sees the truth.
    ok = [r for r in per_seed if "error" not in r]
    best = min(ok, key=lambda r: r["pas"])
    cell["delivered_seed"] = best["seed"]
    cell["delivered_pas"] = best["pas"]
    cell["n_restarts_ok"] = len(ok)

    # ---- truth is opened only here, after every decision above ----
    from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score

    tvs = tv.astype(str).to_numpy()
    valid = np.array([s not in ("nan", "NaN", "None", "") for s in tvs])
    cell["n_scored"] = int(valid.sum())

    def score(labels):
        lab = np.asarray(labels, dtype=object)
        return {
            "ari": round(float(adjusted_rand_score(tvs[valid], lab[valid])), 6),
            "nmi": round(float(normalized_mutual_info_score(tvs[valid], lab[valid])), 6),
        }

    cell["delivered"] = score(restarts[str(best["seed"])])
    for r in per_seed:
        if "error" not in r:
            r.update(score(restarts[str(r["seed"])]))

    np.savez_compressed(
        out / "labels.npz",
        obs_names=np.array(obs_names, dtype=object),
        delivered=np.array(restarts[str(best["seed"])], dtype=object),
        **{f"restart_{s}": np.array(v, dtype=object) for s, v in restarts.items()},
    )
    cell["labels_npz"] = str(out / "labels.npz")

    # A cell with 2 of 5 restarts is not the same measurement as one with 5, and
    # the two it kept are the two that ran BEFORE whatever killed the rest --
    # a biased subset, not a smaller sample. Calling that "ok" is how the driver
    # would skip it forever and how the pool would silently be the wrong width.
    # It gets its own status so a later run picks it up.
    cell["status"] = "ok" if len(ok) == len(seeds) else "partial"
    return finish(0)


if __name__ == "__main__":
    sys.exit(main())
