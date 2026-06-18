"""Controlled test: does GraphST on 151669 do better with ARRAY coords (row,col,
what the product's loader uses) or PIXEL coords (imagerow,imagecol, standard
Visium physical positions)? Same seeds, determinism ON.
"""
import sys, os, json, random
from pathlib import Path
import numpy as np
os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
import torch
torch.use_deterministic_algorithms(True, warn_only=True)
import scanpy as sc

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "baselines" / "runners")); sys.path.insert(0, str(REPO / "src"))
from _common import mclust_via_subprocess
from GraphST import GraphST
from GraphST.utils import refine_label
from sklearn.decomposition import PCA
from sklearn.metrics import adjusted_rand_score as ARI

SRC = REPO / "data/datasets/SDD/iSTBench/iSTBench_dataset/Data/DLPFC_sample2/original_data/151669.h5ad"
SEEDS = [0, 1, 2]


def seed_all(s):
    random.seed(s); np.random.seed(s); torch.manual_seed(s); torch.cuda.manual_seed_all(s)
    torch.backends.cudnn.deterministic = True; torch.backends.cudnn.benchmark = False


def run(seed, K, gt, coord_cols):
    seed_all(seed)
    a = sc.read_h5ad(SRC); a.var_names_make_unique()
    a.obsm["spatial"] = a.obs[coord_cols].to_numpy(float)
    sc.pp.filter_genes(a, min_cells=50)
    a = GraphST.GraphST(adata=a, device="cuda", random_seed=seed).train()
    a.obsm["emb_pca"] = PCA(n_components=20, random_state=seed).fit_transform(a.obsm["emb"].copy())
    lab = mclust_via_subprocess(a.obsm["emb_pca"], list(a.obs_names), n_clusters=K, seed=seed, model_name="EEE")
    a.obs["domain"] = lab.astype(str).values
    a.obs["domain"] = refine_label(a, radius=50, key="domain")
    return round(float(ARI(gt, a.obs["domain"].astype(str).values)), 4)


def main():
    base = sc.read_h5ad(SRC); base.var_names_make_unique()
    gt = base.obs["original_domain"].astype(str).values
    K = int(base.obs["original_domain"].nunique())
    print(f"151669 K={K}; ref GraphST=0.541. Comparing ARRAY (row,col) vs PIXEL (imagerow,imagecol) coords.")
    res = {"array_rowcol": {}, "pixel_imagerowcol": {}}
    for seed in SEEDS:
        a_ari = run(seed, K, gt, ["row", "col"])
        p_ari = run(seed, K, gt, ["imagerow", "imagecol"])
        res["array_rowcol"][str(seed)] = a_ari
        res["pixel_imagerowcol"][str(seed)] = p_ari
        print(f"  seed={seed}: ARRAY(row,col)={a_ari}  PIXEL(imagerow,imagecol)={p_ari}  delta={round(p_ari-a_ari,4)}")
    am = np.mean(list(res["array_rowcol"].values())); pm = np.mean(list(res["pixel_imagerowcol"].values()))
    print(f"\nMEAN: ARRAY={round(am,4)}  PIXEL={round(pm,4)}  -> PIXEL better by {round(pm-am,4)}")
    Path(REPO / "docs/tier2/graphst_coords_151669.json").write_text(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
