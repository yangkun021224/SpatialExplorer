"""Tier-2 Stage-C-lite diagnostic: is GraphST's 151669 underperformance (our
blind 0.434 vs reference 0.541) due to SEED variance? Run the product's exact
GraphST recipe across multiple seeds and report ARI (vs GT) + PAS (GT-free) per
seed. If high variance + PAS-best tracks ARI-best -> multi-seed + PAS selection
is a valid blind improvement.

Faithful to the product template: raw counts -> filter_genes(min_cells=50) ->
GraphST(random_seed=S).train() -> PCA(20) -> mclust_via_subprocess(EEE, K) ->
refine_label(radius=50). K = true #domains (fair SDD protocol).
"""
import sys, json
from pathlib import Path
import numpy as np
import scanpy as sc

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "baselines" / "runners"))
sys.path.insert(0, str(REPO / "src"))
from _common import mclust_via_subprocess  # noqa: E402
from GraphST import GraphST  # noqa: E402
from GraphST.utils import refine_label  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score  # noqa: E402
from spatial_explorer.ground_truth import compute_pas  # noqa: E402

SRC = REPO / "data/datasets/SDD/iSTBench/iSTBench_dataset/Data/DLPFC_sample2/original_data/151669.h5ad"
SEEDS = [0, 1, 2, 3, 42]


def _spatial(adata):
    if "spatial" in adata.obsm:
        return np.asarray(adata.obsm["spatial"], dtype=float)
    for xy in (("imagerow", "imagecol"), ("array_row", "array_col"), ("row", "col"), ("X", "Y")):
        if set(xy) <= set(adata.obs.columns):
            return adata.obs[list(xy)].to_numpy(dtype=float)
    raise RuntimeError("no spatial coords")


def run_seed(seed, K, gt, sp):
    a = sc.read_h5ad(SRC)
    a.var_names_make_unique()
    a.obsm["spatial"] = sp
    sc.pp.filter_genes(a, min_cells=50)
    model = GraphST.GraphST(adata=a, device="cuda", random_seed=seed)
    a = model.train()
    pca = PCA(n_components=20, random_state=seed)
    a.obsm["emb_pca"] = pca.fit_transform(a.obsm["emb"].copy())
    lab = mclust_via_subprocess(a.obsm["emb_pca"], list(a.obs_names),
                                n_clusters=K, seed=seed, model_name="EEE")
    a.obs["domain"] = lab.astype(str).values
    a.obs["domain"] = refine_label(a, radius=50, key="domain")
    pred = a.obs["domain"].astype(str).values
    ari = adjusted_rand_score(gt, pred)
    nmi = normalized_mutual_info_score(gt, pred)
    pas = compute_pas(pred, sp).get("pas")
    return {"seed": seed, "ari": round(float(ari), 4), "nmi": round(float(nmi), 4),
            "pas": round(float(pas), 4) if pas is not None else None}


def main():
    base = sc.read_h5ad(SRC)
    base.var_names_make_unique()
    gt = base.obs["original_domain"].astype(str).values
    K = int(base.obs["original_domain"].nunique())
    sp = _spatial(base)
    print(f"151669: n_obs={base.n_obs} K(true)={K} | reference GraphST=0.541, our single-seed=0.434")
    rows = []
    for s in SEEDS:
        try:
            r = run_seed(s, K, gt, sp)
        except Exception as e:
            r = {"seed": s, "error": f"{type(e).__name__}: {e}"}
        print("RESULT", json.dumps(r))
        rows.append(r)
    ok = [r for r in rows if "ari" in r]
    if ok:
        aris = [r["ari"] for r in ok]
        # blind pick = lowest PAS
        pas_pick = min((r for r in ok if r.get("pas") is not None), key=lambda r: r["pas"], default=None)
        print("\n===== SUMMARY =====")
        print(f"ARI across seeds: min={min(aris)} max={max(aris)} mean={round(np.mean(aris),4)}")
        if pas_pick:
            print(f"BLIND PAS-best seed={pas_pick['seed']} -> ARI={pas_pick['ari']} (PAS={pas_pick['pas']})")
        print(f"ARI-best seed -> {max(ok, key=lambda r: r['ari'])}")
    Path(REPO / "docs/tier2/graphst_151669_seed_diagnostic.json").write_text(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
