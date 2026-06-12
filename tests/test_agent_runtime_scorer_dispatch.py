from __future__ import annotations

import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd
import pytest

from spatial_explorer.agent_runtime.scorer_dispatch import (
    score_command_outputs,
)


def test_scorer_dispatch_is_exported_from_agent_runtime_package():
    from spatial_explorer.agent_runtime import score_command_outputs as exported

    assert exported is score_command_outputs


def test_score_command_outputs_writes_svg_metrics_from_prediction_and_truth(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "spatial_variable_genes.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "rank": [1, 2, 3, 4],
            "gene": ["g1", "g2", "g3", "g4"],
            "score": [0.9, 0.1, 0.8, 0.2],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "gene": ["g1", "g2", "g3", "g4"],
            "spatial_var": [1.0, 0.0, 1.0, 0.0],
        }
    ).to_csv(truth, index=False)
    command = {
        "command_id": "svg_toy::01::moran_i",
        "function": "spatial_variable_genes",
        "tool_id": "moran_i",
        "runtime_tool_id": "moran_i",
        "leaderboard_id": "svg_toy",
        "scorer_inputs": {"truth_csv": truth.as_posix()},
        "expected_artifacts": [
            {
                "artifact_type": "prediction",
                "relative_path": "csv/spatial_variable_genes.csv",
                "validator": "svg_ranked_gene_table",
            },
            {
                "artifact_type": "metrics",
                "relative_path": "metrics/svg_metrics.v1.json",
                "validator": "svg_leaderboard_metrics",
            },
        ],
    }

    result = score_command_outputs(command=command, out_dir=out_dir)

    assert result.status == "scored"
    assert result.metric_json == out_dir / "metrics" / "svg_metrics.v1.json"
    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_runtime_svg_metrics.v1"
    assert payload["tool"] == "moran_i"
    assert payload["Kendall"] == pytest.approx(0.8164965809277261)
    assert payload["auPRC"] == 1.0
    assert payload["n_joined_rows"] == 4
    assert payload["scorer_id"] == "svg_adapter_truth_scorer"
    assert payload["truth_row_count"] == 4
    assert payload["metric_claim_gate"]["passed"] is True


def test_score_command_outputs_marks_svg_partial_truth_scope_not_claim_ready(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "spatial_variable_genes.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "rank": [1, 2],
            "gene": ["g1", "g2"],
            "score": [0.9, 0.1],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "truth.csv"
    pd.DataFrame(
        {
            "gene": ["g1", "g2", "g3"],
            "spatial_var": [1.0, 0.0, 1.0],
        }
    ).to_csv(truth, index=False)

    result = score_command_outputs(
        command={
            "command_id": "svg_partial::01::moran_i",
            "function": "spatial_variable_genes",
            "tool_id": "moran_i",
            "runtime_tool_id": "moran_i",
            "leaderboard_id": "svg_partial",
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/spatial_variable_genes.csv",
                    "validator": "svg_ranked_gene_table",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/svg_metrics.v1.json",
                    "validator": "svg_leaderboard_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert payload["n_joined_rows"] == 2
    assert payload["truth_row_count"] == 3
    assert payload["benchmark_claim_ready"] is False
    assert payload["metric_claim_gate"]["passed"] is False
    assert "svg_truth_scope_incomplete" in payload["metric_claim_gate"]["blockers"]


def test_score_command_outputs_writes_sdd_metrics_from_domain_labels_and_truth(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "domains.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "spot_id": ["s1", "s2", "s3", "s4"],
            "domain": ["A", "A", "B", "B"],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "sdd_truth.csv"
    pd.DataFrame(
        {
            "spot_id": ["s1", "s2", "s3", "s4"],
            "ground_truth": ["A", "A", "B", "B"],
        }
    ).to_csv(truth, index=False)

    result = score_command_outputs(
        command={
            "function": "spatial_domain_detection",
            "leaderboard_id": "sdd_toy",
            "tool_id": "graphst",
            "runtime_tool_id": "graphst",
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/domains.csv",
                    "validator": "sdd_domain_labels",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/sdd_metrics.v1.json",
                    "validator": "sdd_metric_table",
                },
            ],
        },
        out_dir=out_dir,
    )

    assert result.status == "scored"
    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "agent_runtime_sdd_metrics.v1"
    assert payload["dataset_id"] == "sdd_toy"
    assert payload["metrics"]["ARI"] == 1.0
    assert payload["metrics"]["NMI"] == 1.0
    assert payload["ARI"] == 1.0
    assert payload["NMI"] == 1.0
    assert payload["PAS"] is None
    assert payload["CHAOS"] is None
    assert payload["PAS_status"] == "missing_coordinates"
    assert payload["CHAOS_status"] == "missing_coordinates"
    assert payload["PAS_definition"] == ""
    assert payload["CHAOS_definition"] == ""
    assert payload["n_joined_spots"] == 4


def test_score_command_outputs_prefers_sdd_multislice_contract_metrics(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "graphst_domains.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "subjob_id": ["slice1", "slice1", "slice2", "slice2"],
            "sample_id": ["sample", "sample", "sample", "sample"],
            "slice_id": ["1", "1", "2", "2"],
            "spot_id": ["slice1::s1", "slice1::s2", "slice2::s1", "slice2::s2"],
            "raw_spot_id": ["s1", "s2", "s1", "s2"],
            "domain": ["A", "B", "A", "B"],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "sdd_truth.csv"
    pd.DataFrame(
        {
            "spot_id": ["slice1::s1", "slice1::s2", "slice2::s1", "slice2::s2"],
            "ground_truth": ["A", "B", "B", "A"],
            "slice_id": ["1", "1", "2", "2"],
        }
    ).to_csv(truth, index=False)
    (out_dir / "agent_function_result_contract.v1.json").write_text(
        json.dumps(
            {
                "schema_version": "agent_function_result_contract.v1",
                "status": "passed",
                "function": "spatial_domain_detection",
                "tool": "graphst",
                "evidence_type": "agent_sdd_multislice_adapter",
                "subjobs": [
                    {
                        "status": "passed",
                        "subjob_id": "slice1",
                        "slice_id": "1",
                        "metrics": {"ari": 0.5, "nmi": 0.6, "pas": 0.01},
                    },
                    {
                        "status": "passed",
                        "subjob_id": "slice2",
                        "slice_id": "2",
                        "metrics": {"ari": 0.7, "nmi": 0.8, "pas": 0.03},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    result = score_command_outputs(
        command={
            "function": "spatial_domain_detection",
            "leaderboard_id": "sdd_multislice",
            "tool_id": "graphst",
            "runtime_tool_id": "graphst",
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/graphst_domains.csv",
                    "validator": "sdd_domain_labels",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/sdd_metrics.v1.json",
                    "validator": "sdd_metric_table",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["ARI"] == pytest.approx(0.6)
    assert payload["NMI"] == pytest.approx(0.7)
    assert payload["PAS"] == pytest.approx(0.02)
    assert payload["ARI_aggregation"] == "mean_per_passed_subjob"
    assert payload["NMI_aggregation"] == "mean_per_passed_subjob"
    assert payload["PAS_aggregation"] == "mean_per_passed_subjob"
    assert payload["CHAOS"] is None
    assert payload["CHAOS_status"] == "not_computed_by_current_sdd_dispatch"
    assert payload["n_scored_subjobs"] == 2
    assert payload["per_subjob_metrics"][0]["ARI"] == 0.5
    assert payload["metrics"]["PAS"] == pytest.approx(0.02)


def test_score_command_outputs_blocks_sdd_paper_claim_when_chaos_target_is_requested_without_spatial_inputs(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "graphst_domains.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "subjob_id": ["slice1", "slice1"],
            "sample_id": ["sample", "sample"],
            "slice_id": ["1", "1"],
            "spot_id": ["slice1::s1", "slice1::s2"],
            "raw_spot_id": ["s1", "s2"],
            "domain": ["A", "B"],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "sdd_truth.csv"
    pd.DataFrame(
        {
            "spot_id": ["slice1::s1", "slice1::s2"],
            "ground_truth": ["A", "B"],
            "slice_id": ["1", "1"],
        }
    ).to_csv(truth, index=False)
    (out_dir / "agent_function_result_contract.v1.json").write_text(
        json.dumps(
            {
                "schema_version": "agent_function_result_contract.v1",
                "status": "passed",
                "function": "spatial_domain_detection",
                "tool": "graphst",
                "evidence_type": "agent_sdd_multislice_adapter",
                "subjob_count": 1,
                "subjobs": [
                    {
                        "status": "passed",
                        "subjob_id": "slice1",
                        "slice_id": "1",
                        "metrics": {"ari": 1.0, "nmi": 1.0, "pas": 0.01},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    result = score_command_outputs(
        command={
            "function": "spatial_domain_detection",
            "leaderboard_id": "sdd_multislice_chaos",
            "tool_id": "graphst",
            "runtime_tool_id": "graphst",
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "metric_targets": [
                {"target_id": "ari", "name": "ARI", "direction": "higher"},
                {"target_id": "chaos", "name": "CHAOS", "direction": "lower"},
            ],
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/graphst_domains.csv",
                    "validator": "sdd_domain_labels",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/sdd_metrics.v1.json",
                    "validator": "sdd_metric_table",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["benchmark_claim_ready"] is False
    assert payload["metric_claim_gate"]["passed"] is False
    assert "sdd_multislice_missing_chaos" in payload["metric_claim_gate"]["blockers"]
    assert payload["metric_claim_gate"]["unsupported_metric_targets_blocking"] == []


def test_score_command_outputs_computes_sdd_multislice_chaos_from_subjob_spatial(
    tmp_path,
):
    out_dir = tmp_path / "candidate"
    subjob_dir = out_dir / "subjobs" / "001_slice1"
    prediction = out_dir / "csv" / "graphst_domains.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "subjob_id": ["slice1", "slice1", "slice1", "slice1"],
            "sample_id": ["sample", "sample", "sample", "sample"],
            "slice_id": ["1", "1", "1", "1"],
            "spot_id": ["slice1::s1", "slice1::s2", "slice1::s3", "slice1::s4"],
            "raw_spot_id": ["s1", "s2", "s3", "s4"],
            "domain": ["A", "A", "B", "B"],
        }
    ).to_csv(prediction, index=False)
    subjob_prediction = subjob_dir / "csv" / "graphst_domains.csv"
    subjob_prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "spot_id": ["s1", "s2", "s3", "s4"],
            "domain": ["A", "A", "B", "B"],
        }
    ).to_csv(subjob_prediction, index=False)
    truth = tmp_path / "sdd_truth.csv"
    pd.DataFrame(
        {
            "spot_id": ["slice1::s1", "slice1::s2", "slice1::s3", "slice1::s4"],
            "ground_truth": ["A", "A", "B", "B"],
            "slice_id": ["1", "1", "1", "1"],
        }
    ).to_csv(truth, index=False)
    h5ad_path = tmp_path / "slice1.h5ad"
    adata = ad.AnnData(X=np.zeros((4, 2), dtype=np.float32))
    adata.obs_names = ["s1", "s2", "s3", "s4"]
    adata.obsm["spatial"] = np.array(
        [[0.0, 0.0], [1.0, 0.0], [10.0, 0.0], [11.0, 0.0]],
        dtype=np.float32,
    )
    adata.write_h5ad(h5ad_path)
    (out_dir / "agent_function_result_contract.v1.json").write_text(
        json.dumps(
            {
                "schema_version": "agent_function_result_contract.v1",
                "status": "passed",
                "function": "spatial_domain_detection",
                "tool": "graphst",
                "evidence_type": "agent_sdd_multislice_adapter",
                "subjob_count": 1,
                "subjob_status_counts": {"passed": 1},
                "subjobs": [
                    {
                        "status": "passed",
                        "subjob_id": "slice1",
                        "slice_id": "1",
                        "h5ad_path": h5ad_path.as_posix(),
                        "contract_path": (subjob_dir / "agent_function_result_contract.v1.json").as_posix(),
                        "result_domains_csv": "csv/graphst_domains.csv",
                        "metrics": {"ari": 1.0, "nmi": 1.0, "pas": 0.0},
                    },
                ],
            }
        ),
        encoding="utf-8",
    )

    result = score_command_outputs(
        command={
            "function": "spatial_domain_detection",
            "leaderboard_id": "sdd_multislice_chaos",
            "tool_id": "graphst",
            "runtime_tool_id": "graphst",
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "metric_targets": [
                {"target_id": "ari", "name": "ARI", "direction": "higher"},
                {"target_id": "chaos", "name": "CHAOS", "direction": "lower"},
            ],
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/graphst_domains.csv",
                    "validator": "sdd_domain_labels",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/sdd_metrics.v1.json",
                    "validator": "sdd_metric_table",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["CHAOS"] is not None
    assert payload["CHAOS_status"] == "computed_from_subjob_h5ad_spatial"
    assert payload["metrics"]["CHAOS"] == payload["CHAOS"]
    assert payload["benchmark_claim_ready"] is True
    assert payload["metric_claim_gate"]["passed"] is True


def test_score_command_outputs_allows_svg_simulated_truth_carrier_method(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "spatial_variable_genes.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "rank": [1, 2, 3, 4],
            "gene": ["g1", "g2", "g3", "g4"],
            "score": [0.9, 0.1, 0.8, 0.2],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "benchmark_outputs" / "MoranI" / "truth.csv"
    truth.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "gene": ["g1", "g2", "g3", "g4"],
            "spatial_var": [1.0, 0.0, 1.0, 0.0],
        }
    ).to_csv(truth, index=False)

    result = score_command_outputs(
        command={
            "command_id": "svg_toy::01::sparkx",
            "function": "spatial_variable_genes",
            "tool_id": "sparkx",
            "runtime_tool_id": "sparkx",
            "leaderboard_id": "svg_toy",
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "metric_targets": [
                {
                    "target_id": "kendall",
                    "name": "Kendall",
                    "direction": "higher",
                    "paper_best_method": "GPcounts",
                }
            ],
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/spatial_variable_genes.csv",
                    "validator": "svg_ranked_gene_table",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/svg_metrics.v1.json",
                    "validator": "svg_leaderboard_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["benchmark_claim_ready"] is True
    assert payload["metric_claim_gate"]["passed"] is True
    assert payload["metric_claim_gate"]["blockers"] == []
    assert payload["truth_provenance"]["truth_source_type"] == "simulated_spatial_var"
    assert payload["truth_provenance"]["truth_carrier_method"] == "MoranI"
    assert payload["truth_provenance"]["paper_truth_method_aligned"] is True


def test_score_command_outputs_writes_cell_type_metrics(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "cell_type_predictions.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "cell_id": ["a1", "a2", "b1", "b2", "c1", "c2"],
            "predicted_celltype": ["A", "A", "B", "A", "A", "A"],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "cell_truth.csv"
    pd.DataFrame(
        {
            "cell_id": ["a1", "a2", "b1", "b2", "c1", "c2"],
            "celltype": ["A", "A", "B", "B", "C", "C"],
        }
    ).to_csv(truth, index=False)

    result = score_command_outputs(
        command={
            "function": "cell_type_annotation",
            "leaderboard_id": "celltype_toy",
            "tool_id": "tangram",
            "runtime_tool_id": "tangram",
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/cell_type_predictions.csv",
                    "validator": "cell_type_prediction_table",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/cell_type_metrics.v1.json",
                    "validator": "cell_type_accuracy_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["schema_version"] == "agent_runtime_cell_type_metrics.v1"
    assert payload["accuracy"] == pytest.approx(3 / 6)
    assert payload["median_accuracy"] == pytest.approx(0.5)
    assert payload["median_accuracy_definition"] == "median_per_truth_cell_type_accuracy"
    assert payload["n_classes"] == 3
    assert payload["n_joined_cells"] == 6


def test_score_command_outputs_writes_deconvolution_metrics(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "deconvolution_composition.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "spot": ["s1", "s2"],
            "A cell": [0.75, 0.25],
            "B_cell": [0.25, 0.75],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "deconv_truth.csv"
    pd.DataFrame(
        {
            "spot": ["s1", "s2"],
            "A.cell": [1.0, 0.0],
            "B.cell": [0.0, 1.0],
        }
    ).to_csv(truth, index=False)

    result = score_command_outputs(
        command={
            "function": "deconvolution",
            "leaderboard_id": "deconv_toy",
            "tool_id": "rctd",
            "runtime_tool_id": "rctd",
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/deconvolution_composition.csv",
                    "validator": "deconvolution_composition_matrix",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/deconvolution_metrics.v1.json",
                    "validator": "deconvolution_jsd_rmse_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["schema_version"] == "agent_runtime_deconvolution_metrics.v1"
    assert payload["JSD"] > 0
    assert payload["RMSE"] == pytest.approx(0.25)
    assert payload["n_spots"] == 2


def test_score_command_outputs_uses_deconvolution_row_alignment_csv(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "cell_type_proportions.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "spot": ["0", "1"],
            "A": [0.0, 1.0],
            "B": [1.0, 0.0],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "truth_rectindex_order.csv"
    pd.DataFrame(
        {
            "celltype": ["spot_a", "spot_b"],
            "A": [1.0, 0.0],
            "B": [0.0, 1.0],
        }
    ).to_csv(truth, index=False)
    alignment = tmp_path / "rectindex_to_truth.csv"
    pd.DataFrame(
        {
            "rect_index": ["0", "1"],
            "spatialdwls_spot_id": ["spot_b", "spot_a"],
        }
    ).to_csv(alignment, index=False)

    result = score_command_outputs(
        command={
            "function": "deconvolution",
            "leaderboard_id": "deconv_aligned",
            "tool_id": "spatialdwls",
            "runtime_tool_id": "spatialdwls",
            "scorer_inputs": {
                "truth_csv": truth.as_posix(),
                "row_alignment_csv": alignment.as_posix(),
                "prediction_row_id_column": "rect_index",
                "truth_row_id_column": "spatialdwls_spot_id",
            },
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/cell_type_proportions.csv",
                    "validator": "deconvolution_composition_matrix",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/deconvolution_metrics.v1.json",
                    "validator": "deconvolution_jsd_rmse_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["RMSE"] == 0.0
    assert payload["JSD"] == 0.0
    assert payload["raw_metrics"]["row_alignment_mode"] == "row_alignment_csv"
    assert payload["raw_metrics"]["row_alignment_csv"] == alignment.as_posix()
    assert payload["benchmark_claim_ready"] is True


def test_score_command_outputs_marks_deconvolution_ordinal_alignment_not_claim_ready(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "cell_type_proportions.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "spot": ["0", "1"],
            "A": [1.0, 0.0],
            "B": [0.0, 1.0],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "truth_rectindex_order.csv"
    pd.DataFrame(
        {
            "celltype": ["spot_a", "spot_b"],
            "A": [1.0, 0.0],
            "B": [0.0, 1.0],
        }
    ).to_csv(truth, index=False)
    alignment = tmp_path / "rectindex_to_truth.csv"
    pd.DataFrame(
        {
            "rect_index": ["0", "7"],
            "spatialdwls_spot_id": ["spot_a", "spot_b"],
        }
    ).to_csv(alignment, index=False)

    result = score_command_outputs(
        command={
            "function": "deconvolution",
            "leaderboard_id": "deconv_ordinal",
            "tool_id": "spatialdwls",
            "runtime_tool_id": "spatialdwls",
            "scorer_inputs": {
                "truth_csv": truth.as_posix(),
                "row_alignment_csv": alignment.as_posix(),
                "prediction_row_id_column": "rect_index",
                "truth_row_id_column": "spatialdwls_spot_id",
            },
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/cell_type_proportions.csv",
                    "validator": "deconvolution_composition_matrix",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/deconvolution_metrics.v1.json",
                    "validator": "deconvolution_jsd_rmse_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["JSD"] == 0.0
    assert payload["RMSE"] == 0.0
    assert payload["benchmark_claim_ready"] is False
    assert payload["metric_claim_gate"]["passed"] is False
    assert "deconvolution_ordinal_row_alignment_fallback" in payload["metric_claim_gate"]["blockers"]
    assert payload["raw_metrics"]["row_alignment_mode"] == "ordinal_loc_order_fallback"


def test_score_command_outputs_prefers_manifest_deconvolution_prediction_path(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "cell_type_proportions.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "spot": ["s1", "s2"],
            "A": [0.75, 0.25],
            "B": [0.25, 0.75],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "deconv_truth.csv"
    pd.DataFrame(
        {
            "spot": ["s1", "s2"],
            "A": [1.0, 0.0],
            "B": [0.0, 1.0],
        }
    ).to_csv(truth, index=False)

    result = score_command_outputs(
        command={
            "function": "deconvolution",
            "leaderboard_id": "deconv_manifest_path",
            "tool_id": "spatialdwls",
            "runtime_tool_id": "spatialdwls",
            "scorer_inputs": {"truth_csv": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/cell_type_proportions.csv",
                    "validator": "deconvolution_composition_matrix",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/deconvolution_metrics.v1.json",
                    "validator": "deconvolution_jsd_rmse_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["prediction_csv"].endswith("csv/cell_type_proportions.csv")
    assert payload["RMSE"] == pytest.approx(0.25)


def test_score_command_outputs_writes_cci_pathway_metrics(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "pathway_predictions.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "pathway_id": ["hsa04350", "hsa04010", "hsa00010"],
            "predicted_positive": [True, True, False],
            "paper_aligned": [True, True, True],
            "paper_aligned_dataset_id": ["toy", "toy", "toy"],
            "paper_aligned_method_config_present": [True, True, True],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "cci_truth.json"
    truth.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta", "is_positive": True},
                    {"pathway_id": "hsa04010", "description": "MAPK", "is_positive": False},
                    {"pathway_id": "hsa00010", "description": "Glycolysis", "is_positive": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    result = score_command_outputs(
        command={
            "function": "cell_communication",
            "leaderboard_id": "cci_toy",
            "tool_id": "spacci",
            "runtime_tool_id": "spacci",
            "scorer_inputs": {"truth_json": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/pathway_predictions.csv",
                    "validator": "cci_interaction_table",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/cci_metrics.v1.json",
                    "validator": "cci_f1_precision_recall_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert result.status == "scored"
    assert payload["schema_version"] == "agent_runtime_cci_metrics.v1"
    assert payload["f1"] == pytest.approx(2 / 3)
    assert payload["precision"] == 0.5
    assert payload["recall"] == 1.0
    assert payload["Avg_F1"] is None
    assert payload["Avg_F1_status"] == "not_computed_paper_definition"
    assert payload["Avg_F1_definition"] == ""
    assert "Global pathway F1 is reported as F1" in payload["Avg_F1_note"]


def test_score_command_outputs_uses_cci_pathway_prediction_validator(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "cell_communication.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "pathway_id": ["hsa04350"],
            "predicted_positive": [True],
            "paper_aligned": [True],
            "paper_aligned_dataset_id": ["toy"],
            "paper_aligned_method_config_present": [True],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "cci_truth.json"
    truth.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )

    result = score_command_outputs(
        command={
            "function": "cell_communication",
            "leaderboard_id": "cci_toy",
            "tool_id": "spacci",
            "runtime_tool_id": "spacci",
            "scorer_inputs": {"truth_json": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/cell_communication.csv",
                    "validator": "cci_pathway_prediction_table",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/cci_metrics.v1.json",
                    "validator": "cci_f1_precision_recall_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    assert result.status == "scored"
    payload = json.loads(result.metric_json.read_text(encoding="utf-8"))
    assert payload["f1"] == 1.0
    assert payload["prediction_csv"] == prediction.as_posix()


def test_score_command_outputs_reports_cci_lr_only_schema_as_unsupported(tmp_path):
    out_dir = tmp_path / "candidate"
    prediction = out_dir / "csv" / "cell_communication.csv"
    prediction.parent.mkdir(parents=True)
    pd.DataFrame(
        {
            "ligand": ["TGFB1"],
            "receptor": ["TGFBR1"],
            "coexpression_score": [0.5],
        }
    ).to_csv(prediction, index=False)
    truth = tmp_path / "cci_truth.json"
    truth.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )

    result = score_command_outputs(
        command={
            "function": "cell_communication",
            "leaderboard_id": "cci_toy",
            "tool_id": "commot",
            "runtime_tool_id": "commot_lr_coexpression",
            "scorer_inputs": {"truth_json": truth.as_posix()},
            "expected_artifacts": [
                {
                    "artifact_type": "prediction",
                    "relative_path": "csv/cell_communication.csv",
                    "validator": "cci_interaction_table",
                },
                {
                    "artifact_type": "metrics",
                    "relative_path": "metrics/cci_metrics.v1.json",
                    "validator": "cci_f1_precision_recall_metrics",
                },
            ],
        },
        out_dir=out_dir,
    )

    assert result.status == "unsupported_prediction_schema"
    assert "pathway-level" in result.error
    assert not (out_dir / "metrics" / "cci_metrics.v1.json").exists()
