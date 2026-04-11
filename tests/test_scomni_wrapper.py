"""SpatialToolkit wrapper 测试（Task 9-16 逐步追加）。"""
import pandas as pd
import pytest

from spatial_explorer.scomni_wrapper import SpatialToolkit


# ================================================================== #
# Task 9: 骨架导入和基础方法测试
# ================================================================== #


def test_spatial_toolkit_import():
    """SpatialToolkit 能正常导入并实例化。"""
    toolkit = SpatialToolkit()
    assert toolkit is not None


def test_list_tools_returns_8():
    """list_tools 返回 8 个工具名（5 A 类 + 3 B 类）。"""
    toolkit = SpatialToolkit()
    tools = toolkit.list_tools()
    assert len(tools) == 8, f"Expected 8 tools, got {len(tools)}: {tools}"
    expected = [
        "analyze_spatial_autocorr",
        "compute_interaction_matrix",
        "compute_co_occurrence",
        "receptor_ligand_analysis",
        "compute_ripley",
        "spatial_domain_identify",
        "stlearn_spatial_trajectory",
        "impute_method_run",
    ]
    for name in expected:
        assert name in tools, f"Missing tool: {name}"


def test_ensure_hvg(visium_adata):
    """ensure_hvg 能在 visium 数据上计算 HVG 并返回同一对象。"""
    toolkit = SpatialToolkit()
    # 先删除已有的 HVG（如果有），确保 ensure_hvg 真的计算
    if "highly_variable" in visium_adata.var.columns:
        visium_adata.var.drop(columns=["highly_variable"], inplace=True)
    result = toolkit.ensure_hvg(visium_adata)
    assert result is visium_adata, "ensure_hvg should return the same adata object"
    assert "highly_variable" in visium_adata.var.columns, "highly_variable not computed"
    n_hvg = visium_adata.var["highly_variable"].sum()
    assert n_hvg > 0, f"No highly variable genes found (sum=0)"
    print(f"ensure_hvg OK: {n_hvg} HVGs computed")


# ================================================================== #
# Task 10: analyze_spatial_autocorr TDD
# ================================================================== #


def test_analyze_spatial_autocorr(visium_adata):
    """
    analyze_spatial_autocorr 返回包含 Moran's I 的 DataFrame。

    使用 conftest.py 的 visium_adata fixture (squidpy.datasets.visium_hne_adata)。
    fixture 已做 .copy() 隔离。n_perms=10 + n_jobs=1 加速测试。
    """
    toolkit = SpatialToolkit()
    result = toolkit.analyze_spatial_autocorr(visium_adata, n_perms=10, n_jobs=1)

    # 验证返回类型
    assert isinstance(result, pd.DataFrame), f"Expected DataFrame, got {type(result)}"

    # 验证包含 Moran's I 列
    assert "I" in result.columns, (
        f"Missing 'I' column (Moran's I). Columns: {list(result.columns)}"
    )

    # 验证非空
    assert len(result) > 0, "Empty Moran's I result DataFrame"

    # 验证 adata.uns 也存了结果
    assert "moranI" in visium_adata.uns, (
        f"'moranI' not in adata.uns. Keys: {list(visium_adata.uns.keys())}"
    )

    print(f"analyze_spatial_autocorr OK: {len(result)} genes, "
          f"top I = {result['I'].iloc[0]:.4f}")


def test_analyze_spatial_autocorr_custom_genes(visium_adata):
    """测试传入自定义 genes 列表。"""
    toolkit = SpatialToolkit()
    custom_genes = visium_adata.var_names[:10].tolist()
    result = toolkit.analyze_spatial_autocorr(
        visium_adata, genes=custom_genes, n_perms=10, n_jobs=1,
    )
    assert isinstance(result, pd.DataFrame)
    assert len(result) > 0
    # 结果基因数应 <= 传入数量（某些基因可能被过滤）
    assert len(result) <= len(custom_genes), (
        f"Result has {len(result)} genes but only {len(custom_genes)} were requested"
    )
    print(f"Custom genes OK: {len(result)}/{len(custom_genes)} genes returned")


# ================================================================== #
# Task 11: compute_interaction_matrix TDD
# ================================================================== #


def test_compute_interaction_matrix(visium_adata):
    """
    compute_interaction_matrix 计算交互矩阵并存入 adata.uns。

    验证：函数不报错 + spatial_neighbors 被计算 + 矩阵存入 uns。
    """
    toolkit = SpatialToolkit()
    toolkit.compute_interaction_matrix(visium_adata, cluster_key="cluster")

    # 验证 spatial neighbors 被计算
    assert "spatial_connectivities" in visium_adata.obsp, (
        f"'spatial_connectivities' not in adata.obsp after compute_interaction_matrix. "
        f"Keys: {list(visium_adata.obsp.keys())}"
    )

    # 验证交互矩阵存入 uns
    assert "cluster_interactions" in visium_adata.uns, (
        f"'cluster_interactions' not in adata.uns. Keys: {list(visium_adata.uns.keys())}"
    )

    # 验证矩阵维度合理（应为 n_clusters x n_clusters）
    import numpy as np
    matrix = visium_adata.uns["cluster_interactions"]
    assert isinstance(matrix, np.ndarray), f"Expected ndarray, got {type(matrix)}"
    n_clusters = len(visium_adata.obs["cluster"].cat.categories)
    assert matrix.shape == (n_clusters, n_clusters), (
        f"Expected shape ({n_clusters}, {n_clusters}), got {matrix.shape}"
    )

    print(f"compute_interaction_matrix OK: {matrix.shape} matrix for {n_clusters} clusters")


# ================================================================== #
# Task 12: compute_co_occurrence TDD
# ================================================================== #


def test_compute_co_occurrence(visium_adata):
    """
    compute_co_occurrence 计算共现概率并存入 adata.uns。

    验证：函数不报错 + uns 中出现 co_occurrence 相关 key。
    chosen_clusters 从数据中取前 2 个 cluster categories。
    """
    toolkit = SpatialToolkit()
    clusters = list(visium_adata.obs["cluster"].cat.categories[:2])
    uns_keys_before = set(visium_adata.uns.keys())

    toolkit.compute_co_occurrence(
        visium_adata, cluster_key="cluster", chosen_clusters=clusters,
    )

    uns_keys_after = set(visium_adata.uns.keys())
    new_keys = uns_keys_after - uns_keys_before

    # squidpy.gr.co_occurrence 存储结果的 key 名取决于版本
    # 检查是否有任何包含 "co_occurrence" 的新 key
    assert any("co_occurrence" in k for k in new_keys), (
        f"No co_occurrence key added to adata.uns after compute_co_occurrence. "
        f"New keys: {new_keys}. All keys: {list(visium_adata.uns.keys())}"
    )

    print(f"compute_co_occurrence OK: new uns keys = {new_keys}")


# ================================================================== #
# Task 13: receptor_ligand_analysis TDD
# ================================================================== #


def test_receptor_ligand_analysis(visium_adata):
    """
    receptor_ligand_analysis 运行 ligrec 并存储结果。

    验证：函数不报错 + 结果存入 adata.uns["{cluster_key}_ligrec"]。
    n_perms=10 加速测试。source_groups 从数据中取前 2 个 cluster。

    注意：首次运行可能触发 omnipath 数据库下载（需要网络）。
    """
    toolkit = SpatialToolkit()
    source_groups = list(visium_adata.obs["cluster"].cat.categories[:2])

    toolkit.receptor_ligand_analysis(
        visium_adata,
        cluster_key="cluster",
        source_groups=source_groups,
        n_perms=10,
    )

    # 验证结果存入 uns
    assert "cluster_ligrec" in visium_adata.uns, (
        f"'cluster_ligrec' not in adata.uns after receptor_ligand_analysis. "
        f"Keys: {list(visium_adata.uns.keys())}"
    )

    # 验证结果是类 dict 结构（squidpy ligrec 返回 MappingType）
    res = visium_adata.uns["cluster_ligrec"]
    assert hasattr(res, "keys") or isinstance(res, dict), (
        f"Expected dict-like result, got {type(res)}"
    )

    print(f"receptor_ligand_analysis OK: result stored in adata.uns['cluster_ligrec']")


# ================================================================== #
# Task 14: compute_ripley TDD
# ================================================================== #


def test_compute_ripley(visium_adata):
    """
    compute_ripley 计算 Ripley's L 统计量并存入 adata.uns。

    验证：函数不报错 + uns 中出现 ripley 相关 key。
    """
    toolkit = SpatialToolkit()
    uns_keys_before = set(visium_adata.uns.keys())

    toolkit.compute_ripley(visium_adata, cluster_key="cluster", mode="L")

    uns_keys_after = set(visium_adata.uns.keys())
    new_keys = uns_keys_after - uns_keys_before

    # squidpy.gr.ripley 存储结果的 key 名取决于版本
    assert any("ripley" in k for k in new_keys), (
        f"No ripley key added to adata.uns after compute_ripley. "
        f"New keys: {new_keys}. All keys: {list(visium_adata.uns.keys())}"
    )

    print(f"compute_ripley OK: new uns keys = {new_keys}")


# ================================================================== #
# Task 15: B 类接口 NotImplementedError 测试
# ================================================================== #


def test_spatial_domain_identify_raises():
    """验证 spatial_domain_identify 抛出 NotImplementedError 且错误信息明确。"""
    toolkit = SpatialToolkit()
    with pytest.raises(NotImplementedError) as exc_info:
        toolkit.spatial_domain_identify(
            adata_st=None, n_domains=10, methods=["DeepST"], config={}
        )
    error_msg = str(exc_info.value)
    assert "spatial_domain_identify" in error_msg or "external conda env" in error_msg, (
        f"Error message missing keyword: {error_msg}"
    )
    assert (
        "DeepST" in error_msg or "stLearn" in error_msg
        or "SEDR" in error_msg or "deepst_env" in error_msg
    ), f"Error message missing method name: {error_msg}"
    print(f"spatial_domain_identify NotImplementedError OK: {error_msg[:80]}...")


def test_stlearn_spatial_trajectory_raises():
    """验证 stlearn_spatial_trajectory 抛出 NotImplementedError 且错误信息明确。"""
    toolkit = SpatialToolkit()
    with pytest.raises(NotImplementedError) as exc_info:
        toolkit.stlearn_spatial_trajectory(adata=None)
    error_msg = str(exc_info.value)
    assert "stlearn" in error_msg.lower() or "external conda env" in error_msg, (
        f"Error message missing keyword: {error_msg}"
    )
    print(f"stlearn_spatial_trajectory NotImplementedError OK: {error_msg[:80]}...")


def test_impute_method_run_raises():
    """验证 impute_method_run 抛出 NotImplementedError 且错误信息明确。"""
    toolkit = SpatialToolkit()
    with pytest.raises(NotImplementedError) as exc_info:
        toolkit.impute_method_run(
            adata_sc=None, adata_st=None, methods=["Tangram"], config={}
        )
    error_msg = str(exc_info.value)
    assert "impute_method_run" in error_msg or "external conda env" in error_msg, (
        f"Error message missing keyword: {error_msg}"
    )
    print(f"impute_method_run NotImplementedError OK: {error_msg[:80]}...")
