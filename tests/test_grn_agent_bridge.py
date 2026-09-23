from __future__ import annotations

import ast
import json

import anndata as ad
import numpy as np
import pandas as pd

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agents.planner_agent import AnalysisStep


def test_grn_direct_override_uses_adapter_bridge_with_selected_order():
    step = AnalysisStep(
        scale_name="Gene Regulatory Network",
        scale_goal="Infer gene regulatory network.",
        skill_name="GRN",
        skill_category="gene_regulatory_network",
        selected_tools=["arboreto_grnboost2", "pyscenic"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_arboreto_grnboost2_adapter" in code
    assert "_GRN_SELECTED_TOOLS = ['arboreto_grnboost2', 'pyscenic_grnboost2']" in code
    assert "GRN_ADAPTER_EVIDENCE" in code
    assert "GRN_ADAPTER_FALLBACK" in code


def test_grn_default_tool_order_keeps_pyscenic_adapter_candidate():
    code = AnalystAgent._direct_grn_template([])

    assert (
        "_GRN_SELECTED_TOOLS = ['arboreto_grnboost2', 'pyscenic_grnboost2', 'celloracle', 'genie3', 'scing', 'scripro', 'dictys', 'scenicplus']"
        in code
    )
    assert "_GRN_KNOWN_TOOLS = {'arboreto_grnboost2', 'pyscenic_grnboost2', 'celloracle', 'genie3', 'scing', 'scripro', 'dictys', 'scenicplus'}" in code


def test_grn_direct_override_can_select_celloracle_route():
    step = AnalysisStep(
        scale_name="Gene Regulatory Network",
        scale_goal="Infer gene regulatory network.",
        skill_name="GRN",
        skill_category="gene_regulatory_network",
        selected_tools=["CellOracle"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "_GRN_SELECTED_TOOLS = ['celloracle']" in code
    assert "run_celloracle_adapter" in code


def test_grn_template_merges_adapter_edges_into_uns(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(12, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run_arboreto_grnboost2_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.9, 0.4],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "grn_result.v1",
                    "tool": "arboreto_grnboost2",
                    "n_obs": 12,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [
                        {"regulator": "TF1", "target": "G1", "importance": 0.9}
                    ],
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(
        grn_adapters,
        "run_arboreto_grnboost2_adapter",
        fake_run_arboreto_grnboost2_adapter,
    )

    code = AnalystAgent._direct_grn_template(["arboreto_grnboost2"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<grn_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["gene_regulatory_network_adapter"]["tool"] == "arboreto_grnboost2"
    assert out.uns["gene_regulatory_network_adapter"]["n_edges"] == 2
    assert out.uns["gene_regulatory_network"]["regulator"] == ["TF1", "TF2"]


def test_grn_template_can_route_to_genie3_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(12, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run_genie3_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF2", "TF1"],
                "target": ["G2", "G1"],
                "importance": [0.8, 0.5],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "grn_result.v1",
                    "tool": "genie3",
                    "n_obs": 12,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF2", "target": "G2", "importance": 0.8}],
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_genie3_adapter", fake_run_genie3_adapter)

    code = AnalystAgent._direct_grn_template(["genie3", "arboreto_grnboost2"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<grn_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["gene_regulatory_network_adapter"]["tool"] == "genie3"
    assert out.uns["gene_regulatory_network_adapter"]["n_edges"] == 2
    assert out.uns["gene_regulatory_network"]["regulator"] == ["TF2", "TF1"]


def test_grn_template_can_route_to_pyscenic_grnboost2_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(12, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run_pyscenic_grnboost2_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF2", "TF1"],
                "target": ["G2", "G1"],
                "importance": [0.85, 0.55],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "grn_result.v1",
                    "tool": "pyscenic_grnboost2",
                    "n_obs": 12,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF2", "target": "G2", "importance": 0.85}],
                    "warnings": ["ctx motif pruning and AUCell regulon scoring were not run"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(
        grn_adapters,
        "run_pyscenic_grnboost2_adapter",
        fake_run_pyscenic_grnboost2_adapter,
    )

    code = AnalystAgent._direct_grn_template(["pyscenic"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<grn_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["gene_regulatory_network_adapter"]["tool"] == "pyscenic_grnboost2"
    assert out.uns["gene_regulatory_network_adapter"]["n_edges"] == 2
    assert out.uns["gene_regulatory_network"]["regulator"] == ["TF2", "TF1"]


def test_grn_template_can_route_to_celloracle_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(12, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    def fake_run_celloracle_adapter(**kwargs):
        captured["base_grn_path"] = kwargs.get("base_grn_path")
        captured["bagging_number"] = kwargs.get("bagging_number")
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.75, 0.25],
                "cluster": ["all", "all"],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "grn_result.v1",
                    "tool": "celloracle",
                    "n_obs": 12,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF1", "target": "G1", "importance": 0.75}],
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_celloracle_adapter", fake_run_celloracle_adapter)
    monkeypatch.setenv("SPATIAL_EXPLORER_CELLORACLE_BAGGING", "3")

    code = AnalystAgent._direct_grn_template(["celloracle"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<grn_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["gene_regulatory_network_adapter"]["tool"] == "celloracle"
    assert out.uns["gene_regulatory_network_adapter"]["n_edges"] == 2
    assert out.uns["gene_regulatory_network"]["regulator"] == ["TF1", "TF2"]
    assert captured["bagging_number"] == 3


def test_grn_template_can_route_to_scing_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(12, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)

    def fake_run_scing_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.65, 0.35],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "grn_result.v1",
                    "tool": "scing",
                    "n_obs": 12,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF1", "target": "G1", "importance": 0.65}],
                    "warnings": ["bounded SCING warning"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_scing_adapter", fake_run_scing_adapter)

    code = AnalystAgent._direct_grn_template(["scing"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<grn_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["gene_regulatory_network_adapter"]["tool"] == "scing"
    assert out.uns["gene_regulatory_network_adapter"]["n_edges"] == 2
    assert out.uns["gene_regulatory_network"]["regulator"] == ["TF1", "TF2"]


def test_grn_template_routes_scripro_to_executable_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).normal(size=(12, 4)).clip(min=0),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    def fake_run_scripro_adapter(**kwargs):
        captured["tool_called"] = "scripro"
        captured["species"] = kwargs["species"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.7, 0.4],
                "scripro_lisa_summary_p_value": [1e-7, 1e-4],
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
                    "n_obs": 12,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF1", "target": "G1", "importance": 0.7}],
                    "warnings": ["bounded SCRIPro RNA/LISA reference stage"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_scripro_adapter", fake_run_scripro_adapter)

    code = AnalystAgent._direct_grn_template(["scripro"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<grn_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert captured["tool_called"] == "scripro"
    # The template leaves species to the adapter, which reads it off the gene names.
    assert captured["species"] == "auto"
    assert out.uns["gene_regulatory_network_adapter"]["tool"] == "scripro"
    assert out.uns["gene_regulatory_network_adapter"]["n_edges"] == 2
    assert out.uns["gene_regulatory_network"]["regulator"] == ["TF1", "TF2"]
    assert "gene_regulatory_network_adapter_blocked" not in out.uns


def test_grn_template_routes_dictys_to_executable_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).poisson(lam=3, size=(12, 4)).astype(float),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    def fake_run_dictys_adapter(**kwargs):
        captured["tool_called"] = "dictys"
        captured["max_cells"] = kwargs["max_cells"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.7, 0.4],
                "dictys_weight": [0.7, -0.4],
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
                    "n_obs": 12,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF1", "target": "G1", "importance": 0.7}],
                    "warnings": ["bounded Dictys network reconstruct stage"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_dictys_adapter", fake_run_dictys_adapter)

    code = AnalystAgent._direct_grn_template(["dictys"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<grn_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert captured["tool_called"] == "dictys"
    assert out.uns["gene_regulatory_network_adapter"]["tool"] == "dictys"
    assert out.uns["gene_regulatory_network_adapter"]["n_edges"] == 2
    assert out.uns["gene_regulatory_network"]["regulator"] == ["TF1", "TF2"]
    assert "gene_regulatory_network_adapter_blocked" not in out.uns


def test_grn_template_routes_scenicplus_to_executable_adapter(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.random.default_rng(13).poisson(lam=3, size=(12, 4)).astype(float),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=["TF1", "TF2", "G1", "G2"]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    def fake_run_scenicplus_adapter(**kwargs):
        captured["tool_called"] = "scenicplus"
        captured["max_cells"] = kwargs["max_cells"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "grn_edges.v1.csv"
        result_path = out_dir / "grn_result.v1.json"
        pd.DataFrame(
            {
                "regulator": ["TF1", "TF2"],
                "target": ["G1", "G2"],
                "importance": [0.7, 0.4],
                "scenicplus_rho": [0.8, -0.3],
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
                    "n_obs": 12,
                    "n_genes_used": 4,
                    "n_tfs_used": 2,
                    "n_edges": 2,
                    "output_csv": str(csv_path),
                    "top_edges": [{"regulator": "TF1", "target": "G1", "importance": 0.7}],
                    "warnings": ["bounded SCENIC+ TF-to-gene stage"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.grn_adapters as grn_adapters

    monkeypatch.setattr(grn_adapters, "run_scenicplus_adapter", fake_run_scenicplus_adapter)

    code = AnalystAgent._direct_grn_template(["scenicplus"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<grn_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert captured["tool_called"] == "scenicplus"
    assert out.uns["gene_regulatory_network_adapter"]["tool"] == "scenicplus"
    assert out.uns["gene_regulatory_network_adapter"]["n_edges"] == 2
    assert out.uns["gene_regulatory_network"]["regulator"] == ["TF1", "TF2"]
    assert "gene_regulatory_network_adapter_blocked" not in out.uns
