"""SpatialToolkit end-to-end smoke test (Phase A Gate 第 5 项)。

集成测试：fresh 加载 visium 数据集，不用 fixture，
模拟真实用户场景。调用 2 个 wrapper 函数验证完整工作流。
"""
import pandas as pd
import pytest
import squidpy as sq

from spatial_explorer import SpatialToolkit


def _load_visium_fresh():
    """加载 visium 数据集，带 figshare 403 fallback。"""
    try:
        return sq.datasets.visium_hne_adata()
    except Exception:
        import scanpy as sc
        import warnings
        warnings.warn("visium_hne_adata unavailable, using visium_sge fallback")
        adata = sc.datasets.visium_sge(sample_id="V1_Human_Lymph_Node")
        adata.var_names_make_unique()
        sc.pp.filter_genes(adata, min_cells=10)
        sc.pp.normalize_total(adata, target_sum=1e4)
        sc.pp.log1p(adata)
        sc.pp.highly_variable_genes(adata, n_top_genes=2000)
        sc.pp.pca(adata, n_comps=15)
        sc.pp.neighbors(adata)
        sc.tl.leiden(adata, key_added="cluster", resolution=0.5)
        return adata


def test_spatial_toolkit_e2e_smoke():
    """
    End-to-end smoke test for SpatialToolkit.

    模拟真实用户场景：fresh 加载 visium 数据，调用 wrapper 完整工作流。

    Phase A Gate 第 5 项（spec §6）：在 visium 数据集上
    调用 wrapper.analyze_spatial_autocorr() 能返回 Moran's I 结果。
    """
    # ---- 1. Fresh 加载数据（不用 fixture，模拟真实用户场景） ----
    adata = _load_visium_fresh()
    print(f"Loaded visium data: {adata.shape[0]} cells x {adata.shape[1]} genes")

    # ---- 2. 实例化 toolkit ----
    toolkit = SpatialToolkit()

    # ---- 3. Wrapper #1: analyze_spatial_autocorr (Phase A Gate 第 5 项核心) ----
    result = toolkit.analyze_spatial_autocorr(adata, n_perms=10, n_jobs=1)
    assert isinstance(result, pd.DataFrame), f"expected DataFrame, got {type(result)}"
    assert "I" in result.columns, f"Missing 'I' column. Columns: {list(result.columns)}"
    assert len(result) > 0, "Empty Moran's I result"
    assert result["I"].notna().any(), "All Moran's I values are NaN"
    # 范围检查
    i_values = result["I"].dropna()
    assert (i_values >= -1).all() and (i_values <= 1).all(), (
        f"Moran's I out of [-1, 1]: min={i_values.min()}, max={i_values.max()}"
    )
    assert "moranI" in adata.uns
    print(
        f"analyze_spatial_autocorr OK: {len(result)} genes, "
        f"top I = {result['I'].iloc[0]:.4f}"
    )
    print(f"  Top 3 genes: {list(result.nlargest(3, 'I').index)}")

    # ---- 4. Wrapper #2: compute_interaction_matrix (验证 wrapper 链可串联) ----
    toolkit.compute_interaction_matrix(adata, cluster_key="cluster")
    assert "cluster_interactions" in adata.uns, (
        "cluster_interactions not stored after compute_interaction_matrix"
    )
    import numpy as np
    matrix = adata.uns["cluster_interactions"]
    assert isinstance(matrix, np.ndarray)
    n_clusters = len(adata.obs["cluster"].cat.categories)
    assert matrix.shape == (n_clusters, n_clusters)
    print(f"compute_interaction_matrix OK: {matrix.shape} matrix")

    # ---- 5. 验证 list_tools 一致性 ----
    tools = toolkit.list_tools()
    assert len(tools) == 8, f"Expected 8 tools, got {len(tools)}"
    print(f"list_tools OK: {len(tools)} tools")

    print("\nPhase A Gate verification PASSED — SpatialToolkit end-to-end smoke test OK")
