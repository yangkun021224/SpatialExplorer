"""Validate the PRODUCT's modified GraphST template (multi-restart + PAS-best) by
executing the exact generated template code on real 151669 (K=5 substituted, as the
orchestrator does), then scoring graphst_domains vs GT.
"""
import sys, re, tempfile
from pathlib import Path
import numpy as np
import scanpy as sc

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from spatial_explorer.agents.analyst_agent import AnalystAgent  # noqa: E402
from sklearn.metrics import adjusted_rand_score, normalized_mutual_info_score  # noqa: E402

SRC = REPO / "data/datasets/SDD/iSTBench/iSTBench_dataset/Data/DLPFC_sample2/original_data/151669.h5ad"

adata = sc.read_h5ad(SRC)
adata.var_names_make_unique()
if "spatial" not in adata.obsm:
    adata.obsm["spatial"] = adata.obs[["imagerow", "imagecol"]].to_numpy(float)
gt = adata.obs["original_domain"].astype(str).values
K = int(adata.obs["original_domain"].nunique())

code = AnalystAgent._verified_direct_tool_code("graphst")
# orchestrator substitutes n_clusters to the true K
code = re.sub(r"^(\s*(?:n_clusters|n_domains)\s*=\s*)\d+", rf"\g<1>{K}", code, flags=re.M)

output_h5ad_path = str(Path(tempfile.mkdtemp()) / "out.h5ad")
ns = {"adata": adata, "output_h5ad_path": output_h5ad_path}
print(f"Executing product GraphST template on 151669 (K={K}, default seeds 0,1,2)...")
exec(code, ns)
adata = ns["adata"]
pred = adata.obs["graphst_domains"].astype(str).values
ari = adjusted_rand_score(gt, pred)
nmi = normalized_mutual_info_score(gt, pred)
print(f"\n===== TEMPLATE RESULT =====")
print(f"graphst_domains: ARI={ari:.4f} NMI={nmi:.4f} | reference GraphST=0.541, old single-seed=0.434")
print("VERDICT:", "BEATS reference" if ari > 0.541 else ("matches/close" if ari > 0.49 else "below"))
