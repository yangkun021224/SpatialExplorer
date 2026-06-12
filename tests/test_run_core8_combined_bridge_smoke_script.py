from __future__ import annotations

import json
import subprocess

import anndata as ad
import numpy as np
import pandas as pd


def test_run_core8_combined_bridge_smoke_dry_run_writes_plan(tmp_path):
    h5ad = tmp_path / "input.h5ad"
    reference = tmp_path / "reference.h5ad"
    cci_csv = tmp_path / "cci.csv"
    tf_list = tmp_path / "tfs.txt"
    out_dir = tmp_path / "out"

    adata = ad.AnnData(
        X=np.ones((80, 60)),
        obs=pd.DataFrame(index=[f"spot{i}" for i in range(80)]),
        var=pd.DataFrame(index=[f"G{i}" for i in range(60)]),
        obsm={"spatial": np.column_stack([np.arange(80), np.arange(80)])},
    )
    adata.write_h5ad(h5ad)
    adata[:20, :].write_h5ad(reference)
    cci_csv.write_text("gene,spot0\nTGFB1,1\nTGFBR1,2\n", encoding="utf-8")
    tf_list.write_text("G1\nG2\n", encoding="utf-8")

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/run_core8_combined_bridge_smoke.py",
            "--h5ad",
            h5ad.as_posix(),
            "--reference-h5ad",
            reference.as_posix(),
            "--cci-expression-csv",
            cci_csv.as_posix(),
            "--tf-list",
            tf_list.as_posix(),
            "--out-dir",
            out_dir.as_posix(),
            "--dry-run-plan",
            "--skip-moran",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "dry-run plan" in completed.stdout
    summary = json.loads((out_dir / "core8_combined_bridge_summary.v1.json").read_text(encoding="utf-8"))
    assert summary["schema_version"] == "core8_combined_bridge_smoke.v1"
    assert summary["status"] == "dry_run_plan"
    assert [step["step"] for step in summary["steps"]] == [
        "quality_control",
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
        "deconvolution",
        "pathway_enrichment",
        "cell_communication",
        "gene_regulatory_network",
    ]
    steps = json.loads((out_dir / "core8_plan_steps.v1.json").read_text(encoding="utf-8"))
    by_function = {step["skill_category"]: step for step in steps}
    assert by_function["quality_control"]["selected_tools"][0] == "scrublet"
    assert by_function["pathway_enrichment"]["selected_tools"][:3] == [
        "gseapy_dual",
        "decoupler_ora",
        "clusterprofiler_gsea",
    ]
    assert by_function["gene_regulatory_network"]["selected_tools"][:2] == [
        "arboreto_grnboost2",
        "pyscenic_grnboost2",
    ]
    assert "core8_pipeline_preview_only=true" not in by_function[
        "quality_control"
    ]["prompt_context"]
