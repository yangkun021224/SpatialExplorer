import json
from pathlib import Path

import anndata as ad
import pytest
import numpy as np
import pandas as pd

from spatial_explorer.core5.grn_adapters import (
    DEFAULT_HUMAN_TF_LIST,
    DEFAULT_MOUSE_TF_LIST,
    run_arboreto_grnboost2_adapter,
    run_blocked_grn_adapter,
    run_celloracle_adapter,
    run_dictys_adapter,
    run_genie3_adapter,
    run_pyscenic_grnboost2_adapter,
    run_scing_adapter,
    run_scenicplus_adapter,
    run_scripro_adapter,
    validate_grn_result,
)


def test_run_arboreto_grnboost2_adapter_writes_schema(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    tf_list_path = tmp_path / "tfs.txt"
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(20, 5)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(20)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2", "G3"]),
    )
    adata.write_h5ad(h5ad_path)
    tf_list_path.write_text("TF1\nTF2\n", encoding="utf-8")

    class FakeCluster:
        def __init__(self, *args, **kwargs):
            pass

        def close(self):
            pass

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def compute(self, graph, sync=False):
            return pd.DataFrame(
                {
                    "TF": ["TF1", "TF2"],
                    "target": ["G1", "G2"],
                    "importance": [0.7, 0.3],
                }
            )

        def scatter(self, value, broadcast=False):
            return value

        def ncores(self):
            return {"local": 1}

        def close(self):
            pass

    def fake_create_graph(**kwargs):
        return object(), object()

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "LocalCluster", FakeCluster)
    monkeypatch.setattr(grn_adapters, "Client", FakeClient)
    monkeypatch.setattr(grn_adapters, "create_graph", fake_create_graph)
    result_path = run_arboreto_grnboost2_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_cells=10,
        max_genes=5,
        max_tfs=2,
        tf_list_path=tf_list_path,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "grn_result.v1"
    assert payload["evidence_level"] == "interpretation_contract"
    assert payload["benchmark_scope"] == "bounded_grnboost2_edges_no_motif_or_prior_network_truth"
    assert payload["not_full_paper_leaderboard"] is True
    assert (
        payload["canonical_target_table"]
        == "data/targets/gene_regulatory_network/gene_regulatory_network_target_to_beat.csv"
    )
    assert payload["tool"] == "arboreto_grnboost2"
    assert payload["n_tfs_used"] == 2
    assert payload["n_edges"] == 2

    validation = validate_grn_result(result_path)
    assert validation["schema_version"] == "grn_validation.v1"
    assert validation["evidence_level"] == "interpretation_contract"
    assert validation["not_full_paper_leaderboard"] is True
    assert validation["n_edges"] == 2
    assert validation["n_regulators"] == 2


def test_run_arboreto_grnboost2_adapter_falls_back_to_mouse_tf_list(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(20, 5)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(20)]),
        var=pd.DataFrame(index=["Rara", "Egr1", "G1", "G2", "G3"]),
    )
    adata.write_h5ad(h5ad_path)

    class FakeCluster:
        def __init__(self, *args, **kwargs):
            pass

        def close(self):
            pass

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def compute(self, graph, sync=False):
            return pd.DataFrame(
                {
                    "TF": ["Rara", "Egr1"],
                    "target": ["G1", "G2"],
                    "importance": [0.7, 0.3],
                }
            )

        def scatter(self, value, broadcast=False):
            return value

        def ncores(self):
            return {"local": 1}

        def close(self):
            pass

    def fake_create_graph(**kwargs):
        assert kwargs["tf_names"] == ["Rara", "Egr1"]
        return object(), object()

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "LocalCluster", FakeCluster)
    monkeypatch.setattr(grn_adapters, "Client", FakeClient)
    monkeypatch.setattr(grn_adapters, "create_graph", fake_create_graph)
    result_path = run_arboreto_grnboost2_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_cells=10,
        max_genes=5,
        max_tfs=2,
        tf_list_path=DEFAULT_HUMAN_TF_LIST,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["tf_list_path"] == DEFAULT_MOUSE_TF_LIST.as_posix()
    assert payload["n_tfs_used"] == 2


def test_run_genie3_adapter_writes_schema(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    tf_list_path = tmp_path / "tfs.txt"
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(20, 5)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(20)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2", "G3"]),
    )
    adata.write_h5ad(h5ad_path)
    tf_list_path.write_text("TF1\nTF2\n", encoding="utf-8")

    def fake_run(command, **kwargs):
        raw_csv = command[4]
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.8, 0.2],
            }
        ).to_csv(raw_csv, index=False)

        class Completed:
            returncode = 0
            stdout = "ok"
            stderr = ""

        return Completed()

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters.subprocess, "run", fake_run)
    result_path = run_genie3_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "genie3",
        max_cells=10,
        max_genes=5,
        max_tfs=2,
        max_edges=100,
        n_trees=10,
        tf_list_path=tf_list_path,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "grn_result.v1"
    assert payload["tool"] == "genie3"
    assert payload["evidence_level"] == "interpretation_contract"
    assert payload["benchmark_scope"] == "bounded_genie3_edges_no_motif_or_prior_network_truth"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_tfs_used"] == 2
    assert payload["n_edges"] == 2

    validation = validate_grn_result(result_path)
    assert validation["tool"] == "genie3"
    assert validation["n_edges"] == 2
    assert validation["n_regulators"] == 2


def test_run_genie3_adapter_adds_high_variance_regulator_when_tf_overlap_too_small(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    tf_list_path = tmp_path / "tfs.txt"
    adata = ad.AnnData(
        X=np.array(
            [
                [1.0, 0.0, 1.0, 0.0],
                [2.0, 0.0, 3.0, 1.0],
                [3.0, 0.0, 6.0, 1.0],
                [4.0, 0.0, 10.0, 2.0],
            ]
        ),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(4)]),
        var=pd.DataFrame(index=["TF1", "G_high_var", "G2", "G3"]),
    )
    adata.write_h5ad(h5ad_path)
    tf_list_path.write_text("TF1\nMISSING_TF\n", encoding="utf-8")
    captured = {}

    def fake_run(command, **kwargs):
        tf_csv = Path(command[3])
        raw_csv = command[4]
        captured["tfs"] = [line.strip() for line in tf_csv.read_text(encoding="utf-8").splitlines() if line.strip()]
        pd.DataFrame(
            {
                "regulator": captured["tfs"],
                "target": ["G2", "G3"],
                "importance": [0.8, 0.2],
            }
        ).to_csv(raw_csv, index=False)

        class Completed:
            returncode = 0
            stdout = "ok"
            stderr = ""

        return Completed()

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters.subprocess, "run", fake_run)
    result_path = run_genie3_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "genie3",
        max_cells=0,
        max_genes=4,
        max_tfs=3,
        max_edges=100,
        n_trees=10,
        tf_list_path=tf_list_path,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert len(captured["tfs"]) >= 2
    assert captured["tfs"][0] == "TF1"
    assert payload["n_tfs_used"] == len(captured["tfs"])
    assert payload["tf_fallback_used"] is True
    assert any("fewer than two regulators" in warning for warning in payload["warnings"])


def test_run_pyscenic_grnboost2_adapter_writes_schema(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    tf_list_path = tmp_path / "tfs.txt"
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(20, 5)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(20)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2", "G3"]),
    )
    adata.write_h5ad(h5ad_path)
    tf_list_path.write_text("TF1\nTF2\n", encoding="utf-8")

    class FakeCluster:
        def __init__(self, *args, **kwargs):
            pass

        def close(self):
            pass

    class FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def close(self):
            pass

    def fake_grnboost2(**kwargs):
        return pd.DataFrame(
            {
                "TF": ["TF2", "TF1"],
                "target": ["G2", "G1"],
                "importance": [0.9, 0.4],
            }
        )

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "LocalCluster", FakeCluster)
    monkeypatch.setattr(grn_adapters, "Client", FakeClient)
    monkeypatch.setattr(grn_adapters, "grnboost2", fake_grnboost2)
    result_path = run_pyscenic_grnboost2_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "pyscenic",
        max_cells=10,
        max_genes=5,
        max_tfs=2,
        max_edges=100,
        tf_list_path=tf_list_path,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "grn_result.v1"
    assert payload["tool"] == "pyscenic_grnboost2"
    assert payload["evidence_level"] == "interpretation_contract"
    assert payload["benchmark_scope"] == "bounded_pyscenic_grnboost2_grn_stage_no_ctx_motif_or_aucell"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["resource_audit"]["grn_stage"] == "executed"
    assert payload["resource_audit"]["ctx_prune_stage"] == "not_executed"
    assert payload["resource_audit"]["full_scenic_pipeline_ready"] is False
    assert payload["n_tfs_used"] == 2
    assert payload["n_edges"] == 2

    validation = validate_grn_result(result_path)
    assert validation["tool"] == "pyscenic_grnboost2"
    assert validation["n_edges"] == 2
    assert validation["n_regulators"] == 2


def test_run_celloracle_adapter_writes_schema(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    base_grn_path = tmp_path / "base_grn.parquet"
    raw_counts = np.random.default_rng(13).poisson(lam=2, size=(20, 5)).astype(float)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(20, 5)),
        obs=pd.DataFrame(
            {"celloracle_cluster": ["c1"] * 10 + ["c2"] * 10},
            index=[f"cell{i}" for i in range(20)],
        ),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2", "G3"]),
    )
    adata.layers["raw_count"] = raw_counts
    adata.obsm["X_pca"] = np.random.default_rng(14).normal(size=(20, 2))
    adata.write_h5ad(h5ad_path)
    pd.DataFrame(
        {
            "peak_id": ["p1", "p2"],
            "gene_short_name": ["G1", "G2"],
            "TF1": [1, 0],
            "TF2": [0, 1],
        }
    ).to_parquet(base_grn_path)

    class FakeLinks:
        def __init__(self):
            self.links_dict = {
                "c1": pd.DataFrame(
                    {
                        "source": ["TF1", "TF2"],
                        "target": ["G1", "G2"],
                        "coef_mean": [0.7, -0.2],
                        "p": [0.01, 0.05],
                    }
                )
            }

    class FakeOracle:
        def import_anndata_as_raw_count(self, adata, cluster_column_name=None, embedding_name=None, transform=None):
            self.adata_shape = adata.shape
            self.cluster_column_name = cluster_column_name
            self.embedding_name = embedding_name
            self.transform = transform
            captured["cluster_dtype"] = str(adata.obs[cluster_column_name].dtype)

        def import_TF_data(self, TF_info_matrix=None, TF_info_matrix_path=None, TFdict=None):
            self.tf_info_matrix_path = TF_info_matrix_path

        def perform_PCA(self, n_components=None, div_by_std=False):
            self.n_components = n_components

        def knn_imputation(self, k=None, n_pca_dims=None, n_jobs=8, **kwargs):
            self.k = k
            self.n_pca_dims = n_pca_dims
            self.n_jobs = n_jobs

        def get_links(self, cluster_name_for_GRN_unit=None, alpha=10, bagging_number=20, n_jobs=-1, **kwargs):
            self.cluster_name_for_GRN_unit = cluster_name_for_GRN_unit
            self.alpha = alpha
            self.bagging_number = bagging_number
            return FakeLinks()

    class FakeCellOracleModule:
        __version__ = "0.22.0-test"
        Oracle = FakeOracle

    import spatial_explorer.core5.grn_adapters as grn_adapters

    captured = {}
    monkeypatch.setattr(grn_adapters, "_import_celloracle", lambda: FakeCellOracleModule)
    result_path = run_celloracle_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "celloracle",
        base_grn_path=base_grn_path,
        count_layer="raw_count",
        cluster_column="celloracle_cluster",
        embedding_key="X_pca",
        max_cells=12,
        max_genes=5,
        min_cells_per_cluster=1,
        bagging_number=3,
        alpha=10,
        n_jobs=2,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "grn_result.v1"
    assert payload["tool"] == "celloracle"
    assert payload["evidence_level"] == "interpretation_contract"
    assert payload["benchmark_scope"] == "bounded_celloracle_links_no_perturbation_or_prior_truth"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["base_grn_path"] == base_grn_path.as_posix()
    assert payload["celloracle_version"] == "0.22.0-test"
    assert payload["n_edges"] == 2
    assert payload["n_genes_used"] == 5
    assert payload["n_obs"] == 12
    assert captured["cluster_dtype"] == "category"

    edges = pd.read_csv(payload["output_csv"])
    assert list(edges.columns)[:4] == ["regulator", "target", "importance", "cluster"]
    assert edges["importance"].tolist() == [0.7, 0.2]

    validation = validate_grn_result(result_path)
    assert validation["tool"] == "celloracle"
    assert validation["n_edges"] == 2
    assert validation["n_regulators"] == 2


def test_run_scing_adapter_writes_schema(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.random.default_rng(13).poisson(lam=2, size=(16, 6)).astype(float),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(16)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2", "G3", "G4"]),
    )
    adata.write_h5ad(h5ad_path)

    class FakeBuilder:
        def __init__(self, *, prefix, outdir, **kwargs):
            self.prefix = prefix
            self.outdir = Path(outdir)

        def pipeline(self):
            self.outdir.mkdir(parents=True, exist_ok=True)
            pd.DataFrame(
                {
                    "importance": [0.9, 0.4],
                    "source": ["TF1", "TF2"],
                    "target": ["G1", "G2"],
                }
            ).to_csv(self.outdir / f"{self.prefix}.csv.gz")

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "_import_scing_builder", lambda _: FakeBuilder)
    result_path = run_scing_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "scing",
        max_cells=12,
        max_genes=6,
        max_edges=100,
        scing_source_dir=tmp_path / "fake_scing_src",
        ngenes=4,
        nneighbors=2,
        npcs=2,
        subsample_perc=1.0,
        ncore=1,
        mem_per_core="1GB",
        seed=13,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "grn_result.v1"
    assert payload["tool"] == "scing"
    assert payload["evidence_level"] == "interpretation_contract"
    assert payload["benchmark_scope"] == "bounded_scing_gradient_boosting_edges_no_consensus_or_prior_truth"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_edges"] == 2
    assert payload["n_genes_used"] == 6
    assert payload["resource_audit"]["scing_builder_stage"] == "executed"

    validation = validate_grn_result(result_path)
    assert validation["tool"] == "scing"
    assert validation["n_edges"] == 2
    assert validation["n_regulators"] == 2


def test_run_dictys_adapter_writes_bounded_network_stage_schema(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.random.default_rng(13).poisson(lam=3, size=(12, 4)).astype(float),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run(command, **kwargs):
        weight_path = Path(command[-5])
        meanvar_path = Path(command[-4])
        covfactor_path = Path(command[-3])
        loss_path = Path(command[-2])
        stats_path = Path(command[-1])
        pd.DataFrame(
            {
                "TF1": [0.0, 0.0],
                "TF2": [0.0, 0.0],
                "G1": [0.4, -0.2],
                "G2": [0.1, 0.7],
            },
            index=["TF1", "TF2"],
        ).to_csv(weight_path, sep="\t", compression="gzip")
        pd.DataFrame({"mean": [0.0], "var": [1.0]}, index=["TF1"]).to_csv(
            meanvar_path, sep="\t", compression="gzip"
        )
        pd.DataFrame({"factor1": [0.0]}, index=["TF1"]).to_csv(covfactor_path, sep="\t", compression="gzip")
        pd.DataFrame({"loss": [1.0]}).to_csv(loss_path, sep="\t", compression="gzip")
        pd.DataFrame({"variable": ["x"], "stat": ["mean"], "step": [1], "value": [0.0]}).to_csv(
            stats_path, sep="\t", compression="gzip", index=False
        )

        class Completed:
            returncode = 0
            stdout = "dictys ok"
            stderr = ""

        return Completed()

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters.subprocess, "run", fake_run)

    result_path = run_dictys_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "dictys",
        max_cells=12,
        max_genes=4,
        max_tfs=2,
        max_edges=10,
        nstep=2,
        n_jobs=1,
        seed=13,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "grn_result.v1"
    assert payload["tool"] == "dictys"
    assert payload["evidence_level"] == "interpretation_contract"
    assert payload["benchmark_scope"] == "bounded_dictys_network_reconstruct_stage_no_full_chromatin_pipeline"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_tfs_used"] == 2
    assert payload["n_edges"] == 4
    assert payload["resource_audit"]["dictys_network_reconstruct_stage"] == "executed"
    assert payload["resource_audit"]["chromatin_footprint_stage"] == "not_executed"
    assert "no full Dictys chromatin" in " ".join(payload["warnings"])

    validation = validate_grn_result(result_path)
    assert validation["tool"] == "dictys"
    assert validation["n_edges"] == 4
    assert validation["n_regulators"] == 2


def test_run_dictys_adapter_filters_low_information_genes(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.asarray(
            [
                [0, 1, 2, 5, 0],
                [1, 1, 3, 5, 0],
                [2, 1, 4, 5, 0],
                [3, 1, 5, 5, 0],
                [4, 1, 6, 5, 0],
                [5, 1, 7, 5, 0],
                [6, 1, 8, 5, 0],
                [7, 1, 9, 5, 0],
            ],
            dtype=float,
        ),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(8)]),
        var=pd.DataFrame(index=["TF1", "CONST1", "G1", "CONST2", "ZERO1"]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    def fake_run(command, **kwargs):
        expr_path = Path(command[-7])
        mask_path = Path(command[-6])
        weight_path = Path(command[-5])
        meanvar_path = Path(command[-4])
        covfactor_path = Path(command[-3])
        loss_path = Path(command[-2])
        stats_path = Path(command[-1])
        expression = pd.read_csv(expr_path, sep="\t", index_col=0)
        mask = pd.read_csv(mask_path, sep="\t", index_col=0)
        captured["expression_genes"] = list(expression.index)
        captured["mask_genes"] = list(mask.columns)
        assert "CONST1" not in expression.index
        assert "CONST2" not in expression.index
        assert "ZERO1" not in expression.index
        pd.DataFrame(
            {
                "TF1": [0.0, 0.0],
                "G1": [0.5, 0.0],
            },
            index=["TF1", "G1"],
        ).to_csv(weight_path, sep="\t", compression="gzip")
        pd.DataFrame({"mean": [0.0], "var": [1.0]}, index=["TF1"]).to_csv(
            meanvar_path, sep="\t", compression="gzip"
        )
        pd.DataFrame({"factor1": [0.0]}, index=["TF1"]).to_csv(covfactor_path, sep="\t", compression="gzip")
        pd.DataFrame({"loss": [1.0]}).to_csv(loss_path, sep="\t", compression="gzip")
        pd.DataFrame({"variable": ["x"], "stat": ["mean"], "step": [1], "value": [0.0]}).to_csv(
            stats_path, sep="\t", compression="gzip", index=False
        )

        class Completed:
            returncode = 0
            stdout = "dictys ok"
            stderr = ""

        return Completed()

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters.subprocess, "run", fake_run)

    result_path = run_dictys_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "dictys",
        max_cells=8,
        max_genes=5,
        max_tfs=2,
        max_edges=10,
        nstep=2,
        n_jobs=1,
        seed=13,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert captured["expression_genes"] == ["TF1", "G1"]
    assert captured["mask_genes"] == ["TF1", "G1"]
    assert payload["n_genes_used"] == 2
    assert payload["resource_audit"]["low_information_genes_filtered"] == 3
    assert payload["n_edges"] == 1


def test_run_scripro_adapter_writes_bounded_reference_stage_schema(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    scripro_python = tmp_path / "scripro_env" / "bin" / "python"
    scripro_python.parent.mkdir(parents=True)
    scripro_python.write_text("#!/usr/bin/env python\n", encoding="utf-8")
    scripro_source = tmp_path / "SCRIPro-main"
    scripro_source.mkdir()
    scripro_refs = tmp_path / "SCRIPro_references"
    scripro_refs.mkdir()
    (scripro_refs / "TF_target_RP.h5").write_bytes(b"placeholder")
    (scripro_refs / "mm10_scripro.h5").write_bytes(b"placeholder")
    adata = ad.AnnData(
        X=np.random.default_rng(13).poisson(lam=3, size=(30, 5)).astype(float),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(30)]),
        var=pd.DataFrame(index=["Gata1", "Spi1", "G1", "G2", "G3"]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run(command, **kwargs):
        out_dir = Path(command[3])
        pd.DataFrame(
            {
                "regulator": ["Gata1", "Spi1"],
                "target": ["G1", "G2"],
                "importance": [9.0, 3.0],
                "scripro_lisa_summary_p_value": [1e-9, 1e-3],
                "scripro_sample_id": ["8596", "42015"],
                "scripro_target_rp_score": [8.0, 5.0],
                "target_mean_expression": [2.0, 1.0],
                "species": ["mm10", "mm10"],
            }
        ).to_csv(out_dir / "scripro_edges.raw.csv", index=False)
        pd.DataFrame(
            {
                "sample_id": ["8596", "42015"],
                "factor": ["Gata1", "Spi1"],
                "summary_p_value": [1e-9, 1e-3],
            }
        ).to_csv(out_dir / "scripro_lisa_factor_results.csv", index=False)
        (out_dir / "scripro_query_genes.txt").write_text("Gata1\nSpi1\n", encoding="utf-8")
        (out_dir / "scripro_child_metadata.json").write_text(
            json.dumps(
                {
                    "scripro_module_file": "/tmp/scripro/__init__.py",
                    "species": "mm10",
                    "n_obs": 30,
                    "n_query_genes": 20,
                    "n_lisa_factor_rows": 2,
                    "n_factors_used": 2,
                    "n_edges": 2,
                }
            ),
            encoding="utf-8",
        )

        class Completed:
            returncode = 0
            stdout = "scripro ok"
            stderr = ""

        return Completed()

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters.subprocess, "run", fake_run)

    result_path = run_scripro_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "scripro",
        max_cells=30,
        max_genes=20,
        max_tfs=2,
        max_edges=10,
        species="mm10",
        scripro_python=scripro_python,
        scripro_source_dir=scripro_source,
        scripro_reference_dir=scripro_refs,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "grn_result.v1"
    assert payload["tool"] == "scripro"
    assert payload["evidence_level"] == "interpretation_contract"
    assert payload["benchmark_scope"] == "bounded_scripro_rna_lisa_reference_stage_no_full_metacell_isd_workflow"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["n_tfs_used"] == 2
    assert payload["n_edges"] == 2
    assert payload["resource_audit"]["lisa_reference_stage"] == "executed"
    assert payload["resource_audit"]["full_scripro_metacell_isd_workflow"] == "not_executed"
    assert payload["resource_audit"]["old_200gb_environment_reused"] is False
    assert "no full SCRIPro" in " ".join(payload["warnings"])

    validation = validate_grn_result(result_path)
    assert validation["tool"] == "scripro"
    assert validation["n_edges"] == 2
    assert validation["n_regulators"] == 2


_HEMATO_GENES = ["GATA1", "SPI1", "CD34", "MPO", "ELANE", "KIT", "FLT3", "CEBPA", "RUNX1", "TAL1",
                 "KLF1", "EPOR", "HBB", "ITGA2B", "PF4", "LYZ", "CSF1R", "IRF8", "CD19", "PAX5",
                 "CD3E", "GZMB", "NKG7", "MS4A1", "CD14"]


# The casing heuristic needs >= 20 alphabetic gene names; real matrices carry thousands.
@pytest.mark.parametrize(
    "genes,expected",
    [(_HEMATO_GENES, "hg38"), ([g[0] + g[1:].lower() for g in _HEMATO_GENES], "mm10")],
)
def test_run_scripro_adapter_auto_species_follows_the_gene_names(monkeypatch, tmp_path, genes, expected):
    h5ad_path = tmp_path / "input.h5ad"
    scripro_python = tmp_path / "scripro_env" / "bin" / "python"
    scripro_python.parent.mkdir(parents=True)
    scripro_python.write_text("#!/usr/bin/env python\n", encoding="utf-8")
    scripro_source = tmp_path / "SCRIPro-main"
    scripro_source.mkdir()
    scripro_refs = tmp_path / "SCRIPro_references"
    scripro_refs.mkdir()
    for name in ("TF_target_RP.h5", "mm10_scripro.h5", "hg38_scripro.h5"):
        (scripro_refs / name).write_bytes(b"placeholder")
    ad.AnnData(
        X=np.random.default_rng(13).poisson(lam=3, size=(30, len(genes))).astype(float),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(30)]),
        var=pd.DataFrame(index=genes),
    ).write_h5ad(h5ad_path)
    seen = {}

    def fake_run(command, **kwargs):
        seen["species"] = command[4]

        class Completed:
            returncode = 1
            stdout = ""
            stderr = "stopped by test"

        return Completed()

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters.subprocess, "run", fake_run)
    with pytest.raises(RuntimeError):
        run_scripro_adapter(
            h5ad_path=h5ad_path,
            out_dir=tmp_path / "scripro",
            species="auto",
            scripro_python=scripro_python,
            scripro_source_dir=scripro_source,
            scripro_reference_dir=scripro_refs,
        )
    assert seen["species"] == expected


def test_run_blocked_grn_adapter_writes_scripro_resource_contract(tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(4)]),
        var=pd.DataFrame(index=["TF1", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)

    result_path = run_blocked_grn_adapter(
        tool="scripro",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "scripro",
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "grn_result.v1"
    assert payload["tool"] == "scripro"
    assert payload["evidence_level"] == "agent_route_blocked_contract"
    assert payload["blocked_by_resources"] is True
    assert payload["blocked_by_runtime_dependencies"] is True
    assert payload["blocked_by_benchmark_test_resource"] is False
    assert payload["required_to_execute_tool"] is True
    assert payload["required_resources_are_benchmark_only"] is False
    assert payload["blocker_category"] == "tool_runtime_reference_dependency_missing"
    assert payload["n_edges"] == 0
    assert any(resource["name"] == "hg38_scripro.h5" for resource in payload["required_resources"])
    assert any(resource["name"] == "TF_target_RP.h5" for resource in payload["required_resources"])
    assert "old_200gb_environment_reused" in payload["resource_audit"]


def test_run_scenicplus_adapter_writes_bounded_tf_to_gene_schema(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    tf_list_path = tmp_path / "tfs.txt"
    scenicplus_python = tmp_path / "scenicplus-python"
    resource_dir = tmp_path / "scenicplus_resources"
    input_dir = tmp_path / "scenicplus_inputs"
    rankings = resource_dir / "hg38_screen_v10_clust.regions_vs_motifs.rankings.feather"
    scores = resource_dir / "hg38_screen_v10_clust.regions_vs_motifs.scores.feather"
    matrix = np.asarray(
        [
            [8, 1, 4, 0],
            [7, 1, 5, 1],
            [6, 2, 4, 1],
            [1, 8, 0, 5],
            [1, 7, 1, 6],
            [2, 6, 1, 5],
        ],
        dtype=float,
    )
    adata = ad.AnnData(
        X=matrix,
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(matrix.shape[0])]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)
    tf_list_path.write_text("TF1\nTF2\n", encoding="utf-8")
    rankings.parent.mkdir(parents=True, exist_ok=True)
    rankings.write_text("rankings", encoding="utf-8")
    scores.write_text("scores", encoding="utf-8")
    (input_dir / "human_brain_3k").mkdir(parents=True, exist_ok=True)
    (input_dir / "human_brain_3k" / "filtered_feature_bc_matrix.tar.gz").write_text(
        "multiome", encoding="utf-8"
    )
    scenicplus_python.write_text("# fake python", encoding="utf-8")

    def fake_run(command, **kwargs):
        script = Path(command[1])
        child_out_dir = Path(command[3])
        child_out_dir.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(
            {
                "TF": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.91, 0.73],
                "rho": [0.8, -0.6],
                "regulation": [1, -1],
                "importance_x_abs_rho": [0.728, 0.438],
            }
        ).to_csv(child_out_dir / "scenicplus_tf_to_gene.raw.csv", index=False)
        (child_out_dir / "scenicplus_child_metadata.json").write_text(
            json.dumps(
                {
                    "scenicplus_version": "1.0a2",
                    "scenicplus_module_file": "/fake/scenicplus/__init__.py",
                    "n_obs": 6,
                    "n_genes_available": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "tf_list_path": str(tf_list_path),
                    "used_scenicplus_function": "scenicplus.TF_to_gene.calculate_TFs_to_genes_relationships",
                }
            ),
            encoding="utf-8",
        )
        return type("Completed", (), {"returncode": 0, "stdout": "ok", "stderr": ""})()

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters.subprocess, "run", fake_run)
    result_path = run_scenicplus_adapter(
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_cells=6,
        max_genes=4,
        max_tfs=2,
        max_edges=10,
        tf_list_path=tf_list_path,
        scenicplus_python=scenicplus_python,
        scenicplus_resource_dir=resource_dir,
        scenicplus_input_dir=input_dir,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "grn_result.v1"
    assert payload["tool"] == "scenicplus"
    assert payload["evidence_level"] == "interpretation_contract"
    assert payload["benchmark_scope"] == "bounded_scenicplus_tf_to_gene_stage_no_full_enhancer_cistrome_pipeline"
    assert payload["blocked_by_resources"] is False
    assert payload["claim_level_egrn_ready"] is False
    assert payload["retained_output_kind"] == "bounded_scenicplus_tf_to_gene_proxy"
    assert payload["missing_claim_level_stages"] == [
        "enhancer_to_gene",
        "cistrome_motif_enrichment",
        "dem",
        "motif_pruned_eregulon",
    ]
    assert payload["n_edges"] == 2
    assert payload["n_tfs_used"] == 2
    assert payload["resource_audit"]["scenicplus_tf_to_gene_stage"] == "executed"
    assert payload["resource_audit"]["has_hg38_rankings"] is True
    assert payload["resource_audit"]["has_hg38_scores"] is True
    assert "full SCENIC+ enhancer-to-gene/cistrome/eRegulon pipeline was not run" in " ".join(
        payload["warnings"]
    )
    validation = validate_grn_result(result_path)
    assert validation["tool"] == "scenicplus"
    assert validation["n_edges"] == 2
