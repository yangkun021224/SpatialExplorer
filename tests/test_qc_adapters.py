import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from spatial_explorer.core5.qc_adapters import (
    QCCellBenderResult,
    QCDropletUtilsResult,
    QCDownstreamStabilityResult,
    QCScDblFinderResult,
    QCSingleCellTKResult,
    QCSoupXResult,
    QCTrialResult,
    _infer_ground_truth_column,
    _qc_rscript_command,
    run_cellbender_qc_trial,
    run_dropletutils_qc_trial,
    run_scdblfinder_qc_trial,
    run_singlecelltk_qc_trial,
)


def test_qc_trial_result_contract_roundtrip(tmp_path):
    csv_path = tmp_path / "qc_scrublet_doublets.v1.csv"
    pd.DataFrame(
        {
            "cell_id": ["cell_1", "cell_2"],
            "doublet_score": [0.1, 0.8],
            "predicted_doublet": [False, True],
        }
    ).to_csv(csv_path, index=False)

    result = QCTrialResult(
        schema_version="qc_doublet_result.v1",
        tool="scrublet",
        dataset="tiny.h5ad",
        n_obs=2,
        n_vars=3,
        output_csv=csv_path.as_posix(),
        metrics={"n_scored_cells": 2, "n_predicted_doublets": 1},
        warnings=["bounded"],
    )

    json_path = tmp_path / "qc_scrublet_doublets.v1.json"
    json_path.write_text(json.dumps(result.to_dict(), indent=2), encoding="utf-8")
    payload = json.loads(json_path.read_text(encoding="utf-8"))

    assert payload["schema_version"] == "qc_doublet_result.v1"
    assert payload["tool"] == "scrublet"
    assert payload["output_csv"].endswith("qc_scrublet_doublets.v1.csv")
    assert payload["evidence_level"] == "bounded_bridge_smoke"
    assert payload["benchmark_scope"] == "no_doublet_ground_truth_available"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["canonical_target_table"] == "data/datasets/targets/quality_control/quality_control_target_to_beat.csv"


def test_qc_downstream_stability_result_contract_roundtrip(tmp_path):
    csv_path = tmp_path / "qc_downstream_stability.v1.csv"
    pd.DataFrame(
        {
            "phase": ["before_filter", "after_scrublet_filter"],
            "n_cells": [10, 9],
            "ari": [0.4, 0.42],
            "nmi": [0.5, 0.51],
            "warning": ["", ""],
        }
    ).to_csv(csv_path, index=False)

    result = QCDownstreamStabilityResult(
        schema_version="qc_downstream_stability_result.v1",
        tool="scrublet",
        dataset="tiny.h5ad",
        qc_result_json="scrublet/qc_scrublet_doublets.v1.json",
        n_obs_scored=10,
        ground_truth_column="Region",
        output_csv=csv_path.as_posix(),
        metrics={"before_ari": 0.4, "after_ari": 0.42, "ari_shift": 0.02},
        warnings=["bounded downstream stability contract"],
    )

    payload = result.to_dict()
    assert payload["schema_version"] == "qc_downstream_stability_result.v1"
    assert payload["tool"] == "scrublet"
    assert payload["evidence_level"] == "bounded_downstream_stability_contract"
    assert payload["benchmark_scope"] == "qc_downstream_proxy_metric_no_doublet_ground_truth"
    assert payload["not_direct_sdd_tool_output"] is True
    assert payload["output_csv"].endswith("qc_downstream_stability.v1.csv")


def test_qc_soupx_result_contract_roundtrip(tmp_path):
    csv_path = tmp_path / "qc_soupx_adjusted_counts.v1.csv"
    pd.DataFrame(
        {
            "cell_id": ["cell_1", "cell_2"],
            "total_counts_before": [100.0, 80.0],
            "total_counts_after": [95.0, 76.0],
        }
    ).to_csv(csv_path, index=False)

    result = QCSoupXResult(
        schema_version="qc_soupx_result.v1",
        tool="soupx",
        dataset="tiny.h5ad",
        n_obs=2,
        n_vars=3,
        output_csv=csv_path.as_posix(),
        output_h5ad="soupx_adjusted.h5ad",
        metrics={
            "contamination_fraction": 0.05,
            "total_count_reduction_fraction": 0.05,
        },
        warnings=["bounded SoupX route"],
    )

    payload = result.to_dict()

    assert payload["schema_version"] == "qc_soupx_result.v1"
    assert payload["tool"] == "soupx"
    assert payload["evidence_level"] == "bounded_ambient_rna_bridge"
    assert payload["benchmark_scope"] == "fixed_contamination_fraction_no_ambient_ground_truth"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["output_csv"].endswith("qc_soupx_adjusted_counts.v1.csv")
    assert payload["output_h5ad"].endswith("soupx_adjusted.h5ad")


def test_qc_cellbender_result_contract_roundtrip(tmp_path):
    metrics_csv = tmp_path / "cellbender_output_metrics.csv"
    output_h5 = tmp_path / "cellbender_output.h5"
    filtered_h5 = tmp_path / "cellbender_output_filtered.h5"
    metrics_csv.write_text("target_fpr,0.01\nfound_cells,961\n", encoding="utf-8")
    output_h5.write_bytes(b"h5")
    filtered_h5.write_bytes(b"h5")

    result = QCCellBenderResult(
        schema_version="qc_cellbender_result.v1",
        tool="cellbender",
        dataset="raw_feature_bc_matrix.h5",
        output_h5=output_h5.as_posix(),
        filtered_h5=filtered_h5.as_posix(),
        metrics_csv=metrics_csv.as_posix(),
        metrics={"target_fpr": 0.01, "found_cells": 961},
        warnings=["bounded CellBender route"],
    )

    payload = result.to_dict()

    assert payload["schema_version"] == "qc_cellbender_result.v1"
    assert payload["tool"] == "cellbender"
    assert payload["evidence_level"] == "bounded_raw_10x_remove_background"
    assert payload["benchmark_scope"] == "raw_10x_h5_route_no_ambient_ground_truth"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["output_h5"].endswith("cellbender_output.h5")
    assert payload["filtered_h5"].endswith("cellbender_output_filtered.h5")
    assert payload["metrics_csv"].endswith("cellbender_output_metrics.csv")


def test_qc_dropletutils_result_contract_roundtrip(tmp_path):
    csv_path = tmp_path / "qc_dropletutils_emptydrops.v1.csv"
    pd.DataFrame(
        {
            "cell_id": ["cell_1", "cell_2"],
            "total_counts": [100.0, 20.0],
            "emptydrops_fdr": [0.001, 0.2],
            "emptydrops_is_cell": [True, False],
        }
    ).to_csv(csv_path, index=False)

    result = QCDropletUtilsResult(
        schema_version="qc_dropletutils_result.v1",
        tool="dropletutils",
        dataset="tiny.h5ad",
        n_obs=2,
        n_vars=3,
        output_csv=csv_path.as_posix(),
        metrics={"n_scored_barcodes": 2, "n_called_cells": 1},
        warnings=["bounded DropletUtils route"],
    )

    payload = result.to_dict()

    assert payload["schema_version"] == "qc_dropletutils_result.v1"
    assert payload["tool"] == "dropletutils"
    assert payload["evidence_level"] == "bounded_emptydrops_bridge"
    assert payload["benchmark_scope"] == "emptydrops_route_no_empty_droplet_ground_truth"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["output_csv"].endswith("qc_dropletutils_emptydrops.v1.csv")


def test_qc_scdblfinder_result_contract_roundtrip(tmp_path):
    csv_path = tmp_path / "qc_scdblfinder_doublets.v1.csv"
    pd.DataFrame(
        {
            "cell_id": ["cell_1", "cell_2"],
            "doublet_score": [0.2, 0.9],
            "predicted_doublet": [False, True],
        }
    ).to_csv(csv_path, index=False)

    result = QCScDblFinderResult(
        schema_version="qc_scdblfinder_result.v1",
        tool="scdblfinder",
        dataset="tiny.h5ad",
        n_obs=2,
        n_vars=3,
        output_csv=csv_path.as_posix(),
        metrics={"n_scored_cells": 2, "n_predicted_doublets": 1},
        warnings=["bounded scDblFinder route"],
    )

    payload = result.to_dict()

    assert payload["schema_version"] == "qc_scdblfinder_result.v1"
    assert payload["tool"] == "scdblfinder"
    assert payload["evidence_level"] == "bounded_scdblfinder_bridge"
    assert payload["benchmark_scope"] == "doublet_route_no_doublet_ground_truth"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["output_csv"].endswith("qc_scdblfinder_doublets.v1.csv")


def test_qc_singlecelltk_result_contract_roundtrip(tmp_path):
    csv_path = tmp_path / "qc_singlecelltk_per_cell_qc.v1.csv"
    pd.DataFrame(
        {
            "cell_id": ["cell_1", "cell_2"],
            "singlecelltk_sum": [12.0, 8.0],
            "singlecelltk_detected": [3, 2],
        }
    ).to_csv(csv_path, index=False)

    result = QCSingleCellTKResult(
        schema_version="qc_singlecelltk_result.v1",
        tool="singlecelltk",
        dataset="tiny.h5ad",
        n_obs=2,
        n_vars=3,
        output_csv=csv_path.as_posix(),
        metrics={"n_scored_cells": 2, "median_total_counts": 10.0},
        warnings=["bounded singleCellTK route"],
    )

    payload = result.to_dict()

    assert payload["schema_version"] == "qc_singlecelltk_result.v1"
    assert payload["tool"] == "singlecelltk"
    assert payload["evidence_level"] == "bounded_singlecelltk_per_cell_qc_bridge"
    assert payload["benchmark_scope"] == "per_cell_qc_route_no_qc_ground_truth"
    assert payload["not_full_paper_leaderboard"] is True
    assert payload["output_csv"].endswith("qc_singlecelltk_per_cell_qc.v1.csv")


def test_run_cellbender_qc_trial_uses_local_source_and_writes_contract(monkeypatch, tmp_path):
    raw_h5 = tmp_path / "raw_feature_bc_matrix.h5"
    raw_h5.write_bytes(b"h5")
    captured = {}

    class Completed:
        returncode = 0
        stdout = ""
        stderr = ""

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["env"] = kwargs["env"]
        captured["cwd"] = kwargs["cwd"]
        out_dir = kwargs["cwd"]
        (out_dir / "cellbender_output.h5").write_bytes(b"h5")
        (out_dir / "cellbender_output_filtered.h5").write_bytes(b"h5")
        (out_dir / "cellbender_output_metrics.csv").write_text(
            "target_fpr,0.01\nexpected_cells,1200\nfound_cells,961\n",
            encoding="utf-8",
        )
        return Completed()

    monkeypatch.setattr("subprocess.run", fake_run)

    result = run_cellbender_qc_trial(
        out_dir=tmp_path / "out",
        raw_h5_path=raw_h5,
        expected_cells=1200,
        total_droplets_included=1800,
        epochs=2,
        cpu_threads=8,
        timeout_seconds=120,
    )

    payload = result.to_dict()
    assert payload["tool"] == "cellbender"
    assert payload["metrics"]["found_cells"] == 961
    assert (tmp_path / "out" / "qc_cellbender_result.v1.json").exists()
    assert "PYTHONPATH" in captured["env"]
    assert any("cellbender.base_cli" in part for part in captured["cmd"])
    assert "--input" in captured["cmd"]
    assert raw_h5.as_posix() in captured["cmd"]


def test_qc_rscript_command_uses_script_path_without_file_flag(monkeypatch, tmp_path):
    script_path = tmp_path / "bridge.R"
    monkeypatch.setenv("SPATIAL_EXPLORER_RSCRIPT", "/opt/r/bin/Rscript")

    cmd = _qc_rscript_command(script_path)

    assert cmd == ["/opt/r/bin/Rscript", "--vanilla", script_path.as_posix()]
    assert "--file" not in cmd


def test_qc_rscript_command_can_route_through_docker_image(monkeypatch, tmp_path):
    script_path = tmp_path / "bridge.R"
    monkeypatch.delenv("SPATIAL_EXPLORER_RSCRIPT", raising=False)
    monkeypatch.setenv(
        "SPATIAL_EXPLORER_QC_R_DOCKER_IMAGE",
        "spatialexplorer/baselines-r-tools-full:latest",
    )

    cmd = _qc_rscript_command(script_path)

    assert cmd[:3] == ["docker", "run", "--rm"]
    assert "spatialexplorer/baselines-r-tools-full:latest" in cmd
    assert cmd[-3:] == ["Rscript", "--vanilla", script_path.as_posix()]
    assert "--file" not in cmd


def test_qc_rscript_command_prefers_isolated_r46_toolfix_layer(monkeypatch, tmp_path):
    script_path = tmp_path / "bridge.R"
    r_lib = tmp_path / "r46_toolfix_lib"
    rscript = tmp_path / "Rscript"
    r_lib.mkdir()
    (r_lib / "scDblFinder").mkdir()
    rscript.write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.delenv("SPATIAL_EXPLORER_RSCRIPT", raising=False)
    monkeypatch.delenv("SPATIAL_EXPLORER_R_QC_LIB", raising=False)
    monkeypatch.delenv("SPATIAL_EXPLORER_QC_R_DOCKER_IMAGE", raising=False)
    monkeypatch.setenv("SPATIAL_EXPLORER_R46_TOOLFIX_LIB", r_lib.as_posix())
    monkeypatch.setenv("SPATIAL_EXPLORER_R46_RSCRIPT", rscript.as_posix())

    from spatial_explorer.core5.qc_adapters import _qc_r_env

    cmd = _qc_rscript_command(script_path, r_package="scDblFinder")
    env = _qc_r_env(r_package="scDblFinder")

    assert cmd == [rscript.as_posix(), "--vanilla", script_path.as_posix()]
    assert env["R_LIBS_USER"] == r_lib.as_posix()
    assert env["R_LIBS_SITE"].split(":")[0] == r_lib.as_posix()


def test_qc_rscript_command_falls_back_to_bioconda2_when_package_absent_from_r46(monkeypatch, tmp_path):
    script_path = tmp_path / "bridge.R"
    r46_lib = tmp_path / "r46_toolfix_lib"
    r46_rscript = tmp_path / "r46" / "Rscript"
    bioconda_lib = tmp_path / "r_qc_bioconda2" / "lib" / "R" / "library"
    bioconda_rscript = tmp_path / "r_qc_bioconda2" / "bin" / "Rscript"
    r46_lib.mkdir(parents=True)
    r46_rscript.parent.mkdir(parents=True)
    r46_rscript.write_text("#!/bin/sh\n", encoding="utf-8")
    bioconda_lib.mkdir(parents=True)
    (bioconda_lib / "singleCellTK").mkdir()
    bioconda_rscript.parent.mkdir(parents=True)
    bioconda_rscript.write_text("#!/bin/sh\n", encoding="utf-8")
    monkeypatch.delenv("SPATIAL_EXPLORER_RSCRIPT", raising=False)
    monkeypatch.delenv("SPATIAL_EXPLORER_R_QC_LIB", raising=False)
    monkeypatch.delenv("SPATIAL_EXPLORER_QC_R_DOCKER_IMAGE", raising=False)
    monkeypatch.setenv("SPATIAL_EXPLORER_R46_TOOLFIX_LIB", r46_lib.as_posix())
    monkeypatch.setenv("SPATIAL_EXPLORER_R46_RSCRIPT", r46_rscript.as_posix())
    monkeypatch.setenv("SPATIAL_EXPLORER_R_QC_BIOCONDA2_LIB", bioconda_lib.as_posix())
    monkeypatch.setenv("SPATIAL_EXPLORER_R_QC_BIOCONDA2_RSCRIPT", bioconda_rscript.as_posix())

    from spatial_explorer.core5.qc_adapters import _qc_r_env

    cmd = _qc_rscript_command(script_path, r_package="singleCellTK")
    env = _qc_r_env(r_package="singleCellTK")

    assert cmd == [bioconda_rscript.as_posix(), "--vanilla", script_path.as_posix()]
    assert env["R_LIBS_USER"] == bioconda_lib.as_posix()
    assert env["R_LIBS_SITE"] == bioconda_lib.as_posix()


def test_run_dropletutils_qc_trial_writes_bounded_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.array([[5, 0, 1], [1, 0, 0], [0, 2, 0]], dtype=float),
        obs=pd.DataFrame(index=["cell1", "cell2", "cell3"]),
        var=pd.DataFrame(index=["g1", "g2", "g3"]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    class Completed:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["env"] = kwargs["env"]
        assert "--args" not in cmd
        script = next(part for part in cmd if part.endswith(".R"))
        output_csv = cmd[cmd.index(script) + 2]
        assert script.endswith(".R")
        assert "--file" not in cmd
        pd.DataFrame(
            {
                "cell_id": ["cell1", "cell2", "cell3"],
                "total_counts": [6.0, 1.0, 2.0],
                "emptydrops_fdr": [0.001, 0.3, 0.2],
                "emptydrops_is_cell": [True, False, False],
            }
        ).to_csv(output_csv, index=False)
        return Completed()

    monkeypatch.setattr("subprocess.run", fake_run)

    result = run_dropletutils_qc_trial(
        out_dir=tmp_path / "out",
        h5ad_path=h5ad_path,
        max_cells=3,
        max_genes=3,
        fdr_threshold=0.01,
        random_state=13,
    )

    payload = result.to_dict()
    assert payload["tool"] == "dropletutils"
    assert payload["metrics"]["n_scored_barcodes"] == 3
    assert payload["metrics"]["n_called_cells"] == 1
    assert (tmp_path / "out" / "qc_dropletutils_emptydrops.v1.json").exists()
    assert "R_LIBS_USER" in captured["env"]


def test_run_dropletutils_qc_trial_falls_back_to_barcode_ranks_when_emptydrops_has_no_ambient_profile(
    monkeypatch,
    tmp_path,
):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.array([[5, 0, 1], [1, 0, 0], [0, 2, 0]], dtype=float),
        obs=pd.DataFrame(index=["cell1", "cell2", "cell3"]),
        var=pd.DataFrame(index=["g1", "g2", "g3"]),
    )
    adata.write_h5ad(h5ad_path)

    class Completed:
        returncode = 0
        stdout = "ok"
        stderr = "emptyDrops failed; wrote barcodeRanks fallback"

    def fake_run(cmd, **kwargs):
        script = next(part for part in cmd if part.endswith(".R"))
        output_csv = cmd[cmd.index(script) + 2]
        pd.DataFrame(
            {
                "cell_id": ["cell1", "cell2", "cell3"],
                "total_counts": [6.0, 1.0, 2.0],
                "barcode_rank": [1.0, 3.0, 2.0],
                "barcode_fitted": [np.nan, np.nan, np.nan],
                "emptydrops_pvalue": [np.nan, np.nan, np.nan],
                "emptydrops_limited": [np.nan, np.nan, np.nan],
                "emptydrops_fdr": [np.nan, np.nan, np.nan],
                "emptydrops_is_cell": [False, False, False],
                "dropletutils_mode": ["barcodeRanks_fallback"] * 3,
                "barcode_knee": [6.0, 6.0, 6.0],
                "barcode_inflection": [2.0, 2.0, 2.0],
            }
        ).to_csv(output_csv, index=False)
        return Completed()

    monkeypatch.setattr("subprocess.run", fake_run)

    result = run_dropletutils_qc_trial(
        out_dir=tmp_path / "out",
        h5ad_path=h5ad_path,
        max_cells=3,
        max_genes=3,
        fdr_threshold=0.01,
        random_state=13,
    )

    payload = result.to_dict()
    assert payload["metrics"]["mode"] == "barcodeRanks_fallback"
    assert payload["metrics"]["barcode_knee"] == 6.0
    assert payload["metrics"]["n_called_cells"] == 0
    assert any("barcodeRanks fallback" in warning for warning in payload["warnings"])
    assert (tmp_path / "out" / "qc_dropletutils_emptydrops.v1.json").exists()


def test_run_dropletutils_qc_trial_barcode_ranks_handles_missing_fitted_column(
    monkeypatch,
    tmp_path,
):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.array([[5, 0, 1], [1, 0, 0], [0, 2, 0]], dtype=float),
        obs=pd.DataFrame(index=["cell1", "cell2", "cell3"]),
        var=pd.DataFrame(index=["g1", "g2", "g3"]),
    )
    adata.write_h5ad(h5ad_path)

    class Completed:
        def __init__(self, returncode: int, stdout: str = "", stderr: str = ""):
            self.returncode = returncode
            self.stdout = stdout
            self.stderr = stderr

    def fake_run(cmd, **kwargs):
        script = next(part for part in cmd if part.endswith(".R"))
        script_text = Path(script).read_text(encoding="utf-8")
        output_csv = cmd[cmd.index(script) + 2]
        if 'barcode_fitted <- if ("fitted" %in% colnames(rank_df))' not in script_text:
            return Completed(
                1,
                stderr=(
                    "Error in data.frame(cell_id = rownames(rank_df), total_counts = rank_df$total,  : "
                    "arguments imply differing number of rows: 3, 0, 1"
                ),
            )
        pd.DataFrame(
            {
                "cell_id": ["cell1", "cell2", "cell3"],
                "total_counts": [6.0, 1.0, 2.0],
                "barcode_rank": [1.0, 3.0, 2.0],
                "barcode_fitted": [np.nan, np.nan, np.nan],
                "emptydrops_pvalue": [np.nan, np.nan, np.nan],
                "emptydrops_limited": [np.nan, np.nan, np.nan],
                "emptydrops_fdr": [np.nan, np.nan, np.nan],
                "emptydrops_is_cell": [False, False, False],
                "dropletutils_mode": ["barcodeRanks_fallback"] * 3,
                "barcode_knee": [6.0, 6.0, 6.0],
                "barcode_inflection": [2.0, 2.0, 2.0],
                "emptydrops_error": ["ambient profile unavailable"] * 3,
            }
        ).to_csv(output_csv, index=False)
        return Completed(0, stdout="ok")

    monkeypatch.setattr("subprocess.run", fake_run)

    result = run_dropletutils_qc_trial(
        out_dir=tmp_path / "out",
        h5ad_path=h5ad_path,
        max_cells=3,
        max_genes=3,
        fdr_threshold=0.01,
        random_state=13,
    )

    payload = result.to_dict()
    assert payload["metrics"]["mode"] == "barcodeRanks_fallback"
    assert payload["metrics"]["n_scored_barcodes"] == 3
    assert payload["metrics"]["n_called_cells"] == 0
    assert (tmp_path / "out" / "qc_dropletutils_emptydrops.v1.json").exists()


def test_run_scdblfinder_qc_trial_writes_bounded_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.array([[5, 0, 1], [1, 0, 0], [0, 2, 0]], dtype=float),
        obs=pd.DataFrame(index=["cell1", "cell2", "cell3"]),
        var=pd.DataFrame(index=["g1", "g2", "g3"]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    class Completed:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["env"] = kwargs["env"]
        assert "--args" not in cmd
        script = next(part for part in cmd if part.endswith(".R"))
        output_csv = cmd[cmd.index(script) + 2]
        pd.DataFrame(
            {
                "cell_id": ["cell1", "cell2", "cell3"],
                "doublet_score": [0.1, 0.8, 0.2],
                "predicted_doublet": [False, True, False],
            }
        ).to_csv(output_csv, index=False)
        return Completed()

    monkeypatch.setattr("subprocess.run", fake_run)

    result = run_scdblfinder_qc_trial(
        out_dir=tmp_path / "out",
        h5ad_path=h5ad_path,
        max_cells=3,
        max_genes=3,
        random_state=13,
    )

    payload = result.to_dict()
    assert payload["tool"] == "scdblfinder"
    assert payload["metrics"]["n_scored_cells"] == 3
    assert payload["metrics"]["n_predicted_doublets"] == 1
    assert (tmp_path / "out" / "qc_scdblfinder_doublets.v1.json").exists()
    assert "R_LIBS_SITE" in captured["env"]


def test_run_singlecelltk_qc_trial_writes_bounded_contract(monkeypatch, tmp_path):
    h5ad_path = tmp_path / "input.h5ad"
    adata = ad.AnnData(
        X=np.array([[5, 0, 1], [1, 0, 0], [0, 2, 0]], dtype=float),
        obs=pd.DataFrame(index=["cell1", "cell2", "cell3"]),
        var=pd.DataFrame(index=["g1", "g2", "g3"]),
    )
    adata.write_h5ad(h5ad_path)
    captured = {}

    class Completed:
        returncode = 0
        stdout = "ok"
        stderr = ""

    def fake_run(cmd, **kwargs):
        captured["cmd"] = cmd
        captured["env"] = kwargs["env"]
        assert "--args" not in cmd
        script = next(part for part in cmd if part.endswith(".R"))
        output_csv = cmd[cmd.index(script) + 2]
        script_text = Path(script).read_text(encoding="utf-8")
        assert "singleCellTK::runPerCellQC" in script_text
        pd.DataFrame(
            {
                "cell_id": ["cell1", "cell2", "cell3"],
                "sum": [6.0, 1.0, 2.0],
                "detected": [2, 1, 1],
            }
        ).to_csv(output_csv, index=False)
        return Completed()

    monkeypatch.setattr("subprocess.run", fake_run)

    result = run_singlecelltk_qc_trial(
        out_dir=tmp_path / "out",
        h5ad_path=h5ad_path,
        max_cells=3,
        max_genes=3,
        random_state=13,
    )

    payload = result.to_dict()
    assert payload["tool"] == "singlecelltk"
    assert payload["metrics"]["n_scored_cells"] == 3
    assert payload["metrics"]["median_total_counts"] == 2.0
    assert payload["metrics"]["median_detected_genes"] == 1.0
    assert (tmp_path / "out" / "qc_singlecelltk_per_cell_qc.v1.json").exists()
    assert "R_LIBS_SITE" in captured["env"]


def test_infer_ground_truth_column_prefers_region_with_valid_labels():
    adata = ad.AnnData(
        X=np.ones((4, 3)),
        obs=pd.DataFrame({"Region": ["Layer1", "Layer2", "nan", "Layer1"]}, index=[f"c{i}" for i in range(4)]),
    )

    assert _infer_ground_truth_column(adata) == "Region"
