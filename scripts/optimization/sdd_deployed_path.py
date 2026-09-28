"""Deployed-path evaluation of the agent's spatial-domain step on DLPFC-12 (prereg sdd_v3_deploy_pool_20260925,
部署路径评估, written before this ran).

For each slice the SDD code the runtime generates under the bundled plan (AnalystAgent._verified_direct_code_override)
is executed the way the analysis kernel executes it: the kernel's load preamble, the recorded original columns, then the
generated code. Input is the matrix cache, which carries the same spots, counts and coordinates as the pipeline's SDD
input (checked on 151673); K is the annotated class count, as in the runtime's ground-truth branch. The delivered
column is consensus_domains.

Before anything else, 151673 is checked against the D1 run of 2026-09-27: the generated code must equal the code D1
executed and the delivered labels must equal D1's. On a mismatch the script stops (exit 2) without running the rest.

Usage: python scripts/optimization/sdd_deployed_path.py [--slices 151507,...]
Writes outputs/sdd_deployed_path_20260927/{<slice>/labels.npz, results.json}. Needs no network.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
os.environ.setdefault("MPLBACKEND", "Agg")

SLICES = ["151507", "151508", "151509", "151510", "151669", "151670", "151671", "151672",
          "151673", "151674", "151675", "151676"]
CACHE = "outputs/tool_matrix_20260923/_sdd_run/dlpfc{}_visium/data/adata_cache.h5ad"
OUT = ROOT / "outputs/sdd_deployed_path_20260927"
D1 = ROOT / "outputs/core8_e2e_regress_20260927_gstbst/dlpfc151673_visium"
TRUTH = "original_domain"
COLS = ("consensus_domains", "graphst_domains", "consensus_domains_unrefined")

# The analysis kernel's load preamble (AnalystAgent's executor, as saved in D1's step-2 notebook), minus the
# IPython magic and the plotting style that do not touch the data.
PREAMBLE = """
import sys, os
_src_dir = {src!r}
if _src_dir not in sys.path:
    sys.path.insert(0, _src_dir)
import scanpy as sc
import numpy as np
import pandas as pd
import warnings
warnings.filterwarnings('ignore')
_data_path = {path!r}
ADATA_PATH = _data_path
output_h5ad_path = _data_path
adata = sc.read_h5ad(_data_path)
adata.var_names_make_unique()
_ORIGINAL_COLS = set(adata.obs.columns)
"""


def generated_code(n_obs: int, n_vars: int, k: int) -> str:
    from spatial_explorer.agents.analyst_agent import AnalystAgent
    from spatial_explorer.agents.planner_agent import AnalysisStep
    from spatial_explorer.data_io.platform_context import PlatformContext

    step = AnalysisStep(scale_name="scale_1_spatial_domains",
                        scale_goal="Detect spatial domains from expression and spatial coordinates.",
                        skill_name="Spatial Domain Detection", skill_category="spatial_domain_detection",
                        selected_tools=["graphst", "banksy", "stagate", "spagcn"])
    pc = PlatformContext(platform="visium", n_obs=n_obs, n_vars=n_vars, resolution_um=55.0,
                         has_ground_truth=True, ground_truth_col=TRUTH, ground_truth_n_classes=k)
    code = AnalystAgent._verified_direct_code_override(step, {"n_classes": k}, platform_context=pc)
    if not code:
        raise RuntimeError("the runtime generated no SDD code")
    return code


def run_slice(sl: str) -> dict:
    import anndata as ad
    import numpy as np
    from sklearn.metrics import adjusted_rand_score

    work = OUT / sl
    work.mkdir(parents=True, exist_ok=True)
    path = work / "adata_cache.h5ad"
    shutil.copyfile(ROOT / CACHE.format(sl), path)          # the template writes back to its input
    head = ad.read_h5ad(path, backed="r")
    k = int(head.obs[TRUTH].dropna().astype(str).nunique())
    n_obs, n_vars = head.n_obs, head.n_vars
    head.file.close()
    code = generated_code(n_obs, n_vars, k)
    (work / "generated_sdd_code.py").write_text(code, encoding="utf-8")
    ns: dict = {"__name__": "__sdd_kernel__"}
    t0 = time.time()
    exec(compile(PREAMBLE.format(src=str(ROOT / "src"), path=str(path)), "<kernel preamble>", "exec"), ns)
    exec(compile(code, f"<sdd {sl}>", "exec"), ns)
    elapsed = time.time() - t0
    a = ns["adata"]
    truth = a.obs[TRUTH].astype(str)
    keep = truth.notna() & (truth.str.lower() != "nan")
    rec = {"slice": sl, "k": k, "n_obs": int(a.n_obs), "n_scored": int(keep.sum()), "elapsed_s": round(elapsed, 1)}
    labels = {}
    for c in COLS:
        if c in a.obs.columns:
            lab = a.obs[c].astype(str)
            labels[c] = lab.to_numpy()
            rec[c] = {"ari": float(adjusted_rand_score(truth[keep], lab[keep])), "n_domains": int(lab.nunique())}
    np.savez_compressed(work / "labels.npz", obs_names=np.asarray(a.obs_names), **labels)
    path.unlink(missing_ok=True)                                  # ~0.3 GB each; the labels are kept
    ns.clear()
    return rec


def check_d1(rec_code: str) -> tuple[bool, str]:
    """The code 151673 gets here must be the code D1 executed, and the delivered labels D1's."""
    import anndata as ad
    import numpy as np

    nb = json.loads((D1 / "sub_notebooks/step2_spatial_domain_detection.ipynb").read_text(encoding="utf-8"))
    cells = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
    executed = next(c for c in cells if "GraphST" in c and "_ladder_ks" in c)
    if not executed.rstrip().endswith(rec_code.rstrip()):
        return False, "generated code differs from the code D1 executed"
    d1 = ad.read_h5ad(D1 / "data/adata_cache.h5ad", backed="r")
    d1_lab = d1.obs["consensus_domains"].astype(str).reindex(d1.obs_names)
    got = np.load(OUT / "151673/labels.npz", allow_pickle=True)
    ours = dict(zip(got["obs_names"], got["consensus_domains"]))
    diff = sum(ours.get(o) != v for o, v in d1_lab.items())
    d1.file.close()
    return diff == 0, f"{diff} of {len(d1_lab)} delivered labels differ from D1"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--slices", default=",".join(SLICES))
    slices = [s for s in ap.parse_args().slices.split(",") if s]
    OUT.mkdir(parents=True, exist_ok=True)
    results_f = OUT / "results.json"
    results = json.loads(results_f.read_text()) if results_f.exists() else {}
    order = (["151673"] if "151673" in slices else []) + [s for s in slices if s != "151673"]
    for sl in order:
        if sl in results:
            print(f"{sl}: already done", flush=True)
            continue
        rec = run_slice(sl)
        results[sl] = rec
        results_f.write_text(json.dumps(results, indent=1))
        print(f"{sl}: K={rec['k']} delivered consensus ARI={rec['consensus_domains']['ari']:.4f} "
              f"(graphst_domains {rec.get('graphst_domains', {}).get('ari', float('nan')):.4f}) {rec['elapsed_s']}s", flush=True)
        if sl == "151673":
            ok, why = check_d1((OUT / "151673/generated_sdd_code.py").read_text(encoding="utf-8"))
            print(f"D1 fidelity check: {'PASS' if ok else 'FAIL'} ({why})", flush=True)
            if not ok:
                return 2
    done = [results[s] for s in SLICES if s in results]
    if len(done) == len(SLICES):
        mean = statistics.mean(r["consensus_domains"]["ari"] for r in done)
        print(f"deployed path, 12-slice mean delivered ARI: {mean:.4f} (paper GraphST 0.5572, diff {mean - 0.557217:+.4f})",
              flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
