from __future__ import annotations

import json

import anndata as ad
import numpy as np
import pandas as pd

from scripts.run_agent_function_grn_contract import TOOL_CHOICES, run_contract


def test_run_agent_function_grn_contract_writes_celloracle_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((8, 4)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(8)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.layers["raw_count"] = np.ones((8, 4))
    adata.write_h5ad(h5ad_path)
    captured = {}

    def fake_run_celloracle_adapter(**kwargs):
        captured["count_layer"] = kwargs.get("count_layer")
        captured["bagging_number"] = kwargs.get("bagging_number")
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.7, 0.2],
                "cluster": ["all", "all"],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "grn_result.v1",
                    "tool": "celloracle",
                    "n_obs": 8,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_clusters_used": 1,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF1", "target": "G1", "importance": 0.7}],
                    "warnings": ["bounded CellOracle warning"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_celloracle_adapter", fake_run_celloracle_adapter)

    contract_path = run_contract(
        tool="celloracle",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=0,
        max_vars=0,
        max_cells=8,
        max_genes=4,
        max_edges=100,
        count_layer="raw_count",
        base_grn_path=None,
        cluster_column=None,
        embedding_key=None,
        max_clusters=1,
        min_cells_per_cluster=1,
        bagging_number=3,
        alpha=10,
        n_pca_dims=20,
        knn_k=10,
        threshold_number=1000,
        n_jobs=1,
        seed=13,
        scing_ngenes=4,
        scing_nneighbors=2,
        scing_npcs=2,
        scing_subsample_perc=1.0,
        scing_source_dir=None,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "gene_regulatory_network"
    assert payload["tool"] == "celloracle"
    assert payload["metrics"]["n_edges"] == 2
    assert payload["metrics"]["n_tfs_used"] == 2
    assert payload["benchmark_claim_ready"] is False
    assert "bounded CellOracle warning" in payload["warnings"]
    assert captured["count_layer"] == "raw_count"
    assert captured["bagging_number"] == 3


def test_run_agent_function_grn_contract_exposes_all_grn_source_tools():
    assert set(TOOL_CHOICES) == {
        "arboreto_grnboost2",
        "genie3",
        "pyscenic_grnboost2",
        "celloracle",
        "scing",
        "scripro",
        "dictys",
        "scenicplus",
    }


def test_run_agent_function_grn_contract_allows_executable_scripro_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((8, 4)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(8)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run_scripro_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.8, 0.3],
                "scripro_lisa_summary_p_value": [1e-8, 1e-3],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "grn_result.v1",
                    "tool": "scripro",
                    "evidence_level": "interpretation_contract",
                    "benchmark_scope": "bounded_scripro_rna_lisa_reference_stage_no_full_metacell_isd_workflow",
                    "not_full_paper_leaderboard": True,
                    "n_obs": 8,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF1", "target": "G1", "importance": 0.8}],
                    "warnings": ["bounded SCRIPro RNA/LISA reference stage"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_scripro_adapter", fake_run_scripro_adapter)

    contract_path = run_contract(
        tool="scripro",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=0,
        max_vars=0,
        max_cells=8,
        max_genes=4,
        max_edges=100,
        count_layer=None,
        base_grn_path=None,
        cluster_column=None,
        embedding_key=None,
        max_clusters=1,
        min_cells_per_cluster=1,
        bagging_number=3,
        alpha=10,
        n_pca_dims=20,
        knn_k=10,
        threshold_number=1000,
        n_jobs=1,
        seed=13,
        scing_ngenes=4,
        scing_nneighbors=2,
        scing_npcs=2,
        scing_subsample_perc=1.0,
        scing_source_dir=None,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "gene_regulatory_network"
    assert payload["tool"] == "scripro"
    assert payload["metrics"]["n_edges"] == 2
    assert payload["metrics"]["n_tfs_used"] == 2
    assert payload["metrics"]["metrics_claim"] == "route_schema_evidence_only"
    assert payload["result_csv"].endswith("grn_edges.v1.csv")


def test_run_agent_function_grn_contract_allows_executable_dictys_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((8, 4)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(8)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run_dictys_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.8, 0.3],
                "dictys_weight": [0.8, -0.3],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "grn_result.v1",
                    "tool": "dictys",
                    "evidence_level": "interpretation_contract",
                    "benchmark_scope": "bounded_dictys_network_reconstruct_stage_no_full_chromatin_pipeline",
                    "not_full_paper_leaderboard": True,
                    "n_obs": 8,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF1", "target": "G1", "importance": 0.8}],
                    "warnings": ["bounded Dictys warning"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_dictys_adapter", fake_run_dictys_adapter)

    contract_path = run_contract(
        tool="dictys",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=0,
        max_vars=0,
        max_cells=8,
        max_genes=4,
        max_edges=100,
        count_layer=None,
        base_grn_path=None,
        cluster_column=None,
        embedding_key=None,
        max_clusters=1,
        min_cells_per_cluster=1,
        bagging_number=3,
        alpha=10,
        n_pca_dims=20,
        knn_k=10,
        threshold_number=1000,
        n_jobs=1,
        seed=13,
        scing_ngenes=4,
        scing_nneighbors=2,
        scing_npcs=2,
        scing_subsample_perc=1.0,
        scing_source_dir=None,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "gene_regulatory_network"
    assert payload["tool"] == "dictys"
    assert payload["metrics"]["n_edges"] == 2
    assert payload["metrics"]["n_tfs_used"] == 2
    assert payload["metrics"]["metrics_claim"] == "route_schema_evidence_only"
    assert "bounded Dictys warning" in payload["warnings"]


def test_run_agent_function_grn_contract_allows_executable_scenicplus_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.ones((8, 4)),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(8)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run_scenicplus_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.8, 0.3],
                "scenicplus_rho": [0.6, -0.2],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "grn_result.v1",
                    "tool": "scenicplus",
                    "evidence_level": "interpretation_contract",
                    "benchmark_scope": "bounded_scenicplus_tf_to_gene_stage_no_full_enhancer_cistrome_pipeline",
                    "not_full_paper_leaderboard": True,
                    "blocked_by_resources": False,
                    "n_obs": 8,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF1", "target": "G1", "importance": 0.8}],
                    "warnings": ["bounded SCENIC+ TF-to-gene stage"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_scenicplus_adapter", fake_run_scenicplus_adapter)

    contract_path = run_contract(
        tool="scenicplus",
        h5ad_path=h5ad_path,
        out_dir=tmp_path / "out",
        max_obs=0,
        max_vars=0,
        max_cells=8,
        max_genes=4,
        max_edges=100,
        count_layer=None,
        base_grn_path=None,
        cluster_column=None,
        embedding_key=None,
        max_clusters=1,
        min_cells_per_cluster=1,
        bagging_number=3,
        alpha=10,
        n_pca_dims=20,
        knn_k=10,
        threshold_number=1000,
        n_jobs=1,
        seed=13,
        scing_ngenes=4,
        scing_nneighbors=2,
        scing_npcs=2,
        scing_subsample_perc=1.0,
        scing_source_dir=None,
    )

    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_function_result_contract.v1"
    assert payload["status"] == "passed"
    assert payload["function"] == "gene_regulatory_network"
    assert payload["tool"] == "scenicplus"
    assert payload["metrics"]["n_edges"] == 2
    assert payload["metrics"]["n_tfs_used"] == 2
    assert payload["metrics"]["metrics_claim"] == "route_schema_evidence_only"
    assert payload["result_csv"].endswith("grn_edges.v1.csv")
    assert "blocked_by_resources" not in payload
