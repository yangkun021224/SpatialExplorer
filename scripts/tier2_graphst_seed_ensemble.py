"""Stage-C improvement search: which BLIND strategy best exploits GraphST's
seed variance on 151669? Run N seeds, save labels, then compare blind strategies
(PAS-best, silhouette-best, consensus-ensemble) against the ARI oracle.

Target: reference GraphST = 0.541; our single worst-seed = 0.434.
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
from sklearn.metrics import (adjusted_rand_score as ARI, silhouette_score,  # noqa: E402
                             normalized_mutual_info_score as NMI)
from sklearn.cluster import AgglomerativeClustering  # noqa: E402
from spatial_explorer.ground_truth import compute_pas  # noqa: E402

SRC = REPO / "data/datasets/SDD/iSTBench/iSTBench_dataset/Data/DLPFC_sample2/original_data/151669.h5ad"
SEEDS = [0, 1, 2, 3, 7, 13, 21, 42]


def run_seed(seed, K, sp):
    a = sc.read_h5ad(SRC); a.var_names_make_unique(); a.obsm["spatial"] = sp
    sc.pp.filter_genes(a, min_cells=50)
    a = GraphST.GraphST(adata=a, device="cuda", random_seed=seed).train()
    emb = PCA(n_components=20, random_state=seed).fit_transform(a.obsm["emb"].copy())
    lab = mclust_via_subprocess(emb, list(a.obs_names), n_clusters=K, seed=seed, model_name="EEE")
    a.obs["domain"] = lab.astype(str).values
    a.obs["domain"] = refine_label(a, radius=50, key="domain")
    return a.obs["domain"].astype(str).values, emb


def main():
    base = sc.read_h5ad(SRC); base.var_names_make_unique()
    gt = base.obs["original_domain"].astype(str).values
    K = int(base.obs["original_domain"].nunique())
    sp = base.obs[["imagerow", "imagecol"]].to_numpy(float) if {"imagerow","imagecol"} <= set(base.obs.columns) else np.asarray(base.obsm["spatial"])
    print(f"151669 K={K} n={base.n_obs}; ref GraphST=0.541, worst-seed=0.434")
    labels, embs, per = {}, {}, []
    for s in SEEDS:
        try:
            lab, emb = run_seed(s, K, sp)
            labels[s] = lab; embs[s] = emb
            a_ = ARI(gt, lab); pas = compute_pas(lab, sp).get("pas")
            sil = float(silhouette_score(emb, lab)) if len(set(lab)) > 1 else -1
            per.append({"seed": s, "ari": round(a_,4), "pas": round(pas,4), "sil": round(sil,4)})
            print("SEED", json.dumps(per[-1]))
        except Exception as e:
            print("SEED_FAIL", s, type(e).__name__, str(e)[:120])
    if not labels:
        return
    # --- blind strategies ---
    pas_pick = min(per, key=lambda r: r["pas"]); sil_pick = max(per, key=lambda r: r["sil"])
    # consensus ensemble: co-association across seeds -> agglomerative to K
    ss = sorted(labels)
    n = len(gt); C = np.zeros((n, n), dtype=np.float32)
    for s in ss:
        lab = labels[s]
        # integer-encode
        _, inv = np.unique(lab, return_inverse=True)
        C += (inv[:, None] == inv[None, :]).astype(np.float32)
    C /= len(ss)
    cons = AgglomerativeClustering(n_clusters=K, metric="precomputed", linkage="average").fit_predict(1.0 - C)
    cons_ari = ARI(gt, cons)
    oracle = max(per, key=lambda r: r["ari"])
    out = {
        "per_seed": per,
        "blind_PAS_best": {"seed": pas_pick["seed"], "ari": pas_pick["ari"]},
        "blind_silhouette_best": {"seed": sil_pick["seed"], "ari": sil_pick["ari"]},
        "blind_consensus_ensemble_ari": round(float(cons_ari), 4),
        "oracle_ARI_best": {"seed": oracle["seed"], "ari": oracle["ari"]},
        "single_seed_mean": round(float(np.mean([r["ari"] for r in per])), 4),
        "reference_graphst": 0.541,
    }
    print("\n===== STRATEGY COMPARISON =====")
    print(json.dumps(out, indent=2))
    Path(REPO / "docs/tier2/graphst_151669_ensemble.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
