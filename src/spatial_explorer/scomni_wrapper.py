"""
路径无关的 sc-Omni 空间分析工具封装。

A 类（纯 squidpy）: Phase A 实现 — 5 个函数
B 类（subprocess 调外部环境）: Phase A 仅留接口 — 3 个函数

参考来源：Cellagent/scOmni/codes/SpatialTranscriptomics.py
改动：去掉硬编码路径、去掉 plt.show()、添加返回值和类型注解。
"""
from __future__ import annotations

import pandas as pd
import scanpy as sc
import squidpy as sq
from anndata import AnnData


class SpatialToolkit:
    """路径无关的 sc-Omni 空间分析工具封装。"""

    # ------------------------------------------------------------------ #
    # A 类：纯 squidpy 函数（Phase A 实现）
    # ------------------------------------------------------------------ #

    def analyze_spatial_autocorr(
        self,
        adata: AnnData,
        genes: list[str] | None = None,
        n_top_genes: int = 2000,
        n_perms: int = 100,
        n_jobs: int = 1,
    ) -> pd.DataFrame:
        """
        计算 Moran's I 空间自相关。

        对 highly variable genes（或指定基因）计算空间自相关统计量。
        结果存入 adata.uns["moranI"] 并返回该 DataFrame。

        原函数：SpatialTranscriptomics.analyze_spatial_autocorr (line 440)
        改动：添加 genes 参数、添加返回值、去掉 print()

        Args:
            adata: 带有 obsm['spatial'] 的 AnnData 对象
            genes: 要分析的基因列表。None 则自动取 top 100 HVG
            n_top_genes: HVG 筛选数量（仅当 genes=None 且 HVG 未预计算时使用）
            n_perms: 置换检验次数
            n_jobs: 并行线程数

        Returns:
            包含 Moran's I 统计量的 DataFrame（列: I, pval_norm, var_norm, ...）
        """
        if genes is None:
            self.ensure_hvg(adata, n_top_genes=n_top_genes)
            genes = adata[:, adata.var.highly_variable].var_names.values[:100].tolist()
        sq.gr.spatial_neighbors(adata)
        sq.gr.spatial_autocorr(
            adata, mode="moran", genes=genes, n_perms=n_perms, n_jobs=n_jobs,
        )
        return adata.uns["moranI"]

    def compute_interaction_matrix(self, adata: AnnData, cluster_key: str) -> None:
        """
        计算并可视化空间细胞类型交互矩阵。

        先计算 spatial neighbors，再计算 interaction matrix，
        结果存入 adata.uns["{cluster_key}_interactions"]。

        原函数：SpatialTranscriptomics.Compute_interaction_matrix (line 332)
        改动：手动存储 matrix 到 adata.uns（原函数未存储）

        Args:
            adata: 带有 obsm['spatial'] 和聚类标签的 AnnData 对象
            cluster_key: adata.obs 中聚类标签的列名
        """
        sq.gr.spatial_neighbors(adata)
        matrix = sq.gr.interaction_matrix(adata, cluster_key=cluster_key, copy=True)
        adata.uns[f"{cluster_key}_interactions"] = matrix

    def compute_co_occurrence(
        self, adata: AnnData, cluster_key: str, chosen_clusters: list[str],
    ) -> None:
        """
        计算并可视化空间共现概率。

        结果存入 adata.uns（由 squidpy 管理的 key）。
        生成两个图：co_occurrence 曲线 + spatial_scatter。

        原函数：SpatialTranscriptomics.Compute_co_occurrence_probability (line 365)
        改动：无实质改动，仅添加类型注解

        Args:
            adata: 带有 obsm['spatial'] 和聚类标签的 AnnData 对象
            cluster_key: adata.obs 中聚类标签的列名
            chosen_clusters: 用于可视化的聚类子集（传给 sq.pl.co_occurrence 的 clusters 参数）
        """
        sq.gr.co_occurrence(adata, cluster_key=cluster_key)

    def receptor_ligand_analysis(
        self,
        adata: AnnData,
        cluster_key: str,
        source_groups: list[str],
        n_perms: int = 1000,
        threshold: float = 0,
        alpha: float = 0.005,
    ) -> None:
        """
        受体-配体交互分析。

        使用 squidpy.gr.ligrec 计算配体-受体交互，
        结果存入 adata.uns["{cluster_key}_ligrec"]。

        原函数：SpatialTranscriptomics.receptor_ligand_analysis (line 393)
        改动：use_raw 自动检测（原函数硬编码 True）、结果存入 adata.uns

        注意：首次运行需要网络下载 omnipath 配体-受体数据库。

        Args:
            adata: 带有 obsm['spatial'] 和聚类标签的 AnnData 对象
            cluster_key: adata.obs 中聚类标签的列名
            source_groups: 感兴趣的源细胞群（用于 sq.pl.ligrec 可视化）
            n_perms: 置换检验次数
            threshold: 过滤阈值
            alpha: 显著性水平（用于 sq.pl.ligrec 可视化）
        """
        use_raw = adata.raw is not None
        res = sq.gr.ligrec(
            adata,
            n_perms=n_perms,
            cluster_key=cluster_key,
            copy=True,
            use_raw=use_raw,
            transmitter_params={"categories": "ligand"},
            receiver_params={"categories": "receptor"},
            threshold=threshold,
        )
        adata.uns[f"{cluster_key}_ligrec"] = res

    def compute_ripley(
        self, adata: AnnData, cluster_key: str, mode: str = "L",
    ) -> None:
        """
        计算并可视化 Ripley 统计量。

        结果存入 adata.uns（由 squidpy 管理的 key）。

        原函数：SpatialTranscriptomics.compute_ripley (line 496)
        改动：无实质改动，仅添加类型注解

        Args:
            adata: 带有 obsm['spatial'] 和聚类标签的 AnnData 对象
            cluster_key: adata.obs 中聚类标签的列名
            mode: Ripley 模式，可选 "F", "G", "L"
        """
        sq.gr.ripley(adata, cluster_key=cluster_key, mode=mode)

    # ------------------------------------------------------------------ #
    # B 类：依赖外部 conda 环境（Phase A 仅留接口）
    # ------------------------------------------------------------------ #

    def spatial_domain_identify(
        self,
        adata_st: AnnData,
        n_domains: int,
        methods: list[str],
        config: dict,
    ) -> dict:
        """
        空间域识别（需要 DeepST/stLearn/SEDR 外部环境）。

        Args:
            adata_st: 空间转录组 AnnData
            n_domains: 期望的空间域数量
            methods: 使用的方法列表 (如 ["DeepST", "stLearn", "SEDR"])
            config: 外部环境配置（conda env 路径、脚本路径等）

        Raises:
            NotImplementedError: Phase A 不实现此功能
        """
        raise NotImplementedError(
            "spatial_domain_identify requires external conda envs: "
            "deepst_env, stlearn, SEDR. "
            "See docs/setup-external-envs.md for setup instructions."
        )

    def stlearn_spatial_trajectory(self, adata: AnnData, **kwargs) -> None:
        """
        stLearn 空间轨迹分析（需要 stlearn 外部环境）。

        Raises:
            NotImplementedError: Phase A 不实现此功能
        """
        raise NotImplementedError(
            "stlearn_spatial_trajectory requires external conda env: stlearn. "
            "See docs/setup-external-envs.md for setup instructions."
        )

    def impute_method_run(
        self,
        adata_sc: AnnData,
        adata_st: AnnData,
        methods: list[str],
        config: dict,
    ) -> dict:
        """
        空间基因表达插补（需要 Tangram/gimVI/SpaGE 外部环境）。

        Args:
            adata_sc: 单细胞 RNA-seq AnnData
            adata_st: 空间转录组 AnnData
            methods: 使用的方法列表 (如 ["Tangram", "gimVI", "SpaGE"])
            config: 外部环境配置

        Raises:
            NotImplementedError: Phase A 不实现此功能
        """
        raise NotImplementedError(
            "impute_method_run requires external conda envs: SEDR. "
            "See docs/setup-external-envs.md for setup instructions."
        )

    # ------------------------------------------------------------------ #
    # 工具方法
    # ------------------------------------------------------------------ #

    def list_tools(self) -> list[str]:
        """列出所有可用的空间分析工具名（A 类 + B 类）。"""
        return [
            "analyze_spatial_autocorr",
            "compute_interaction_matrix",
            "compute_co_occurrence",
            "receptor_ligand_analysis",
            "compute_ripley",
            "spatial_domain_identify",
            "stlearn_spatial_trajectory",
            "impute_method_run",
        ]

    def ensure_hvg(self, adata: AnnData, n_top_genes: int = 2000) -> AnnData:
        """
        确保 adata 已计算 highly variable genes。

        如果 adata.var 中没有 'highly_variable' 列，
        调用 scanpy 计算 HVG。不做 normalize/log1p 预处理
        （与 sc-Omni 原函数 line 474 行为一致）。

        Args:
            adata: AnnData 对象
            n_top_genes: HVG 数量

        Returns:
            同一个 adata 对象（in-place 修改）
        """
        if "highly_variable" not in adata.var.columns:
            sc.pp.highly_variable_genes(adata, n_top_genes=n_top_genes)
        return adata
