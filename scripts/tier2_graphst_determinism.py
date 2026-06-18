"""Can we make GraphST DETERMINISTIC (reproducible per seed) to tame the batch-to-
batch variance? Enable torch determinism + full seeding, run seeds 0-3 TWICE, and
check: (a) same seed -> same ARI (reproducible?), (b) seed-variance range, (c) does
best-by-PAS reliably beat reference 0.541?
"""
import sys, os, json, random
from pathlib import Path
import numpy as np

os.environ["CUBLAS_WORKSPACE_CONFIG"] = ":4096:8"
import torch
torch.use_deterministic_algorithms(True, warn_only=True)
import scanpy as sc

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "baselines" / "runners"))
sys.path.insert(0, str(REPO / "src"))
from _common import mclust_via_subprocess  # noqa: E402
from GraphST import GraphST  # noqa: E402
from GraphST.utils import refine_label  # noqa: E402
from sklearn.decomposition import PCA  # noqa: E402
from sklearn.metrics import adjusted_rand_score as ARI  # noqa: E402
from spatial_explorer.ground_truth import compute_pas  # noqa: E402

SRC = REPO / "data/datasets/SDD/iSTBench/iSTBench_dataset/Data/DLPFC_sample2/original_data/151669.h5ad"
SEEDS = [0, 1, 2, 3]


def seed_all(s):
    random.seed(s); np.random.seed(s); torch.manual_seed(s); torch.cuda.manual_seed_all(s)
    torch.backends.cudnn.deterministic = True; torch.backends.cudnn.benchmark = False


def run(seed, K, gt, sp):
    seed_all(seed)
    a = sc.read_h5ad(SRC); a.var_names_make_unique(); a.obsm["spatial"] = sp
    sc.pp.filter_genes(a, min_cells=50)
    a = GraphST.GraphST(adata=a, device="cuda", random_seed=seed).train()
    a.obsm["emb_pca"] = PCA(n_components=20, random_state=seed).fit_transform(a.obsm["emb"].copy())
    lab = mclust_via_subprocess(a.obsm["emb_pca"], list(a.obs_names), n_clusters=K, seed=seed, model_name="EEE")
    a.obs["domain"] = lab.astype(str).values
    a.obs["domain"] = refine_label(a, radius=50, key="domain")
    p = a.obs["domain"].astype(str).values
    return round(float(ARI(gt, p)), 4), round(float(compute_pas(p, sp)["pas"]), 4)


def main():
    base = sc.read_h5ad(SRC); base.var_names_make_unique()
    gt = base.obs["original_domain"].astype(str).values
    K = int(base.obs["original_domain"].nunique())
    sp = base.obs[["imagerow", "imagecol"]].to_numpy(float)
    print(f"DETERMINISM TEST 151669 K={K} (torch deterministic ON); ref=0.541")
    out = {"pass1": {}, "pass2": {}}
    for label in ("pass1", "pass2"):
        for s in SEEDS:
            ari, pas = run(s, K, gt, sp)
            out[label][str(s)] = {"ari": ari, "pas": pas}
            print(f"  {label} seed={s}: ARI={ari} PAS={pas}")
    # reproducibility check
    repro = all(out["pass1"][str(s)]["ari"] == out["pass2"][str(s)]["ari"] for s in SEEDS)
    print(f"\nREPRODUCIBLE (same seed -> same ARI across 2 passes): {repro}")
    aris = [out["pass1"][str(s)]["ari"] for s in SEEDS]
    pas_best_seed = min(SEEDS, key=lambda s: out["pass1"][str(s)]["pas"])
    print(f"ARI range: {min(aris)}-{max(aris)} | PAS-best seed={pas_best_seed} -> ARI={out['pass1'][str(pas_best_seed)]['ari']} (ref 0.541)")
    Path(REPO / "docs/tier2/graphst_determinism.json").write_text(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
