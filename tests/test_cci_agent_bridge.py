from __future__ import annotations

import ast
import json
import subprocess
import sys
import types
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
import pytest

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agents.planner_agent import AnalysisStep
from spatial_explorer.core5.cci_adapters import (
    _cellchat_result_rows,
    _cellphonedb_long_result,
    _cellnest_result_rows_from_attention,
    _gene_feature_columns,
    _native_score_quality_warnings,
    _present_metadata_columns,
    _select_lr_database_for_gene_set,
    _spacci_result_rows,
    run_cellnest_cci_adapter,
    run_cellphonedb_statistical_cci_adapter,
    run_commot_native_cci_adapter,
    run_spacci_cci_adapter,
    run_spatialdm_cci_adapter,
)


def test_cci_lr_database_auto_selects_mouse_when_mouse_genes_match():
    def fake_loader(*, database, species):
        if species == "human":
            return pd.DataFrame(
                {
                    "ligand": ["TGFB1"],
                    "receptor": ["TGFBR1"],
                    "pathway": ["TGFb"],
                    "signaling_type": ["Secreted Signaling"],
                }
            )
        if species == "mouse":
            return pd.DataFrame(
                {
                    "ligand": ["Tgfb1"],
                    "receptor": ["Tgfbr1"],
                    "pathway": ["TGFb"],
                    "signaling_type": ["Secreted Signaling"],
                }
            )
        raise AssertionError(species)

    lr_db, selected_species, counts = _select_lr_database_for_gene_set(
        database="CellChat",
        species="auto",
        gene_set={"Tgfb1", "Tgfbr1"},
        loader=fake_loader,
    )

    assert selected_species == "mouse"
    assert counts == {"human": 0, "mouse": 1}
    assert lr_db["ligand"].tolist() == ["Tgfb1"]


def test_native_score_quality_warnings_mark_zero_score_rows():
    warnings = _native_score_quality_warnings(pd.DataFrame({"score": [0.0, 0.0]}))

    assert any("route/schema evidence only" in warning for warning in warnings)
    assert _native_score_quality_warnings(pd.DataFrame({"score": [0.0, 2.0]})) == []


def test_cci_direct_override_uses_lr_coexpression_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Communication",
        scale_goal="Infer ligand-receptor communication.",
        skill_name="Cell Communication",
        skill_category="cell_communication",
        selected_tools=["commot_lr_coexpression", "cellchat"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_lr_coexpression_cci_adapter" in code
    assert "_CCI_SELECTED_TOOLS = ['commot_lr_coexpression', 'cellchat']" in code
    assert "CCI_ADAPTER_EVIDENCE" in code
    assert "CCI_ADAPTER_FALLBACK" in code
    assert "inter_domain_spatial_contacts" in code


def test_cci_direct_override_can_route_native_commot_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Communication",
        scale_goal="Infer ligand-receptor communication.",
        skill_name="Cell Communication",
        skill_category="cell_communication",
        selected_tools=["commot_native_spatial_communication"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_commot_native_cci_adapter" in code
    assert "_CCI_SELECTED_TOOLS = ['commot_native_spatial_communication']" in code
    assert "SPATIAL_EXPLORER_CCI_NATIVE_SPECIES', 'auto'" in code
    assert "commot_native_spatial_communication" in code
    assert "CCI_ADAPTER_EVIDENCE" in code


def test_cci_direct_override_can_route_spatialdm_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Communication",
        scale_goal="Infer ligand-receptor communication.",
        skill_name="Cell Communication",
        skill_category="cell_communication",
        selected_tools=["spatialdm"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_spatialdm_cci_adapter" in code
    assert "_CCI_SELECTED_TOOLS = ['spatialdm']" in code
    assert "spatialdm_global_zscore" in code
    assert "CCI_ADAPTER_EVIDENCE" in code


def test_cci_direct_override_can_route_cellphonedb_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Communication",
        scale_goal="Infer ligand-receptor communication.",
        skill_name="Cell Communication",
        skill_category="cell_communication",
        selected_tools=["cellphonedb"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_cellphonedb_statistical_cci_adapter" in code
    assert "_CCI_SELECTED_TOOLS = ['cellphonedb']" in code
    assert "cellphonedb_statistical" in code
    assert "CCI_ADAPTER_EVIDENCE" in code


def test_cci_direct_override_can_route_spacci_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Communication",
        scale_goal="Infer ligand-receptor communication.",
        skill_name="Cell Communication",
        skill_category="cell_communication",
        selected_tools=["spacci"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_spacci_cci_adapter" in code
    assert "_CCI_SELECTED_TOOLS = ['spacci']" in code
    assert "cell_communication_adapter_bridge' / 'spacci'" in code
    assert "SPATIAL_EXPLORER_CCI_SPACCI_MAX_CELLS" in code
    assert "spacci_global_pvalue" in code
    assert "CCI_ADAPTER_EVIDENCE" in code


def test_cci_direct_override_can_route_cellchat_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Communication",
        scale_goal="Infer ligand-receptor communication.",
        skill_name="Cell Communication",
        skill_category="cell_communication",
        selected_tools=["cellchat"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_cellchat_cci_adapter" in code
    assert "_CCI_SELECTED_TOOLS = ['cellchat']" in code
    assert "cellchat" in code
    assert "CCI_ADAPTER_EVIDENCE" in code


def test_cci_direct_override_can_route_cellnest_adapter_bridge():
    step = AnalysisStep(
        scale_name="Cell Communication",
        scale_goal="Infer ligand-receptor communication.",
        skill_name="Cell Communication",
        skill_category="cell_communication",
        selected_tools=["cellnest"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_cellnest_cci_adapter" in code
    assert "_CCI_SELECTED_TOOLS = ['cellnest']" in code
    assert "cellnest_bounded_attention" in code
    assert "SPATIAL_EXPLORER_CCI_CELLNEST_NUM_EPOCH" in code
    assert "CCI_ADAPTER_EVIDENCE" in code


def test_cellphonedb_long_result_keeps_cpdb_pvalue_non_claim_ready(tmp_path):
    common = {
        "id_cp_interaction": ["i1"],
        "interacting_pair": ["TGFB1_TGFBR1"],
        "partner_a": ["simple:TGFB1"],
        "partner_b": ["simple:TGFBR1"],
        "gene_a": ["TGFB1"],
        "gene_b": ["TGFBR1"],
        "secreted": [True],
        "receptor_a": [False],
        "receptor_b": [True],
        "annotation_strategy": ["curated"],
        "is_integrin": [False],
        "directionality": ["Ligand-Receptor"],
        "classification": ["TGF-beta signaling"],
        "A|B": [2.0],
    }
    means = tmp_path / "means.txt"
    pvalues = tmp_path / "pvalues.txt"
    scores = tmp_path / "scores.txt"
    pd.DataFrame(common).to_csv(means, sep="\t", index=False)
    pvalue_frame = pd.DataFrame(common)
    pvalue_frame["A|B"] = [0.01]
    pvalue_frame.to_csv(pvalues, sep="\t", index=False)
    score_frame = pd.DataFrame(common)
    score_frame["A|B"] = [99.0]
    score_frame.to_csv(scores, sep="\t", index=False)

    result = _cellphonedb_long_result(
        means_path=means,
        pvalues_path=pvalues,
        scores_path=scores,
        separator="|",
        pvalue_threshold=0.05,
        max_interactions=10,
    )

    assert result.loc[0, "ligand"] == "TGFB1"
    assert result.loc[0, "receptor"] == "TGFBR1"
    assert result.loc[0, "sender_cell_type"] == "A"
    assert result.loc[0, "receiver_cell_type"] == "B"
    assert result.loc[0, "cpdb_pvalue"] == 0.01
    assert "pvalue" not in result.columns
    assert bool(result.loc[0, "significant"]) is True


def test_cellphonedb_long_result_can_expose_generic_pvalue_for_paper_aligned_claim_gate(tmp_path):
    common = {
        "id_cp_interaction": ["i1", "i2"],
        "interacting_pair": ["TGFB1_TGFBR1", "EGF_EGFR"],
        "partner_a": ["simple:TGFB1", "simple:EGF"],
        "partner_b": ["simple:TGFBR1", "simple:EGFR"],
        "gene_a": ["TGFB1", "EGF"],
        "gene_b": ["TGFBR1", "EGFR"],
        "secreted": [True, True],
        "receptor_a": [False, False],
        "receptor_b": [True, True],
        "annotation_strategy": ["curated", "curated"],
        "is_integrin": [False, False],
        "directionality": ["Ligand-Receptor", "Ligand-Receptor"],
        "classification": ["TGF-beta signaling", "MAPK signaling"],
        "A|B": [2.0, 1.0],
    }
    means = tmp_path / "means.txt"
    pvalues = tmp_path / "pvalues.txt"
    scores = tmp_path / "scores.txt"
    pd.DataFrame(common).to_csv(means, sep="\t", index=False)
    pvalue_frame = pd.DataFrame(common)
    pvalue_frame["A|B"] = [0.01, 0.02]
    pvalue_frame.to_csv(pvalues, sep="\t", index=False)
    score_frame = pd.DataFrame(common)
    score_frame["A|B"] = [99.0, 80.0]
    score_frame.to_csv(scores, sep="\t", index=False)

    result = _cellphonedb_long_result(
        means_path=means,
        pvalues_path=pvalues,
        scores_path=scores,
        separator="|",
        pvalue_threshold=0.05,
        max_interactions=0,
        expose_generic_pvalue=True,
    )

    assert len(result) == 2
    assert "cpdb_pvalue" in result.columns
    assert "pvalue" in result.columns
    assert result["pvalue"].tolist() == result["cpdb_pvalue"].tolist()


def test_dlpfc_composition_columns_are_excluded_from_cci_gene_features():
    frame = pd.DataFrame(
        columns=[
            "x",
            "y",
            "cell",
            "cell_type",
            "Excitatory_neurons",
            "Astrocyte",
            "Endothelial_cells",
            "TGFB1",
            "TGFBR1",
            "custom_score",
        ]
    )

    assert _gene_feature_columns(frame, extra_metadata_columns=["custom_score"]) == ["TGFB1", "TGFBR1"]
    assert _present_metadata_columns(frame, extra_metadata_columns=["custom_score"]) == [
        "Astrocyte",
        "Endothelial_cells",
        "Excitatory_neurons",
        "cell",
        "cell_type",
        "custom_score",
        "x",
        "y",
    ]


def test_cellphonedb_adapter_excludes_dlpfc_metadata_columns_from_counts(monkeypatch, tmp_path):
    expr_csv = tmp_path / "dlpfc_expr.csv"
    pd.DataFrame(
        {
            "x": [0.0, 1.0],
            "y": [0.0, 0.0],
            "cell": ["c1", "c2"],
            "cell_type": ["A", "B"],
            "Excitatory_neurons": [0.8, 0.7],
            "Astrocyte": [0.1, 0.2],
            "Endothelial_cells": [0.1, 0.1],
            "custom_score": [5.0, 6.0],
            "TGFB1": [10.0, 2.0],
            "TGFBR1": [3.0, 9.0],
        }
    ).to_csv(expr_csv, index=False)
    cpdb_zip = tmp_path / "cellphonedb.zip"
    cpdb_zip.write_bytes(b"placeholder")
    captured = {}

    from cellphonedb.src.core.methods import cpdb_statistical_analysis_method

    def fake_cpdb_call(*, counts_file_path, meta_file_path, output_path, **kwargs):
        counts = ad.read_h5ad(counts_file_path)
        captured["var_names"] = counts.var_names.astype(str).tolist()
        captured["meta_columns"] = pd.read_csv(meta_file_path, sep="\t").columns.tolist()
        captured["iterations"] = kwargs["iterations"]
        common = {
            "id_cp_interaction": ["i1"],
            "interacting_pair": ["TGFB1_TGFBR1"],
            "partner_a": ["simple:TGFB1"],
            "partner_b": ["simple:TGFBR1"],
            "gene_a": ["TGFB1"],
            "gene_b": ["TGFBR1"],
            "secreted": [True],
            "receptor_a": [False],
            "receptor_b": [True],
            "annotation_strategy": ["curated"],
            "is_integrin": [False],
            "directionality": ["Ligand-Receptor"],
            "classification": ["TGF-beta signaling"],
            "A|B": [2.0],
        }
        output_dir = Path(output_path)
        pd.DataFrame(common).to_csv(output_dir / "statistical_analysis_means_test.txt", sep="\t", index=False)
        pvalues = pd.DataFrame(common)
        pvalues["A|B"] = [0.01]
        pvalues.to_csv(output_dir / "statistical_analysis_pvalues_test.txt", sep="\t", index=False)
        scores = pd.DataFrame(common)
        scores["A|B"] = [99.0]
        scores.to_csv(output_dir / "statistical_analysis_interaction_scores_test.txt", sep="\t", index=False)
        return {}

    monkeypatch.setattr(cpdb_statistical_analysis_method, "call", fake_cpdb_call)

    result_json = run_cellphonedb_statistical_cci_adapter(
        expression_csv=expr_csv,
        out_dir=tmp_path / "out",
        cpdb_file_path=cpdb_zip,
        max_cells=0,
        max_interactions=10,
        iterations=1000,
        metadata_columns=["custom_score"],
    )

    payload = json.loads(result_json.read_text(encoding="utf-8"))
    table = pd.read_csv(payload["output_csv"])
    assert captured["var_names"] == ["TGFB1", "TGFBR1"]
    assert captured["meta_columns"] == ["Cell", "cell_type"]
    assert captured["iterations"] == 1000
    assert payload["n_genes"] == 2
    assert payload["metadata_columns_excluded"] == [
        "Astrocyte",
        "Endothelial_cells",
        "Excitatory_neurons",
        "cell",
        "cell_type",
        "custom_score",
        "x",
        "y",
    ]
    assert table.loc[0, "cpdb_pvalue"] == 0.01
    assert "pvalue" not in table.columns


def test_cellphonedb_adapter_exposes_generic_pvalue_only_when_requested(monkeypatch, tmp_path):
    expr_csv = tmp_path / "dlpfc_expr.csv"
    pd.DataFrame(
        {
            "x": [0.0, 1.0],
            "y": [0.0, 0.0],
            "cell": ["c1", "c2"],
            "cell_type": ["A", "B"],
            "TGFB1": [10.0, 2.0],
            "TGFBR1": [3.0, 9.0],
        }
    ).to_csv(expr_csv, index=False)
    cpdb_zip = tmp_path / "cellphonedb.zip"
    cpdb_zip.write_bytes(b"placeholder")

    from cellphonedb.src.core.methods import cpdb_statistical_analysis_method

    def fake_cpdb_call(*, output_path, **kwargs):
        common = {
            "id_cp_interaction": ["i1"],
            "interacting_pair": ["TGFB1_TGFBR1"],
            "partner_a": ["simple:TGFB1"],
            "partner_b": ["simple:TGFBR1"],
            "gene_a": ["TGFB1"],
            "gene_b": ["TGFBR1"],
            "secreted": [True],
            "receptor_a": [False],
            "receptor_b": [True],
            "annotation_strategy": ["curated"],
            "is_integrin": [False],
            "directionality": ["Ligand-Receptor"],
            "classification": ["TGF-beta signaling"],
            "A|B": [2.0],
        }
        output_dir = Path(output_path)
        pd.DataFrame(common).to_csv(output_dir / "statistical_analysis_means_test.txt", sep="\t", index=False)
        pvalues = pd.DataFrame(common)
        pvalues["A|B"] = [0.01]
        pvalues.to_csv(output_dir / "statistical_analysis_pvalues_test.txt", sep="\t", index=False)
        return {}

    monkeypatch.setattr(cpdb_statistical_analysis_method, "call", fake_cpdb_call)

    result_json = run_cellphonedb_statistical_cci_adapter(
        expression_csv=expr_csv,
        out_dir=tmp_path / "out",
        cpdb_file_path=cpdb_zip,
        max_cells=0,
        max_interactions=0,
        iterations=1000,
        expose_generic_pvalue=True,
    )

    payload = json.loads(result_json.read_text(encoding="utf-8"))
    table = pd.read_csv(payload["output_csv"])
    assert payload["generic_pvalue_exposed"] is True
    assert table["pvalue"].tolist() == table["cpdb_pvalue"].tolist()
    assert any("generic pvalue exposed" in warning for warning in payload["warnings"])


def test_cellchat_result_rows_keeps_method_pvalue_non_claim_ready(tmp_path):
    raw_csv = tmp_path / "cellchat_raw.csv"
    pd.DataFrame(
        {
            "source": ["A"],
            "target": ["B"],
            "ligand": ["TGFB1"],
            "receptor": ["TGFBR1"],
            "prob": [0.25],
            "pval": [0.01],
            "interaction_name": ["TGFB1_TGFBR1"],
            "pathway_name": ["TGF-beta signaling"],
            "annotation": ["Secreted Signaling"],
        }
    ).to_csv(raw_csv, index=False)

    result = _cellchat_result_rows(raw_csv=raw_csv, max_interactions=10, pvalue_threshold=0.05)

    assert result.loc[0, "ligand"] == "TGFB1"
    assert result.loc[0, "receptor"] == "TGFBR1"
    assert result.loc[0, "cellchat_pvalue"] == 0.01
    assert "pvalue" not in result.columns
    assert bool(result.loc[0, "significant"]) is True


def test_cellnest_result_rows_parse_attention_bundle_without_postprocess():
    row_col = [[0, 1], [1, 0]]
    edge_weight = [[0.9, 3.0, 4], [0.7, 2.0, 5]]
    lig_rec = [["TGFB1", "TGFBR1"], ["EGF", "EGFR"]]
    barcode_info = [["c1", 0.0, 0.0, 0], ["c2", 1.0, 0.0, 0]]
    attention_bundle = [
        np.asarray([[0, 1], [1, 0]], dtype=np.int64),
        np.asarray([[0.1], [0.8]], dtype=float),
        np.asarray([[0.2], [0.9]], dtype=float),
        np.asarray([[0.3], [0.7]], dtype=float),
        np.asarray([[0.4], [0.95]], dtype=float),
    ]

    result = _cellnest_result_rows_from_attention(
        row_col=row_col,
        edge_weight=edge_weight,
        lig_rec=lig_rec,
        barcode_info=barcode_info,
        attention_bundle=attention_bundle,
        max_interactions=0,
    )

    assert result["ligand"].tolist() == ["EGF", "TGFB1"]
    assert result["receptor"].tolist() == ["EGFR", "TGFBR1"]
    assert result["from_cell"].tolist() == ["c2", "c1"]
    assert result["to_cell"].tolist() == ["c1", "c2"]
    assert result["score"].tolist() == [0.95, 0.4]
    assert result.loc[0, "cellnest_spatial_weight"] == 0.7
    assert result.loc[0, "cellnest_lr_expression_score"] == 2.0
    assert result.loc[0, "method_output_level"] == "cellnest_bounded_attention"


def test_spacci_result_rows_exposes_generic_pvalue_for_claim_gate():
    raw = pd.DataFrame(
        {
            "Cell_type_Ligand": ["Astrocyte", "Excitatory_neurons", "Astrocyte"],
            "Cell_type_Receptor": ["Excitatory_neurons", "Astrocyte", "Astrocyte"],
            "interaction_name": ["GABA_GABBR1", "EFNA1_EPHA4", "TGFB1_TGFBR1"],
            "pathway_name": ["Signaling by GABA", "Signaling by Ephrin", "TGF-beta signaling"],
            "ligand": ["GABA", "EFNA1", "TGFB1"],
            "receptor": ["GABBR1", "EPHA4", "TGFBR1"],
            "strength": [4.0, 3.0, 2.0],
            "PValue": [0.001, 0.02, 0.2],
            "adjusted.PValue": [0.003, 0.04, 0.3],
        }
    )

    result = _spacci_result_rows(
        raw,
        max_interactions=0,
        pvalue_threshold=0.05,
        expose_generic_pvalue=True,
    )

    assert len(result) == 3
    assert result.loc[0, "ligand"] == "GABA"
    assert result.loc[0, "receptor"] == "GABBR1"
    assert result.loc[0, "sender_cell_type"] == "Astrocyte"
    assert result.loc[0, "receiver_cell_type"] == "Excitatory_neurons"
    assert result.loc[0, "pathway"] == "Signaling by GABA"
    assert result.loc[0, "spacci_pvalue"] == 0.001
    assert result.loc[0, "spacci_adjusted_pvalue"] == 0.003
    assert result.loc[0, "pvalue"] == 0.001
    assert bool(result.loc[0, "significant"]) is True
    assert bool(result.loc[2, "significant"]) is False
    assert result["score"].tolist() == [4.0, 3.0, 2.0]


def test_spacci_result_rows_parses_cellphonedb_interaction_name_when_genes_missing():
    raw = pd.DataFrame(
        {
            "Cell_type_Ligand": ["Inhibitory_neuron"],
            "Cell_type_Receptor": ["Excitatory_neurons"],
            "interaction_name": ["L1CAM-EZR+L1CAM"],
            "pathway_name": ["Adhesion by L1CAM"],
            "partner_a": ["P32004"],
            "partner_b": ["pL1:Ezrin"],
            "strength": [0.006],
            "PValue": [0.004],
            "adjusted.PValue": [0.004],
        }
    )

    result = _spacci_result_rows(
        raw,
        max_interactions=0,
        pvalue_threshold=0.05,
        expose_generic_pvalue=True,
    )

    assert result.loc[0, "ligand"] == "L1CAM"
    assert result.loc[0, "receptor"] == "EZR+L1CAM"
    assert result.loc[0, "pathway"] == "Adhesion by L1CAM"
    assert result.loc[0, "spacci_partner_a"] == "P32004"
    assert result.loc[0, "spacci_partner_b"] == "pL1:Ezrin"
    assert result.loc[0, "pvalue"] == 0.004


def test_spacci_result_rows_parses_cellinker_symbol_columns():
    raw = pd.DataFrame(
        {
            "Cell_type_Ligand": ["Cavity", "Mesenchyme"],
            "Cell_type_Receptor": ["Choroid plexus", "Blood vessel"],
            "interaction_name": ["Sema3c_Plxnd1", "Angptl4_Cdh5"],
            "pathway_name": ["SEMA3", "ANGPTL"],
            "Ligand_symbol": ["Sema3c", "Angptl4"],
            "Receptor_symbol": ["Plxnd1", "Cdh5"],
            "strength": [0.004, 0.003],
            "PValue": [0.032, 0.11],
            "adjusted.PValue": [0.032, 0.11],
        }
    )

    result = _spacci_result_rows(
        raw,
        max_interactions=0,
        pvalue_threshold=0.05,
        expose_generic_pvalue=True,
    )

    assert len(result) == 2
    assert result["ligand"].tolist() == ["Sema3c", "Angptl4"]
    assert result["receptor"].tolist() == ["Plxnd1", "Cdh5"]
    assert result.loc[0, "pathway"] == "SEMA3"
    assert bool(result.loc[0, "significant"]) is True


def test_run_spacci_cci_adapter_writes_global_pvalue_contract(monkeypatch, tmp_path):
    expr_csv = tmp_path / "dlpfc_expr.csv"
    pd.DataFrame(
        {
            "x": [0.0, 1.0, 2.0],
            "y": [0.0, 0.0, 0.0],
            "cell": ["c1", "c2", "c3"],
            "cell_type": ["A", "B", "A"],
            "Astrocyte": [0.8, 0.1, 0.7],
            "Excitatory_neurons": [0.2, 0.9, 0.3],
            "GABA": [5.0, 1.0, 4.0],
            "GABBR1": [2.0, 5.0, 2.0],
        }
    ).to_csv(expr_csv, index=False)
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        captured["timeout"] = kwargs.get("timeout")
        raw_csv = Path(command[5])
        raw_csv.parent.mkdir(parents=True, exist_ok=True)
        pd.DataFrame(
            {
                "Cell_type_Ligand": ["Astrocyte"],
                "Cell_type_Receptor": ["Excitatory_neurons"],
                "interaction_name": ["GABA_GABBR1"],
                "pathway_name": ["Signaling by GABA"],
                "ligand": ["GABA"],
                "receptor": ["GABBR1"],
                "strength": [4.0],
                "PValue": [0.01],
                "adjusted.PValue": [0.02],
            }
        ).to_csv(raw_csv, index=False)
        return types.SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    result_json = run_spacci_cci_adapter(
        expression_csv=expr_csv,
        out_dir=tmp_path / "out",
        max_cells=0,
        max_interactions=0,
        pvalue=0.05,
        database="CellPhoneDB",
        percentage=0,
        expose_generic_pvalue=True,
        timeout_seconds=1234,
    )

    payload = json.loads(result_json.read_text(encoding="utf-8"))
    table = pd.read_csv(payload["output_csv"])
    assert captured["command"][0] == "Rscript"
    assert captured["timeout"] == 1234
    assert payload["schema_version"] == "cell_communication_result.v1"
    assert payload["tool"] == "spacci_global_pvalue"
    assert payload["database"] == "CellPhoneDB"
    assert payload["timeout_seconds"] == 1234
    assert payload["n_cells"] == 3
    assert payload["n_cell_types"] == 2
    assert payload["n_genes"] == 2
    assert payload["generic_pvalue_exposed"] is True
    assert payload["n_candidate_interactions"] == 1
    assert payload["n_significant_rows"] == 1
    assert table.loc[0, "pathway"] == "Signaling by GABA"
    assert table.loc[0, "pvalue"] == 0.01
    assert any("bounded SpaCCI global" in warning for warning in payload["warnings"])


def test_run_spacci_cci_adapter_persists_timeout_logs(monkeypatch, tmp_path):
    expr_csv = tmp_path / "dlpfc_expr.csv"
    pd.DataFrame(
        {
            "x": [0.0, 1.0, 2.0],
            "y": [0.0, 0.0, 0.0],
            "cell": ["c1", "c2", "c3"],
            "cell_type": ["A", "B", "A"],
            "GABA": [5.0, 1.0, 4.0],
            "GABBR1": [2.0, 5.0, 2.0],
        }
    ).to_csv(expr_csv, index=False)

    def fake_run(command, **kwargs):
        raise subprocess.TimeoutExpired(
            cmd=command,
            timeout=kwargs.get("timeout"),
            output="partial stdout",
            stderr="partial stderr",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    out_dir = tmp_path / "out"
    with pytest.raises(subprocess.TimeoutExpired):
        run_spacci_cci_adapter(
            expression_csv=expr_csv,
            out_dir=out_dir,
            max_cells=0,
            max_interactions=0,
            timeout_seconds=123,
        )

    assert (out_dir / "spacci_stdout.log").read_text(encoding="utf-8") == "partial stdout"
    assert (out_dir / "spacci_stderr.log").read_text(encoding="utf-8") == "partial stderr"


def test_run_spatialdm_cci_adapter_writes_bounded_contract(monkeypatch, tmp_path):
    expr_csv = tmp_path / "expr.csv"
    pd.DataFrame(
        {
            "x": [0.0, 1.0, 2.0, 3.0],
            "y": [0.0, 0.0, 0.0, 0.0],
            "cell": ["c1", "c2", "c3", "c4"],
            "TGFB1": [5.0, 4.0, 3.0, 2.0],
            "TGFBR1": [3.0, 3.0, 2.0, 1.0],
            "EGF": [1.0, 1.0, 1.0, 1.0],
            "EGFR": [2.0, 2.0, 2.0, 2.0],
        }
    ).to_csv(expr_csv, index=False)

    def fake_weight_matrix(adata, **kwargs):
        adata.obsp["weight"] = np.eye(adata.n_obs)
        adata.obsp["nearest_neighbors"] = np.eye(adata.n_obs)

    def fake_extract_lr(adata, **kwargs):
        index = pd.Index(["TGFB1_TGFBR1", "EGF_EGFR"])
        adata.uns["ligand"] = pd.DataFrame({"Ligand0": ["TGFB1", "EGF"]}, index=index)
        adata.uns["receptor"] = pd.DataFrame({"Receptor0": ["TGFBR1", "EGFR"]}, index=index)
        adata.uns["geneInter"] = pd.DataFrame(
            {
                "interaction_name": ["TGFB1_TGFBR1", "EGF_EGFR"],
                "interaction_name_2": ["TGFB1 - TGFBR1", "EGF - EGFR"],
                "pathway_name": ["TGFb", "EGF"],
                "annotation": ["Secreted Signaling", "Secreted Signaling"],
            },
            index=index,
        )
        adata.uns["num_pairs"] = 2

    def fake_spatialdm_global(adata, *, specified_ind, **kwargs):
        ligand = adata.uns["ligand"].loc[specified_ind]
        receptor = adata.uns["receptor"].loc[specified_ind]
        result = pd.concat([ligand, receptor], axis=1)
        result["z_pval"] = [0.01, 0.2][: len(result)]
        result["z"] = [3.0, 1.0][: len(result)]
        adata.uns["global_res"] = result

    fake_spatialdm = types.SimpleNamespace(
        weight_matrix=fake_weight_matrix,
        extract_lr=fake_extract_lr,
        spatialdm_global=fake_spatialdm_global,
    )
    monkeypatch.setitem(sys.modules, "spatialdm", fake_spatialdm)

    result = run_spatialdm_cci_adapter(
        expression_csv=expr_csv,
        out_dir=tmp_path / "out",
        max_cells=4,
        max_lr_pairs=2,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    table = pd.read_csv(payload["output_csv"])
    assert payload["schema_version"] == "cell_communication_result.v1"
    assert payload["tool"] == "spatialdm_global_zscore"
    assert payload["n_candidate_interactions"] == 2
    assert {"ligand", "receptor", "pathway", "score", "z", "z_pval"}.issubset(table.columns)
    assert "pvalue" not in table.columns
    assert any("not exposed as generic pvalue" in warning for warning in payload["warnings"])


def test_run_spatialdm_cci_adapter_treats_zero_max_lr_pairs_as_uncapped(monkeypatch, tmp_path):
    expr_csv = tmp_path / "expr.csv"
    pd.DataFrame(
        {
            "x": [0.0, 1.0, 2.0, 3.0],
            "y": [0.0, 0.0, 0.0, 0.0],
            "cell": ["c1", "c2", "c3", "c4"],
            "Tgfb1": [5.0, 4.0, 3.0, 2.0],
            "Tgfbr1": [3.0, 3.0, 2.0, 1.0],
        }
    ).to_csv(expr_csv, index=False)

    def fake_weight_matrix(adata, **kwargs):
        adata.obsp["weight"] = np.eye(adata.n_obs)
        adata.obsp["nearest_neighbors"] = np.eye(adata.n_obs)

    def fake_extract_lr(adata, **kwargs):
        index = pd.Index(["Tgfb1_Tgfbr1"])
        adata.uns["ligand"] = pd.DataFrame({"Ligand0": ["Tgfb1"]}, index=index)
        adata.uns["receptor"] = pd.DataFrame({"Receptor0": ["Tgfbr1"]}, index=index)
        adata.uns["geneInter"] = pd.DataFrame(
            {
                "interaction_name": ["Tgfb1_Tgfbr1"],
                "interaction_name_2": ["Tgfb1 - Tgfbr1"],
                "pathway_name": ["TGFb"],
                "annotation": ["Secreted Signaling"],
            },
            index=index,
        )
        adata.uns["num_pairs"] = 1

    def fake_spatialdm_global(adata, *, specified_ind, **kwargs):
        assert list(specified_ind) == ["Tgfb1_Tgfbr1"]
        result = pd.concat(
            [
                adata.uns["ligand"].loc[specified_ind],
                adata.uns["receptor"].loc[specified_ind],
            ],
            axis=1,
        )
        result["z_pval"] = [0.01]
        result["z"] = [3.0]
        adata.uns["global_res"] = result

    fake_spatialdm = types.SimpleNamespace(
        weight_matrix=fake_weight_matrix,
        extract_lr=fake_extract_lr,
        spatialdm_global=fake_spatialdm_global,
    )
    monkeypatch.setitem(sys.modules, "spatialdm", fake_spatialdm)

    result = run_spatialdm_cci_adapter(
        expression_csv=expr_csv,
        out_dir=tmp_path / "out",
        max_cells=0,
        max_lr_pairs=0,
        species="mouse",
        expose_generic_pvalue=True,
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    table = pd.read_csv(payload["output_csv"])
    assert payload["n_candidate_interactions"] == 1
    assert table.loc[0, "ligand"] == "Tgfb1"
    assert table.loc[0, "pvalue"] == 0.01


def test_run_commot_native_cci_adapter_treats_zero_max_lr_pairs_as_uncapped(monkeypatch, tmp_path):
    expr_csv = tmp_path / "expr.csv"
    pd.DataFrame(
        {
            "x": [0.0, 1.0, 2.0, 3.0],
            "y": [0.0, 0.0, 0.0, 0.0],
            "cell": ["c1", "c2", "c3", "c4"],
            "Tgfb1": [5.0, 4.0, 3.0, 2.0],
            "Tgfbr1": [3.0, 3.0, 2.0, 1.0],
        }
    ).to_csv(expr_csv, index=False)

    def fake_lr_database(*, database, species):
        return pd.DataFrame(
            {
                "ligand": ["Tgfb1"],
                "receptor": ["Tgfbr1"],
                "pathway": ["TGFb"],
                "signaling_type": ["Secreted Signaling"],
            }
        )

    def fake_spatial_communication(adata, *, df_ligrec, database_name, **kwargs):
        assert len(df_ligrec) == 1
        adata.obsm[f"commot-{database_name}-sum-sender"] = pd.DataFrame(
            {"s-Tgfb1-Tgfbr1": [1.0] * adata.n_obs},
            index=adata.obs_names,
        )
        adata.obsm[f"commot-{database_name}-sum-receiver"] = pd.DataFrame(
            {"r-Tgfb1-Tgfbr1": [2.0] * adata.n_obs},
            index=adata.obs_names,
        )

    fake_commot = types.SimpleNamespace(
        pp=types.SimpleNamespace(ligand_receptor_database=fake_lr_database),
        tl=types.SimpleNamespace(spatial_communication=fake_spatial_communication),
    )
    monkeypatch.setitem(sys.modules, "commot", fake_commot)

    result = run_commot_native_cci_adapter(
        expression_csv=expr_csv,
        out_dir=tmp_path / "out",
        max_cells=0,
        max_lr_pairs=0,
        species="mouse",
    )

    payload = json.loads(result.read_text(encoding="utf-8"))
    table = pd.read_csv(payload["output_csv"])
    assert payload["n_candidate_interactions"] == 1
    assert table.loc[0, "ligand"] == "Tgfb1"
    assert table.loc[0, "score"] == 12.0


def test_run_cellnest_cci_adapter_writes_bounded_attention_contract(monkeypatch, tmp_path):
    expr_csv = tmp_path / "expr.csv"
    pd.DataFrame(
        {
            "x": [0.0, 1.0, 2.0],
            "y": [0.0, 0.0, 0.0],
            "cell": ["c1", "c2", "c3"],
            "TGFB1": [5.0, 4.0, 0.0],
            "TGFBR1": [3.0, 2.0, 4.0],
            "EGF": [1.0, 0.0, 2.0],
            "EGFR": [0.0, 2.0, 1.0],
        }
    ).to_csv(expr_csv, index=False)
    captured = {"commands": []}

    def fake_run(command, **kwargs):
        captured["commands"].append(command)
        if any(str(part).endswith("data_preprocess_CellNEST.py") for part in command):
            data_name = command[command.index("--data_name") + 1]
            data_to = Path(command[command.index("--data_to") + 1])
            metadata_to = Path(command[command.index("--metadata_to") + 1])
            data_to.mkdir(parents=True, exist_ok=True)
            metadata_to.mkdir(parents=True, exist_ok=True)
            import gzip
            import pickle

            row_col = [[0, 1], [1, 2]]
            edge_weight = [[0.9, 3.0, 0], [0.7, 2.0, 1]]
            lig_rec = [["TGFB1", "TGFBR1"], ["EGF", "EGFR"]]
            with gzip.open(data_to / f"{data_name}_adjacency_records", "wb") as fp:
                pickle.dump([row_col, edge_weight, lig_rec, 3], fp)
            with gzip.open(metadata_to / f"{data_name}_barcode_info", "wb") as fp:
                pickle.dump([["c1", 0.0, 0.0, 0], ["c2", 1.0, 0.0, 0], ["c3", 2.0, 0.0, 0]], fp)
        if any(str(part).endswith("run_CellNEST.py") for part in command):
            data_name = command[command.index("--data_name") + 1]
            model_name = command[command.index("--model_name") + 1]
            run_id = command[command.index("--run_id") + 1]
            embedding = Path(command[command.index("--embedding_path") + 1]) / data_name
            embedding.mkdir(parents=True, exist_ok=True)
            import gzip
            import pickle

            bundle = [
                np.asarray([[0, 1], [1, 2]], dtype=np.int64),
                np.asarray([[0.2], [0.7]], dtype=float),
                np.asarray([[0.3], [0.8]], dtype=float),
                np.asarray([[0.4], [0.9]], dtype=float),
                np.asarray([[0.5], [0.95]], dtype=float),
            ]
            with gzip.open(embedding / f"{model_name}_r{run_id}_attention", "wb") as fp:
                pickle.dump(bundle, fp)
        return types.SimpleNamespace(returncode=0, stdout="ok", stderr="")

    monkeypatch.setattr(subprocess, "run", fake_run)

    result_json = run_cellnest_cci_adapter(
        expression_csv=expr_csv,
        out_dir=tmp_path / "out",
        max_cells=3,
        max_genes=4,
        max_interactions=0,
        num_epoch=1,
        hidden=8,
        k=2,
        seed=13,
        timeout_seconds=123,
    )

    payload = json.loads(result_json.read_text(encoding="utf-8"))
    table = pd.read_csv(payload["output_csv"])
    assert captured["commands"][0][1].endswith("data_preprocess_CellNEST.py")
    assert captured["commands"][1][1].endswith("run_CellNEST.py")
    assert "--num_epoch" in captured["commands"][1]
    assert payload["schema_version"] == "cell_communication_result.v1"
    assert payload["tool"] == "cellnest"
    assert payload["num_epoch"] == 1
    assert payload["hidden"] == 8
    assert payload["n_cells"] == 3
    assert payload["n_genes"] == 4
    assert payload["n_raw_edges"] == 2
    assert payload["n_candidate_interactions"] == 2
    assert table.loc[0, "ligand"] == "EGF"
    assert table.loc[0, "score"] == 0.95
    assert table.loc[0, "method_output_level"] == "cellnest_bounded_attention"
    assert any("bounded CellNEST" in warning for warning in payload["warnings"])


def test_cci_template_merges_adapter_interactions_into_uns(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame({"graphst_domains": ["0", "0", "1", "1", "2", "2"]}, index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
        obsm={"spatial": np.column_stack([np.arange(6), np.arange(6)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("gene,spot0,spot1\nTGFB1,1,2\nTGFBR1,3,4\n", encoding="utf-8")

    def fake_run_lr_coexpression_cci_adapter(**kwargs):
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "cci_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "coexpression_score": [2.5],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "commot_import_plus_lr_coexpression_smoke",
                    "n_genes": 2,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_lr_coexpression_cci_adapter",
        fake_run_lr_coexpression_cci_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", str(expr_csv))

    code = AnalystAgent._direct_cell_communication_template("graphst_domains", ["commot_lr_coexpression"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<cci_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["cell_communication_adapter"]["tool"] == "commot_import_plus_lr_coexpression_smoke"
    assert out.uns["cell_communication_adapter"]["n_candidate_interactions"] == 1
    assert out.uns["cell_communication"]["ligand"] == ["TGFB1"]


def test_cci_template_adapter_failure_fallback_can_compute_leiden_groupby(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.asarray(
            [
                [5.0, 1.0, 0.0],
                [4.0, 1.0, 0.0],
                [0.0, 4.0, 1.0],
                [0.0, 5.0, 1.0],
                [1.0, 0.0, 4.0],
                [1.0, 0.0, 5.0],
            ]
        ),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=["TGFB1", "TGFBR1", "EGF"]),
        obsm={"spatial": np.column_stack([np.arange(6), np.zeros(6)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,TGFB1,TGFBR1\n0,0,c1,1,2\n1,0,c2,3,4\n", encoding="utf-8")

    def fake_run_cellphonedb_statistical_cci_adapter(**kwargs):
        raise KeyError("significant_means")

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_cellphonedb_statistical_cci_adapter",
        fake_run_cellphonedb_statistical_cci_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", str(expr_csv))
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_TOOL", "cellphonedb")

    code = AnalystAgent._direct_cell_communication_template(None, ["cellphonedb"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<cci_cellphonedb_fallback_template>", "exec"), ns)

    out = ns["adata"]
    assert "leiden_for_de" in out.obs.columns
    assert "inter_domain_communication" in out.uns
    assert (
        tmp_path
        / "csv"
        / "inter_domain_spatial_contacts.csv"
    ).exists()


def test_cci_template_derives_expression_csv_from_current_adata(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.arange(24, dtype=float).reshape(6, 4),
        obs=pd.DataFrame({"graphst_domains": ["0", "0", "1", "1", "2", "2"]}, index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=["TGFB1", "TGFBR1", "G3", "G4"]),
        obsm={"spatial": np.column_stack([np.arange(6), np.arange(6) + 10])},
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    def fake_run_lr_coexpression_cci_adapter(**kwargs):
        expression_csv = kwargs["expression_csv"]
        captured["expression_csv"] = expression_csv
        derived = pd.read_csv(expression_csv)
        assert {"x", "y", "cell", "TGFB1", "TGFBR1"}.issubset(derived.columns)
        assert derived.loc[0, "cell"] == "spot0"
        assert derived.loc[0, "x"] == 0
        assert derived.loc[0, "y"] == 10
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "cci_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "coexpression_score": [3.5],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "commot_import_plus_lr_coexpression_smoke",
                    "n_genes": 4,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": [],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_lr_coexpression_cci_adapter",
        fake_run_lr_coexpression_cci_adapter,
    )
    monkeypatch.delenv("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", raising=False)
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_DERIVE_MAX_CELLS", "4")
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_DERIVE_MAX_GENES", "3")

    code = AnalystAgent._direct_cell_communication_template("graphst_domains", ["commot_lr_coexpression"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<cci_bridge_template>", "exec"), ns)

    assert captured["expression_csv"].name == "current_adata_expression.v1.csv"
    assert ns["adata"].uns["cell_communication_adapter"]["tool"] == "commot_import_plus_lr_coexpression_smoke"


def test_cci_template_merges_native_commot_adapter_interactions_into_uns(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame({"graphst_domains": ["0", "0", "1", "1", "2", "2"]}, index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
        obsm={"spatial": np.column_stack([np.arange(6), np.arange(6)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("gene,spot0,spot1\nTGFB1,1,2\nTGFBR1,3,4\n", encoding="utf-8")
    captured = {}

    def fake_run_commot_native_cci_adapter(**kwargs):
        captured["species"] = kwargs["species"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "commot_native_lr_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "pathway": ["TGFb"],
                "score": [4.5],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "commot_native_spatial_communication",
                    "n_genes": 2,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": ["bounded native test"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_commot_native_cci_adapter",
        fake_run_commot_native_cci_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", str(expr_csv))
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_TOOL", "commot_native")

    code = AnalystAgent._direct_cell_communication_template("graphst_domains", ["commot_native_spatial_communication"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<cci_native_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["cell_communication_adapter"]["tool"] == "commot_native_spatial_communication"
    assert out.uns["cell_communication_adapter"]["n_candidate_interactions"] == 1
    assert out.uns["cell_communication"]["score"] == [4.5]
    assert captured["species"] == "auto"


def test_cci_template_merges_spatialdm_adapter_interactions_into_uns(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame({"graphst_domains": ["0", "0", "1", "1", "2", "2"]}, index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
        obsm={"spatial": np.column_stack([np.arange(6), np.arange(6)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,TGFB1,TGFBR1\n0,0,c1,1,2\n1,0,c2,3,4\n", encoding="utf-8")
    captured = {}

    def fake_run_spatialdm_cci_adapter(**kwargs):
        captured["species"] = kwargs["species"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "spatialdm_global_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "pathway": ["TGFb"],
                "score": [6.5],
                "z_pval": [0.01],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "spatialdm_global_zscore",
                    "n_genes": 2,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": ["bounded spatialdm test"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_spatialdm_cci_adapter",
        fake_run_spatialdm_cci_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", str(expr_csv))
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_TOOL", "spatialdm")

    code = AnalystAgent._direct_cell_communication_template("graphst_domains", ["spatialdm"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<cci_spatialdm_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["cell_communication_adapter"]["tool"] == "spatialdm_global_zscore"
    assert out.uns["cell_communication_adapter"]["n_candidate_interactions"] == 1
    assert out.uns["cell_communication"]["score"] == [6.5]
    assert captured["species"] == "human"


def test_cci_template_merges_cellphonedb_adapter_interactions_into_uns(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame({"graphst_domains": ["0", "0", "1", "1", "2", "2"]}, index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
        obsm={"spatial": np.column_stack([np.arange(6), np.arange(6)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,cell_type,TGFB1,TGFBR1\n0,0,c1,A,1,2\n1,0,c2,B,3,4\n", encoding="utf-8")
    captured = {}

    def fake_run_cellphonedb_statistical_cci_adapter(**kwargs):
        captured["iterations"] = kwargs["iterations"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "cellphonedb_statistical_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "pathway": ["TGF-beta signaling"],
                "score": [102.5],
                "cpdb_pvalue": [0.01],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "cellphonedb_statistical",
                    "n_genes": 2,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": ["bounded cellphonedb test"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(
        cci_adapters,
        "run_cellphonedb_statistical_cci_adapter",
        fake_run_cellphonedb_statistical_cci_adapter,
    )
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", str(expr_csv))
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_TOOL", "cellphonedb")
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_CELLPHONEDB_ITERATIONS", "12")

    code = AnalystAgent._direct_cell_communication_template("graphst_domains", ["cellphonedb"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<cci_cellphonedb_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["cell_communication_adapter"]["tool"] == "cellphonedb_statistical"
    assert out.uns["cell_communication_adapter"]["n_candidate_interactions"] == 1
    assert out.uns["cell_communication"]["score"] == [102.5]
    assert captured["iterations"] == 12


def test_cci_template_merges_cellchat_adapter_interactions_into_uns(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame({"graphst_domains": ["0", "0", "1", "1", "2", "2"]}, index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
        obsm={"spatial": np.column_stack([np.arange(6), np.arange(6)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,cell_type,TGFB1,TGFBR1\n0,0,c1,A,1,2\n1,0,c2,B,3,4\n", encoding="utf-8")
    captured = {}

    def fake_run_cellchat_cci_adapter(**kwargs):
        captured["nboot"] = kwargs["nboot"]
        captured["database_subset"] = kwargs["database_subset"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "cellchat_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "pathway": ["TGF-beta signaling"],
                "score": [0.25],
                "cellchat_pvalue": [0.01],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "cellchat_spatial_probability",
                    "n_genes": 2,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": ["bounded cellchat test"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(cci_adapters, "run_cellchat_cci_adapter", fake_run_cellchat_cci_adapter)
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", str(expr_csv))
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_TOOL", "cellchat")
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_CELLCHAT_NBOOT", "17")
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_CELLCHAT_DATABASE_SUBSET", "all")

    code = AnalystAgent._direct_cell_communication_template("graphst_domains", ["cellchat"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<cci_cellchat_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["cell_communication_adapter"]["tool"] == "cellchat_spatial_probability"
    assert out.uns["cell_communication_adapter"]["n_candidate_interactions"] == 1
    assert out.uns["cell_communication"]["score"] == [0.25]
    assert captured["nboot"] == 17
    assert captured["database_subset"] == "all"


def test_cci_template_merges_cellnest_adapter_interactions_into_uns(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "data" / "adata_cache.h5ad"
    h5ad_path.parent.mkdir(parents=True, exist_ok=True)
    adata = ad.AnnData(
        X=np.ones((6, 4)),
        obs=pd.DataFrame({"graphst_domains": ["0", "0", "1", "1", "2", "2"]}, index=[f"spot{i}" for i in range(6)]),
        var=pd.DataFrame(index=["G1", "G2", "G3", "G4"]),
        obsm={"spatial": np.column_stack([np.arange(6), np.arange(6)])},
    )
    adata.write_h5ad(h5ad_path)
    expr_csv = tmp_path / "expr.csv"
    expr_csv.write_text("x,y,cell,TGFB1,TGFBR1\n0,0,c1,1,2\n1,0,c2,3,4\n", encoding="utf-8")
    captured = {}

    def fake_run_cellnest_cci_adapter(**kwargs):
        captured["num_epoch"] = kwargs["num_epoch"]
        captured["hidden"] = kwargs["hidden"]
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv_path = out_dir / "cellnest_result.v1.csv"
        result_path = out_dir / "cci_result.v1.json"
        pd.DataFrame(
            {
                "ligand": ["TGFB1"],
                "receptor": ["TGFBR1"],
                "pathway": ["CellNEST"],
                "score": [0.88],
                "from_cell": ["c1"],
                "to_cell": ["c2"],
                "method_output_level": ["cellnest_bounded_attention"],
            }
        ).to_csv(csv_path, index=False)
        result_path.write_text(
            json.dumps(
                {
                    "schema_version": "cell_communication_result.v1",
                    "tool": "cellnest",
                    "n_genes": 2,
                    "n_candidate_interactions": 1,
                    "output_csv": str(csv_path),
                    "warnings": ["bounded cellnest test"],
                }
            ),
            encoding="utf-8",
        )
        return result_path

    import spatial_explorer.core5.cci_adapters as cci_adapters

    monkeypatch.setattr(cci_adapters, "run_cellnest_cci_adapter", fake_run_cellnest_cci_adapter)
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", str(expr_csv))
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_TOOL", "cellnest")
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_CELLNEST_NUM_EPOCH", "1")
    monkeypatch.setenv("SPATIAL_EXPLORER_CCI_CELLNEST_HIDDEN", "8")

    code = AnalystAgent._direct_cell_communication_template("graphst_domains", ["cellnest"])
    ns = {"adata": adata, "ADATA_PATH": str(h5ad_path)}
    exec(compile(code, "<cci_cellnest_bridge_template>", "exec"), ns)

    out = ns["adata"]
    assert out.uns["cell_communication_adapter"]["tool"] == "cellnest"
    assert out.uns["cell_communication_adapter"]["n_candidate_interactions"] == 1
    assert out.uns["cell_communication"]["score"] == [0.88]
    assert captured["num_epoch"] == 1
    assert captured["hidden"] == 8
