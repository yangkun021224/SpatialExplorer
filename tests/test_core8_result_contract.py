from __future__ import annotations

from _artifacts import requires_artifacts

import json
import subprocess
from pathlib import Path

from spatial_explorer.core8_result_contract import build_core8_result_contract


def _write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return path


def test_build_core8_result_contract_validates_smoke_artifacts(tmp_path):
    summary = {
        "schema_version": "core8_combined_bridge_smoke.v1",
        "status": "passed",
        "source_h5ad": "input.h5ad",
        "steps": [
            {"step": "quality_control", "status": "passed"},
            {"step": "spatial_domain_detection", "status": "passed"},
            {"step": "spatial_variable_genes", "status": "passed"},
            {"step": "cell_type_annotation", "status": "passed"},
            {"step": "deconvolution", "status": "passed"},
            {"step": "pathway_enrichment", "status": "passed"},
            {"step": "cell_communication", "status": "passed"},
            {"step": "gene_regulatory_network", "status": "passed"},
        ],
        "obs_columns": ["graphst_domains", "celltype_celltypist_labels"],
        "uns_keys": [
            "qc_doublet_adapter",
            "spatial_variable_genes_adapter",
            "cell_type_annotation_adapter",
            "deconvolution_adapter",
            "pathway_enrichment_adapter",
            "cell_communication_adapter",
            "gene_regulatory_network_adapter",
        ],
    }
    _write_json(tmp_path / "core8_combined_bridge_summary.v1.json", summary)
    _write_json(tmp_path / "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json", {
        "schema_version": "qc_doublet_result.v1",
        "tool": "scrublet",
        "metrics": {"n_scored_cells": 10},
        "output_csv": "qc.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/svg_adapter_bridge/moran_i/moran_i_svg_result.v1.json", {
        "schema_version": "svg_result.v1",
        "tool": "moran_i",
        "n_genes_ranked": 20,
        "output_csv": "svg.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/cell_type_adapter_bridge/celltypist/celltypist_cell_type_result.v1.json", {
        "schema_version": "cell_type_annotation_result.v1",
        "tool": "celltypist",
        "n_cells_predicted": 30,
        "output_csv": "celltype.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/deconvolution_adapter_bridge/tangram/deconvolution_result.v1.json", {
        "schema_version": "deconvolution_result.v1",
        "tool": "tangram",
        "n_spots": 40,
        "output_csv": "deconv.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/pathway_adapter_bridge/gseapy/pathway_dual_result.v1.json", {
        "schema_version": "pathway_dual_result.v1",
        "tool": "gseapy_prerank_plus_ora",
        "n_prerank_pathways": 5,
        "ora_csv": "ora.csv",
        "prerank_csv": "pre.csv",
        "warnings": [],
    })
    (tmp_path / "csv/inter_domain_spatial_contacts.csv").write_text(
        "source_domain,target_domain,n_contacts,method\n0,1,12,spatial_contact_proxy_fallback\n",
        encoding="utf-8",
    )
    _write_json(tmp_path / "csv/grn_adapter_bridge/arboreto_grnboost2/grn_result.v1.json", {
        "schema_version": "grn_result.v1",
        "tool": "arboreto_grnboost2",
        "n_edges": 100,
        "output_csv": "grn.csv",
        "warnings": [],
    })

    contract = build_core8_result_contract(tmp_path)

    assert contract.schema_version == "core8_result_contract.v1"
    assert contract.status == "passed"
    assert [result.function for result in contract.results] == [
        "quality_control",
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
        "deconvolution",
        "pathway_enrichment",
        "cell_communication",
        "gene_regulatory_network",
    ]
    assert contract.results[1].tool == "graphst_domains"
    assert contract.results[-1].metrics["n_edges"] == 100


def test_build_core8_result_contract_records_fallback_csvs(tmp_path):
    summary = {
        "schema_version": "core8_combined_bridge_smoke.v1",
        "status": "passed",
        "source_h5ad": "input.h5ad",
        "steps": [
            {"step": "quality_control", "status": "passed"},
            {"step": "spatial_domain_detection", "status": "passed"},
            {"step": "spatial_variable_genes", "status": "passed"},
            {"step": "cell_type_annotation", "status": "passed"},
            {"step": "deconvolution", "status": "passed"},
            {"step": "pathway_enrichment", "status": "passed"},
            {"step": "cell_communication", "status": "passed"},
            {"step": "gene_regulatory_network", "status": "passed"},
        ],
        "obs_columns": ["graphst_domains", "celltype_proxy_labels"],
        "uns_keys": [
            "qc_doublet_adapter",
            "spatial_variable_genes_adapter",
            "deconvolution_adapter",
            "pathway_enrichment_adapter",
            "cell_communication_adapter",
        ],
    }
    _write_json(tmp_path / "core8_combined_bridge_summary.v1.json", summary)
    _write_json(tmp_path / "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json", {
        "schema_version": "qc_doublet_result.v1",
        "tool": "scrublet",
        "metrics": {"n_scored_cells": 10},
        "output_csv": "qc.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/svg_adapter_bridge/moran_i/moran_i_svg_result.v1.json", {
        "schema_version": "svg_result.v1",
        "tool": "moran_i",
        "n_genes_ranked": 20,
        "output_csv": "svg.csv",
        "warnings": [],
    })
    (tmp_path / "csv/cell_type_proxy_marker_summary.csv").parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / "csv/cell_type_proxy_marker_summary.csv").write_text(
        "domain,proxy_label,rank,marker_gene\n0,domain_proxy_0,1,G1\n",
        encoding="utf-8",
    )
    (tmp_path / "csv/deconvolution_no_reference_summary.csv").write_text(
        "status,reason,n_spots,n_genes,method\n"
        "not_run,trusted single-cell reference h5ad is required for deconvolution,10,20,no_reference_fallback\n",
        encoding="utf-8",
    )
    _write_json(tmp_path / "csv/pathway_adapter_bridge/gseapy/pathway_dual_result.v1.json", {
        "schema_version": "pathway_dual_result.v1",
        "tool": "gseapy_prerank_plus_ora",
        "n_prerank_pathways": 5,
        "ora_csv": "ora.csv",
        "prerank_csv": "pre.csv",
        "warnings": [],
    })
    (tmp_path / "csv/inter_domain_spatial_contacts.csv").write_text(
        "source_domain,target_domain,n_contacts,method\n0,1,12,spatial_contact_proxy_fallback\n",
        encoding="utf-8",
    )
    (tmp_path / "csv/grn_coexpression_proxy_edges.csv").write_text(
        "gene_a,gene_b,abs_correlation,correlation,method\nG1,G2,0.9,0.9,coexpression_proxy_fallback\n",
        encoding="utf-8",
    )

    contract = build_core8_result_contract(tmp_path)
    by_function = {result.function: result for result in contract.results}

    assert by_function["cell_type_annotation"].schema_version == "cell_type_proxy_fallback.v1"
    assert by_function["cell_type_annotation"].result_json is None
    assert by_function["cell_type_annotation"].metrics["fallback"] is True
    assert by_function["deconvolution"].tool == "no_reference_fallback"
    assert by_function["deconvolution"].metrics["n_spots"] == "10"
    assert by_function["cell_communication"].schema_version == "cci_spatial_contact_proxy_fallback.v1"
    assert by_function["cell_communication"].tool == "spatial_contact_proxy_fallback"
    assert by_function["gene_regulatory_network"].schema_version == "grn_coexpression_proxy_fallback.v1"
    assert "fallback" in " ".join(contract.warnings).lower()


def test_build_core8_result_contract_discovers_scanvi_cell_type_adapter(tmp_path):
    summary = {
        "schema_version": "core8_combined_bridge_smoke.v1",
        "status": "passed",
        "source_h5ad": "input.h5ad",
        "steps": [
            {"step": "quality_control", "status": "passed"},
            {"step": "spatial_domain_detection", "status": "passed"},
            {"step": "spatial_variable_genes", "status": "passed"},
            {"step": "cell_type_annotation", "status": "passed"},
            {"step": "deconvolution", "status": "passed"},
            {"step": "pathway_enrichment", "status": "passed"},
            {"step": "cell_communication", "status": "passed"},
            {"step": "gene_regulatory_network", "status": "passed"},
        ],
        "obs_columns": ["stagate_domains", "celltype_scanvi_labels"],
        "uns_keys": ["cell_type_annotation_adapter"],
    }
    _write_json(tmp_path / "core8_combined_bridge_summary.v1.json", summary)
    _write_json(tmp_path / "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json", {
        "schema_version": "qc_doublet_result.v1",
        "tool": "scrublet",
        "metrics": {"n_scored_cells": 10},
        "output_csv": "qc.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/svg_adapter_bridge/moran_i/moran_i_svg_result.v1.json", {
        "schema_version": "svg_result.v1",
        "tool": "moran_i",
        "n_genes_ranked": 20,
        "output_csv": "svg.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/cell_type_adapter_bridge/scanvi/scanvi_cell_type_result.v1.json", {
        "schema_version": "cell_type_annotation_result.v1",
        "tool": "scanvi",
        "n_cells_predicted": 30,
        "n_genes_used": 300,
        "label_column": "celltype",
        "output_csv": "scanvi.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/deconvolution_adapter_bridge/tangram/deconvolution_result.v1.json", {
        "schema_version": "deconvolution_result.v1",
        "tool": "tangram",
        "n_spots": 40,
        "output_csv": "deconv.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/pathway_adapter_bridge/gseapy/pathway_dual_result.v1.json", {
        "schema_version": "pathway_dual_result.v1",
        "tool": "gseapy_prerank_plus_ora",
        "n_prerank_pathways": 5,
        "ora_csv": "ora.csv",
        "prerank_csv": "pre.csv",
        "warnings": [],
    })
    _write_json(
        tmp_path / "csv/cell_communication_adapter_bridge/commot_native_spatial_communication/cci_result.v1.json",
        {
            "schema_version": "cell_communication_result.v1",
            "tool": "commot_native_spatial_communication",
            "n_genes": 20,
            "n_candidate_interactions": 3,
            "top_interactions": [{"ligand": "L1", "receptor": "R1", "score": 1.2}],
            "output_csv": "native_cci.csv",
            "warnings": ["bounded native CCI smoke"],
        },
    )
    _write_json(tmp_path / "csv/grn_adapter_bridge/arboreto_grnboost2/grn_result.v1.json", {
        "schema_version": "grn_result.v1",
        "tool": "arboreto_grnboost2",
        "n_edges": 100,
        "output_csv": "grn.csv",
        "warnings": [],
    })

    contract = build_core8_result_contract(tmp_path)
    by_function = {result.function: result for result in contract.results}

    assert by_function["cell_type_annotation"].tool == "scanvi"
    assert by_function["cell_type_annotation"].result_json.endswith(
        "csv/cell_type_adapter_bridge/scanvi/scanvi_cell_type_result.v1.json"
    )
    assert by_function["cell_communication"].tool == "commot_native_spatial_communication"
    assert by_function["cell_communication"].result_json.endswith(
        "csv/cell_communication_adapter_bridge/commot_native_spatial_communication/cci_result.v1.json"
    )


def test_build_core8_result_contract_discovers_new_adapter_bridge_tools(tmp_path):
    summary = {
        "schema_version": "core8_combined_bridge_smoke.v1",
        "status": "passed",
        "source_h5ad": "input.h5ad",
        "steps": [
            {"step": "quality_control", "status": "passed"},
            {"step": "spatial_domain_detection", "status": "passed"},
            {"step": "spatial_variable_genes", "status": "passed"},
            {"step": "cell_type_annotation", "status": "passed"},
            {"step": "deconvolution", "status": "passed"},
            {"step": "pathway_enrichment", "status": "passed"},
            {"step": "cell_communication", "status": "passed"},
            {"step": "gene_regulatory_network", "status": "passed"},
        ],
        "obs_columns": ["graphst_domains", "celltype_celltypist_labels"],
        "uns_keys": [
            "qc_doublet_adapter",
            "spatial_variable_genes_adapter",
            "cell_type_annotation_adapter",
            "deconvolution_adapter",
            "pathway_enrichment_adapter",
            "cell_communication_adapter",
            "gene_regulatory_network_adapter",
        ],
    }
    _write_json(tmp_path / "core8_combined_bridge_summary.v1.json", summary)
    _write_json(tmp_path / "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json", {
        "schema_version": "qc_doublet_result.v1",
        "tool": "scrublet",
        "metrics": {"n_scored_cells": 10},
        "output_csv": "qc.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/svg_adapter_bridge/moran_i/moran_i_svg_result.v1.json", {
        "schema_version": "svg_result.v1",
        "tool": "moran_i",
        "n_genes_ranked": 20,
        "output_csv": "svg.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/cell_type_adapter_bridge/celltypist/celltypist_cell_type_result.v1.json", {
        "schema_version": "cell_type_annotation_result.v1",
        "tool": "celltypist",
        "n_cells_predicted": 30,
        "output_csv": "celltype.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/deconvolution_adapter_bridge/spotlight/deconvolution_result.v1.json", {
        "schema_version": "deconvolution_result.v1",
        "tool": "spotlight",
        "mode": "nnls_after_nmf",
        "n_reference_items": 12,
        "n_spots": 40,
        "n_genes": 100,
        "output_csv": "spotlight.csv",
        "warnings": [],
    })
    _write_json(
        tmp_path / "csv/pathway_adapter_bridge/clusterprofiler_gsea/pathway_clusterprofiler_gsea_result.v1.json",
        {
            "schema_version": "pathway_clusterprofiler_gsea_result.v1",
            "tool": "clusterprofiler_gsea",
            "n_ranked_genes": 80,
            "n_prerank_pathways": 5,
            "prerank_csv": "clusterprofiler.csv",
            "warnings": [],
        },
    )
    _write_json(tmp_path / "csv/cell_communication_adapter_bridge/commot_lr_coexpression/cci_result.v1.json", {
        "schema_version": "cell_communication_result.v1",
        "tool": "commot_import_plus_lr_coexpression_smoke",
        "n_genes": 20,
        "n_candidate_interactions": 3,
        "output_csv": "cci.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/grn_adapter_bridge/pyscenic_grnboost2/grn_result.v1.json", {
        "schema_version": "grn_result.v1",
        "tool": "pyscenic_grnboost2",
        "n_obs": 50,
        "n_genes_used": 100,
        "n_tfs_used": 10,
        "n_edges": 100,
        "output_csv": "pyscenic.csv",
        "warnings": [],
    })

    contract = build_core8_result_contract(tmp_path)
    by_function = {result.function: result for result in contract.results}

    assert by_function["deconvolution"].tool == "spotlight"
    assert by_function["deconvolution"].result_json.endswith(
        "csv/deconvolution_adapter_bridge/spotlight/deconvolution_result.v1.json"
    )
    assert by_function["pathway_enrichment"].schema_version == "pathway_clusterprofiler_gsea_result.v1"
    assert by_function["pathway_enrichment"].tool == "clusterprofiler_gsea"
    assert by_function["gene_regulatory_network"].tool == "pyscenic_grnboost2"


def test_build_core8_result_contract_discovers_non_moran_svg_adapter(tmp_path):
    summary = {
        "schema_version": "core8_combined_bridge_smoke.v1",
        "status": "passed",
        "source_h5ad": "input.h5ad",
        "steps": [
            {"step": "quality_control", "status": "passed"},
            {"step": "spatial_domain_detection", "status": "passed"},
            {"step": "spatial_variable_genes", "status": "passed"},
            {"step": "cell_type_annotation", "status": "passed"},
            {"step": "deconvolution", "status": "passed"},
            {"step": "pathway_enrichment", "status": "passed"},
            {"step": "cell_communication", "status": "passed"},
            {"step": "gene_regulatory_network", "status": "passed"},
        ],
        "obs_columns": ["graphst_domains", "celltype_celltypist_labels"],
        "uns_keys": [
            "qc_doublet_adapter",
            "spatial_variable_genes_adapter",
            "cell_type_annotation_adapter",
            "deconvolution_adapter",
            "pathway_enrichment_adapter",
            "cell_communication_adapter",
            "gene_regulatory_network_adapter",
        ],
    }
    _write_json(tmp_path / "core8_combined_bridge_summary.v1.json", summary)
    _write_json(tmp_path / "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json", {
        "schema_version": "qc_doublet_result.v1",
        "tool": "scrublet",
        "metrics": {"n_scored_cells": 10},
        "output_csv": "qc.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/svg_adapter_bridge/sparkx/sparkx_svg_result.v1.json", {
        "schema_version": "svg_result.v1",
        "tool": "sparkx",
        "n_genes_ranked": 20,
        "top_genes": ["G1", "G2"],
        "output_csv": "sparkx.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/cell_type_adapter_bridge/celltypist/celltypist_cell_type_result.v1.json", {
        "schema_version": "cell_type_annotation_result.v1",
        "tool": "celltypist",
        "n_cells_predicted": 30,
        "output_csv": "celltype.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/deconvolution_adapter_bridge/tangram/deconvolution_result.v1.json", {
        "schema_version": "deconvolution_result.v1",
        "tool": "tangram",
        "mode": "clusters",
        "n_reference_items": 12,
        "n_spots": 40,
        "n_genes": 100,
        "output_csv": "tangram.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/pathway_adapter_bridge/gseapy/pathway_dual_result.v1.json", {
        "schema_version": "pathway_dual_result.v1",
        "tool": "gseapy_prerank_plus_ora",
        "n_prerank_pathways": 5,
        "ora_csv": "ora.csv",
        "prerank_csv": "pre.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/cell_communication_adapter_bridge/commot_lr_coexpression/cci_result.v1.json", {
        "schema_version": "cell_communication_result.v1",
        "tool": "commot_import_plus_lr_coexpression_smoke",
        "n_genes": 20,
        "n_candidate_interactions": 3,
        "output_csv": "cci.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/grn_adapter_bridge/arboreto_grnboost2/grn_result.v1.json", {
        "schema_version": "grn_result.v1",
        "tool": "arboreto_grnboost2",
        "n_obs": 50,
        "n_genes_used": 100,
        "n_tfs_used": 10,
        "n_edges": 100,
        "output_csv": "grn.csv",
        "warnings": [],
    })

    contract = build_core8_result_contract(tmp_path)
    by_function = {result.function: result for result in contract.results}

    assert by_function["spatial_variable_genes"].tool == "sparkx"
    assert by_function["spatial_variable_genes"].result_json.endswith(
        "csv/svg_adapter_bridge/sparkx/sparkx_svg_result.v1.json"
    )


@requires_artifacts('outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression')
def test_build_core8_result_contract_loads_real_script_smoke_output():
    contract = build_core8_result_contract(
        Path("outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression")
    )

    assert contract.status == "passed"
    assert len(contract.results) == 8
    assert contract.results[0].function == "quality_control"
    assert contract.results[-1].function == "gene_regulatory_network"
    assert all(result.status == "passed" for result in contract.results)


def test_build_core8_result_contract_discovers_decoupler_pathway_adapter(tmp_path):
    summary = {
        "schema_version": "core8_combined_bridge_smoke.v1",
        "status": "passed",
        "source_h5ad": "input.h5ad",
        "steps": [
            {"step": "quality_control", "status": "passed"},
            {"step": "spatial_domain_detection", "status": "passed"},
            {"step": "spatial_variable_genes", "status": "passed"},
            {"step": "cell_type_annotation", "status": "passed"},
            {"step": "deconvolution", "status": "passed"},
            {"step": "pathway_enrichment", "status": "passed"},
            {"step": "cell_communication", "status": "passed"},
            {"step": "gene_regulatory_network", "status": "passed"},
        ],
        "obs_columns": ["graphst_domains", "celltype_celltypist_labels"],
        "uns_keys": [
            "qc_doublet_adapter",
            "spatial_variable_genes_adapter",
            "cell_type_annotation_adapter",
            "deconvolution_adapter",
            "pathway_enrichment_adapter",
            "cell_communication_adapter",
            "gene_regulatory_network_adapter",
        ],
    }
    _write_json(tmp_path / "core8_combined_bridge_summary.v1.json", summary)
    _write_json(tmp_path / "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json", {
        "schema_version": "qc_doublet_result.v1",
        "tool": "scrublet",
        "metrics": {"n_scored_cells": 10},
        "output_csv": "qc.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/svg_adapter_bridge/moran_i/moran_i_svg_result.v1.json", {
        "schema_version": "svg_result.v1",
        "tool": "moran_i",
        "n_genes_ranked": 20,
        "output_csv": "svg.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/cell_type_adapter_bridge/celltypist/celltypist_cell_type_result.v1.json", {
        "schema_version": "cell_type_annotation_result.v1",
        "tool": "celltypist",
        "n_cells_predicted": 30,
        "output_csv": "celltype.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/deconvolution_adapter_bridge/tangram/deconvolution_result.v1.json", {
        "schema_version": "deconvolution_result.v1",
        "tool": "tangram",
        "mode": "clusters",
        "n_reference_items": 12,
        "n_spots": 40,
        "n_genes": 100,
        "output_csv": "tangram.csv",
        "warnings": [],
    })
    _write_json(
        tmp_path / "csv/pathway_adapter_bridge/decoupler_ora/pathway_decoupler_ora_result.v1.json",
        {
            "schema_version": "pathway_decoupler_ora_result.v1",
            "tool": "decoupler_ora",
            "n_ranked_genes": 80,
            "top_n_for_ora": 30,
            "n_ora_pathways": 5,
            "ora_csv": "decoupler.csv",
            "warnings": [],
        },
    )
    _write_json(tmp_path / "csv/cell_communication_adapter_bridge/commot_lr_coexpression/cci_result.v1.json", {
        "schema_version": "cell_communication_result.v1",
        "tool": "commot_import_plus_lr_coexpression_smoke",
        "n_genes": 20,
        "n_candidate_interactions": 3,
        "output_csv": "cci.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/grn_adapter_bridge/arboreto_grnboost2/grn_result.v1.json", {
        "schema_version": "grn_result.v1",
        "tool": "arboreto_grnboost2",
        "n_obs": 50,
        "n_genes_used": 100,
        "n_tfs_used": 10,
        "n_edges": 100,
        "output_csv": "grn.csv",
        "warnings": [],
    })

    contract = build_core8_result_contract(tmp_path)
    by_function = {result.function: result for result in contract.results}

    assert by_function["pathway_enrichment"].schema_version == "pathway_decoupler_ora_result.v1"
    assert by_function["pathway_enrichment"].tool == "decoupler_ora"
    assert by_function["pathway_enrichment"].result_json.endswith(
        "csv/pathway_adapter_bridge/decoupler_ora/pathway_decoupler_ora_result.v1.json"
    )


def test_build_core8_result_contract_discovers_decoupler_activity_pathway_adapter(tmp_path):
    summary = {
        "schema_version": "core8_combined_bridge_smoke.v1",
        "status": "passed",
        "source_h5ad": "input.h5ad",
        "steps": [
            {"step": "quality_control", "status": "passed"},
            {"step": "spatial_domain_detection", "status": "passed"},
            {"step": "spatial_variable_genes", "status": "passed"},
            {"step": "cell_type_annotation", "status": "passed"},
            {"step": "deconvolution", "status": "passed"},
            {"step": "pathway_enrichment", "status": "passed"},
            {"step": "cell_communication", "status": "passed"},
            {"step": "gene_regulatory_network", "status": "passed"},
        ],
        "obs_columns": ["stagate_domains", "celltype_singler_labels"],
        "uns_keys": [
            "qc_doublet_adapter",
            "spatial_variable_genes_adapter",
            "cell_type_annotation_adapter",
            "deconvolution_adapter",
            "pathway_enrichment_adapter",
            "cell_communication_adapter",
            "gene_regulatory_network_adapter",
        ],
    }
    _write_json(tmp_path / "core8_combined_bridge_summary.v1.json", summary)
    _write_json(tmp_path / "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json", {
        "schema_version": "qc_doublet_result.v1",
        "tool": "scrublet",
        "metrics": {"n_scored_cells": 10},
        "output_csv": "qc.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/svg_adapter_bridge/moran_i/moran_i_svg_result.v1.json", {
        "schema_version": "svg_result.v1",
        "tool": "moran_i",
        "n_genes_ranked": 20,
        "output_csv": "svg.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/cell_type_adapter_bridge/singler/singler_cell_type_result.v1.json", {
        "schema_version": "cell_type_annotation_result.v1",
        "tool": "singler",
        "n_cells_predicted": 30,
        "output_csv": "celltype.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/deconvolution_adapter_bridge/tangram/deconvolution_result.v1.json", {
        "schema_version": "deconvolution_result.v1",
        "tool": "tangram",
        "mode": "clusters",
        "n_reference_items": 12,
        "n_spots": 40,
        "n_genes": 100,
        "output_csv": "tangram.csv",
        "warnings": [],
    })
    _write_json(
        tmp_path / "csv/pathway_adapter_bridge/decoupler_activity/pathway_decoupler_activity_result.v1.json",
        {
            "schema_version": "pathway_decoupler_activity_result.v1",
            "tool": "decoupler_activity_ulm",
            "n_ranked_genes": 80,
            "n_activity_pathways": 5,
            "activity_csv": "decoupler_activity.csv",
            "top_activity_pathways": [{"pathway": "GO:example", "activity_score": 2.5}],
            "warnings": [],
        },
    )
    _write_json(tmp_path / "csv/cell_communication_adapter_bridge/commot_lr_coexpression/cci_result.v1.json", {
        "schema_version": "cell_communication_result.v1",
        "tool": "commot_import_plus_lr_coexpression_smoke",
        "n_genes": 20,
        "n_candidate_interactions": 3,
        "output_csv": "cci.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/grn_adapter_bridge/arboreto_grnboost2/grn_result.v1.json", {
        "schema_version": "grn_result.v1",
        "tool": "arboreto_grnboost2",
        "n_obs": 50,
        "n_genes_used": 100,
        "n_tfs_used": 10,
        "n_edges": 100,
        "output_csv": "grn.csv",
        "warnings": [],
    })

    contract = build_core8_result_contract(tmp_path)
    by_function = {result.function: result for result in contract.results}

    assert by_function["pathway_enrichment"].schema_version == "pathway_decoupler_activity_result.v1"
    assert by_function["pathway_enrichment"].tool == "decoupler_activity_ulm"
    assert by_function["pathway_enrichment"].metrics["n_activity_pathways"] == 5
    assert by_function["pathway_enrichment"].result_csv == "decoupler_activity.csv"


def test_build_core8_result_contract_discovers_gsva_pathway_adapter(tmp_path):
    summary = {
        "schema_version": "core8_combined_bridge_smoke.v1",
        "status": "passed",
        "source_h5ad": "input.h5ad",
        "steps": [
            {"step": "quality_control", "status": "passed"},
            {"step": "spatial_domain_detection", "status": "passed"},
            {"step": "spatial_variable_genes", "status": "passed"},
            {"step": "cell_type_annotation", "status": "passed"},
            {"step": "deconvolution", "status": "passed"},
            {"step": "pathway_enrichment", "status": "passed"},
            {"step": "cell_communication", "status": "passed"},
            {"step": "gene_regulatory_network", "status": "passed"},
        ],
        "obs_columns": ["stagate_domains"],
        "uns_keys": ["pathway_enrichment_adapter"],
    }
    _write_json(tmp_path / "core8_combined_bridge_summary.v1.json", summary)
    _write_json(
        tmp_path / "csv/pathway_adapter_bridge/gsva/pathway_gsva_result.v1.json",
        {
            "schema_version": "pathway_gsva_result.v1",
            "tool": "gsva_ssgsea",
            "method": "ssgsea",
            "n_ranked_genes": 80,
            "n_activity_pathways": 5,
            "activity_csv": "gsva.csv",
            "gsva_csv": "gsva.csv",
            "top_activity_pathways": [{"pathway": "GO:example", "gsva_score": 0.5}],
            "warnings": [],
        },
    )
    _write_json(tmp_path / "csv/qc_adapter_bridge/scrublet/qc_scrublet_doublets.v1.json", {
        "schema_version": "qc_doublet_result.v1",
        "tool": "scrublet",
        "metrics": {"n_scored_cells": 10},
        "output_csv": "qc.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/svg_adapter_bridge/moran_i/moran_i_svg_result.v1.json", {
        "schema_version": "svg_result.v1",
        "tool": "moran_i",
        "n_genes_ranked": 20,
        "output_csv": "svg.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/cell_type_adapter_bridge/singler/singler_cell_type_result.v1.json", {
        "schema_version": "cell_type_annotation_result.v1",
        "tool": "singler",
        "n_cells_predicted": 30,
        "output_csv": "celltype.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/deconvolution_adapter_bridge/tangram/deconvolution_result.v1.json", {
        "schema_version": "deconvolution_result.v1",
        "tool": "tangram",
        "mode": "clusters",
        "n_reference_items": 12,
        "n_spots": 40,
        "n_genes": 100,
        "output_csv": "tangram.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/cell_communication_adapter_bridge/commot_lr_coexpression/cci_result.v1.json", {
        "schema_version": "cell_communication_result.v1",
        "tool": "commot_import_plus_lr_coexpression_smoke",
        "n_genes": 20,
        "n_candidate_interactions": 3,
        "output_csv": "cci.csv",
        "warnings": [],
    })
    _write_json(tmp_path / "csv/grn_adapter_bridge/arboreto_grnboost2/grn_result.v1.json", {
        "schema_version": "grn_result.v1",
        "tool": "arboreto_grnboost2",
        "n_obs": 50,
        "n_genes_used": 100,
        "n_tfs_used": 10,
        "n_edges": 100,
        "output_csv": "grn.csv",
        "warnings": [],
    })

    contract = build_core8_result_contract(tmp_path)
    by_function = {result.function: result for result in contract.results}

    assert by_function["pathway_enrichment"].schema_version == "pathway_gsva_result.v1"
    assert by_function["pathway_enrichment"].tool == "gsva_ssgsea"
    assert by_function["pathway_enrichment"].metrics["n_activity_pathways"] == 5
    assert by_function["pathway_enrichment"].result_csv == "gsva.csv"


@requires_artifacts('outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression')
def test_build_core8_result_contract_script_writes_json(tmp_path):
    out = tmp_path / "core8_contract.json"
    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_core8_result_contract.py",
            "outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression",
            "--out",
            out.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=passed results=8" in completed.stdout
    assert payload["schema_version"] == "core8_result_contract.v1"
