"""Phase A — blind-objective signal study.

Diagnosis: the product selects domain results by a single weak proxy (PAS, spatial
coherence), which Goodhart-games (151507: lowest-PAS seed = worst ARI). This script
gathers, for several DLPFC slices over many GraphST seeds, a PANEL of GT-free signals
per clustering plus the true ARI (used ONLY to study which signals predict quality):

  pas        : spatial coherence (lower=better)  [current criterion]
  emb_sil    : silhouette in the GraphST embedding (higher=better separation)
  expr_sil   : silhouette in expression PCA space (molecular distinctness)
  marker     : mean top rank_genes_groups score (how strong each domain's markers are)
  balance    : normalised entropy of domain sizes (penalise degenerate splits)
  ari        : adjusted Rand vs ground truth  -- EVALUATION ONLY, never an input

Output: docs/tier2/objective_study.json  -> analysed in Phase B.
"""
import sys, os, json, random, glob, gc
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
import numpy as np
import torch
torch.use_deterministic_algorithms(True, warn_only=True)
import scanpy as sc
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "baselines" / "runners"))
sys.path.insert(0, str(REPO / "src"))
from _common import mclust_via_subprocess  # noqa: E402
from GraphST import GraphST  # noqa: E402
from GraphST.utils import refine_label  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.metrics import adjusted_rand_score as ARI, silhouette_score  # noqa: E402
from spatial_explorer.ground_truth import compute_pas  # noqa: E402

# Full 12-slice DLPFC panel (Plan A expansion). The original 4 are cached in
# objective_study.json. Slices/output can be overridden via env so two GPU workers
# can split disjoint slice sets into separate files (avoids shared-file clobber),
# then merge -> objective_study.json. STUDY_SLICES="a,b,c"  STUDY_OUT=path.json
ALL_SLICES = ["151507", "151508", "151509", "151510",
              "151669", "151670", "151671", "151672",
              "151673", "151674", "151675", "151676"]
SLICES = os.environ.get("STUDY_SLICES", ",".join(ALL_SLICES)).split(",")
SEEDS = list(range(8))
OUT = Path(os.environ["STUDY_OUT"]) if os.environ.get("STUDY_OUT") else REPO / "docs/tier2/objective_study.json"


def _expr_pca(adata_counts):
    a = adata_counts.copy()
    sc.pp.normalize_total(a, target_sum=1e4)
    sc.pp.log1p(a)
    sc.pp.highly_variable_genes(a, n_top_genes=2000)
    a = a[:, a.var.highly_variable]
    sc.pp.scale(a, max_value=10)
    return PCA(n_components=20, random_state=0).fit_transform(a.X), a


def _marker_strength(adata_log, labels):
    a = adata_log.copy()
    a.obs["d"] = [str(x) for x in labels]
    if a.obs["d"].nunique() < 2:
        return 0.0
    try:
        sc.tl.rank_genes_groups(a, "d", method="wilcoxon", n_genes=20)
        sc_arr = a.uns["rank_genes_groups"]["scores"]
        vals = [abs(float(sc_arr[g][i])) for g in sc_arr.dtype.names for i in range(len(sc_arr[g]))]
        return float(np.mean(vals))
    except Exception:
        return 0.0


def _balance(labels):
    _, cnt = np.unique(labels, return_counts=True)
    p = cnt / cnt.sum()
    ent = -(p * np.log(p + 1e-12)).sum()
    return float(ent / np.log(len(cnt) + 1e-12))


def _run_seed(base, s, gt, sp, expr_pca, log_ad, K):
    random.seed(s); np.random.seed(s); torch.manual_seed(s); torch.cuda.manual_seed_all(s)
    torch.backends.cudnn.deterministic = True; torch.backends.cudnn.benchmark = False
    a = base.copy()
    a = GraphST.GraphST(adata=a, device="cuda", random_seed=s).train()
    emb = PCA(n_components=20, random_state=s).fit_transform(a.obsm["emb"].copy())
    lab = mclust_via_subprocess(emb, list(a.obs_names), n_clusters=K, seed=s, model_name="EEE")
    a.obs["domain"] = lab.astype(str).values
    a.obs["domain"] = refine_label(a, radius=50, key="domain")
    p = a.obs["domain"].astype(str).values
    row = {
        "seed": s,
        "ari": round(float(ARI(gt, p)), 4),
        "pas": round(float(compute_pas(p, sp)["pas"]), 4),
        "emb_sil": round(float(silhouette_score(emb, p)), 4),
        "expr_sil": round(float(silhouette_score(expr_pca, p)), 4),
        "marker": round(_marker_strength(log_ad, p), 3),
        "balance": round(_balance(p), 4),
        "labels": [str(x) for x in p],
    }
    del a, emb, lab
    return row


def _gpu_cleanup():
    try:
        gc.collect()
        if torch.cuda.is_available():
            torch.cuda.synchronize()
            torch.cuda.empty_cache()
    except Exception:
        pass


def run_slice(sid, results, save):
    """All SEEDS for one slice, seed-level checkpointed + GPU-cleaned + 1 retry.

    Resumable: skips seeds already in results[sid]["rows"]. WSL2 GPU intermittently
    throws 'CUDA error: unknown error' under sustained load; one in-process retry after
    a cleanup recovers transients, and a hard failure kills the process so the outer
    relaunch loop restarts with a FRESH CUDA context (resuming from the checkpoint).
    """
    SRC = glob.glob(str(REPO / f"data/benchmarks/istbench/data/**/{sid}.h5ad"), recursive=True)[0]
    base = sc.read_h5ad(SRC); base.var_names_make_unique()
    base.obsm["spatial"] = base.obs[["imagerow", "imagecol"]].to_numpy(float)
    sc.pp.filter_genes(base, min_cells=50)  # match product
    gt = base.obs["original_domain"].astype(str).values
    K = int(base.obs["original_domain"].nunique())
    sp = base.obsm["spatial"]
    expr_pca, log_ad = _expr_pca(base)
    blk = results.setdefault(sid, {"slice": sid, "K": K, "n_obs": int(base.n_obs), "rows": []})
    done = {r["seed"] for r in blk["rows"]}
    for s in SEEDS:
        if s in done:
            print(f"  {sid} seed={s} cached", flush=True); continue
        try:
            row = _run_seed(base, s, gt, sp, expr_pca, log_ad, K)
        except RuntimeError as e:
            print(f"  {sid} seed={s} RuntimeError: {e}; cleanup + retry once", flush=True)
            _gpu_cleanup()
            row = _run_seed(base, s, gt, sp, expr_pca, log_ad, K)  # propagates on second failure
        blk["rows"].append(row)
        blk["rows"].sort(key=lambda r: r["seed"])
        save(results)  # checkpoint after EVERY seed (crash never loses prior seeds)
        print(f"  {sid} seed={s} ari={row['ari']} pas={row['pas']} emb_sil={row['emb_sil']} "
              f"expr_sil={row['expr_sil']} marker={row['marker']} balance={row['balance']}", flush=True)
        _gpu_cleanup()


def main():
    results = {}
    if OUT.exists():
        results = json.loads(OUT.read_text())

    def save(r):  # atomic: a SIGKILL mid-write can't corrupt the checkpoint
        tmp = OUT.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(r, indent=1))
        os.replace(tmp, OUT)

    for sid in SLICES:
        blk = results.get(sid)
        if blk and len({r["seed"] for r in blk["rows"]}) >= len(SEEDS):
            print(f"== {sid} complete, skip ==", flush=True); continue
        print(f"== {sid} ==", flush=True)
        run_slice(sid, results, save)
    print("DONE ->", OUT, flush=True)


if __name__ == "__main__":
    main()
