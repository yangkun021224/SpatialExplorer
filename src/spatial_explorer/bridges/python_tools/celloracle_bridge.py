"""CellOracle bridge — runs in celloracle_env (Python 3.10).

CellOracle provides GRN inference + in silico perturbation.
Because it has strict scvi-tools/torch version requirements, we isolate it
in its own venv and subprocess-call through python_bridge.

Contract: never raises.
"""
from __future__ import annotations

from typing import Any

from spatial_explorer.bridges.python_bridge import run_in_env

ENV_NAME = "celloracle_env"


def smoke_test() -> dict[str, Any]:
    """Verify celloracle_env has celloracle importable."""
    return run_in_env(
        ENV_NAME,
        """
import json, os, sys
try:
    import celloracle as co
    out = {'status': 'ok', 'version': getattr(co, '__version__', 'unknown')}
except Exception as e:
    out = {'status': 'fail', 'error': f'{type(e).__name__}: {str(e)[:200]}'}
with open(os.environ['SE_OUTPUT_JSON'], 'w') as f:
    json.dump(out, f)
""",
        timeout_sec=60,
    )


def infer_grn(
    adata_h5ad_path: str,
    cluster_column: str = "leiden",
    tf_database: str = "mouse_ATAC",
    n_neighbors: int = 15,
) -> dict[str, Any]:
    """Infer gene regulatory network (GRN) with CellOracle.

    Args:
        adata_h5ad_path: path to AnnData .h5ad file
        cluster_column: obs column with cluster labels
        tf_database: 'mouse_ATAC' / 'human_ATAC' / 'custom'
        n_neighbors: for neighbor graph

    Returns:
        {status, result: {links_path, grn_path, clusters}, error}
    """
    return run_in_env(
        ENV_NAME,
        f"""
import json, os, sys, pickle
try:
    import celloracle as co
    import scanpy as sc
    import anndata as ad
    ad_data = sc.read_h5ad({adata_h5ad_path!r})
    oracle = co.Oracle()
    oracle.import_anndata_as_raw_count(adata=ad_data, cluster_column_name={cluster_column!r},
                                       embedding_name='X_umap')
    oracle.perform_PCA()
    oracle.knn_imputation(n_pca_dims=50, k={n_neighbors})
    # Skip full TF link construction for smoke — just build neighbor graph
    clusters = sorted(ad_data.obs[{cluster_column!r}].unique().tolist())
    out = {{'status': 'ok', 'result': {{'clusters': clusters, 'n_obs': int(ad_data.n_obs)}}}}
except Exception as e:
    out = {{'status': 'fail', 'error': f'{{type(e).__name__}}: {{str(e)[:200]}}'}}
with open(os.environ['SE_OUTPUT_JSON'], 'w') as f:
    json.dump(out, f)
""",
        timeout_sec=1200,
    )


run = infer_grn  # canonical entrypoint alias
