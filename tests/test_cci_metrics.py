import json
import subprocess
from pathlib import Path

import pandas as pd

from spatial_explorer.core5.cci_metrics import (
    build_native_pathway_predictions_from_lr,
    build_proxy_pathway_predictions_from_lr,
    extract_cci_benchmark_baselines,
    extract_pathway_truth,
    score_lr_pathway_recovery,
    score_native_lr_topk_stability,
    score_pathway_f1,
)
from scripts.run_cci_native_trial import (
    _cellphonedb_metadata_columns_from_config,
    _cellphonedb_settings_from_config,
    _paper_aligned_execution_gate,
    _spacci_settings_from_config,
    _summary_method_identity,
)


def test_extract_cci_benchmark_baselines(tmp_path):
    xlsx = tmp_path / "metrics.xlsx"
    with pd.ExcelWriter(xlsx) as writer:
        pd.DataFrame(
            {
                "Rank": [1],
                "Method": ["COMMOT"],
                "Avg F1": [0.72],
                "Status": ["ready"],
            }
        ).to_excel(writer, sheet_name="IPMN_Fig3B", index=False)

    out = extract_cci_benchmark_baselines(metrics_xlsx=xlsx, out_json=tmp_path / "baselines.json")

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "cell_communication_baselines.v1"
    assert payload["datasets"]["IPMN_Fig3B"][0]["method"] == "COMMOT"
    assert payload["datasets"]["IPMN_Fig3B"][0]["Avg_F1"] == 0.72


def test_extract_pathway_truth(tmp_path):
    xlsx = tmp_path / "truth.xlsx"
    with pd.ExcelWriter(xlsx) as writer:
        pd.DataFrame(
            {
                "ID": ["hsa04060", "hsa00010"],
                "Description": ["Cytokine receptor", "Glycolysis"],
                "Indicator": ["YES", "No"],
            }
        ).to_excel(writer, sheet_name="Table S1", index=False)

    out = extract_pathway_truth(moesm_xlsx=xlsx, sheet_name="Table S1", out_json=tmp_path / "truth.json")

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert payload["schema_version"] == "cell_communication_pathway_truth.v1"
    assert payload["positive_count"] == 1


def test_score_lr_pathway_recovery_maps_interactions_to_truth(tmp_path):
    cci_csv = tmp_path / "cci.csv"
    truth_json = tmp_path / "truth.json"
    out_json = tmp_path / "metrics.json"
    pd.DataFrame(
        {
            "ligand": ["TGFB1", "EGFR", "COL1A1"],
            "receptor": ["TGFBR2", "EGF", "COL1A2"],
            "coexpression_score": [3.0, 2.0, 1.0],
        }
    ).to_csv(cci_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                    {"pathway_id": "hsa04010", "description": "MAPK signaling", "is_positive": True},
                    {"pathway_id": "hsa00010", "description": "Glycolysis", "is_positive": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = score_lr_pathway_recovery(
        cci_csv=cci_csv,
        pathway_truth_json=truth_json,
        out_json=out_json,
        top_k=2,
    )

    assert payload["schema_version"] == "cell_communication_lr_pathway_recovery.v1"
    assert payload["evidence_level"] == "proxy"
    assert payload["not_benchmark_pathway_f1"] is True
    assert payload["tp"] == 2
    assert payload["fp"] == 0
    assert payload["f1"] == 1.0
    assert json.loads(out_json.read_text(encoding="utf-8"))["recall"] == 1.0


def test_score_pathway_f1_scores_binary_pathway_predictions(tmp_path):
    prediction_csv = tmp_path / "pathway_predictions.csv"
    truth_json = tmp_path / "truth.json"
    pd.DataFrame(
        {
            "pathway_id": ["hsa04350", "hsa04010", "hsa00010"],
            "predicted_positive": [True, True, False],
            "paper_aligned": [True, True, True],
            "paper_aligned_dataset_id": ["table_test", "table_test", "table_test"],
            "paper_aligned_method_config_present": [True, True, True],
        }
    ).to_csv(prediction_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "sheet_name": "Table Test",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                    {"pathway_id": "hsa04010", "description": "MAPK signaling", "is_positive": False},
                    {"pathway_id": "hsa00010", "description": "Glycolysis", "is_positive": False},
                    {"pathway_id": "hsa04060", "description": "Cytokine receptor", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = score_pathway_f1(prediction_csv=prediction_csv, pathway_truth_json=truth_json)

    assert payload["schema_version"] == "cell_communication_pathway_f1.v1"
    assert payload["evidence_level"] == "benchmark_pathway_f1"
    assert payload["not_lr_proxy"] is True
    assert payload["benchmark_claim_ready"] is True
    assert payload["paper_aligned"] is True
    assert payload["claim_gate"]["dataset_id_present"] is True
    assert payload["claim_gate"]["method_config_present"] is True
    assert payload["tp"] == 1
    assert payload["fp"] == 1
    assert payload["fn"] == 1
    assert payload["tn"] == 1
    assert payload["precision"] == 0.5
    assert payload["recall"] == 0.5
    assert payload["f1"] == 0.5


def test_score_pathway_f1_requires_explicit_paper_aligned_gate(tmp_path):
    prediction_csv = tmp_path / "pathway_predictions.csv"
    truth_json = tmp_path / "truth.json"
    pd.DataFrame(
        {
            "pathway_id": ["hsa04350"],
            "predicted_positive": [True],
        }
    ).to_csv(prediction_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = score_pathway_f1(prediction_csv=prediction_csv, pathway_truth_json=truth_json)

    assert payload["f1"] == 1.0
    assert payload["paper_aligned"] is False
    assert payload["benchmark_claim_ready"] is False
    assert payload["claim_gate"]["passed"] is False


def test_score_pathway_f1_supports_score_threshold_and_description_match(tmp_path):
    prediction_csv = tmp_path / "pathway_predictions.csv"
    truth_json = tmp_path / "truth.json"
    out_json = tmp_path / "pathway_f1.json"
    pd.DataFrame(
        {
            "pathway": ["TGF beta signaling", "MAPK signaling", "Glycolysis"],
            "score": [0.9, 0.2, 0.7],
        }
    ).to_csv(prediction_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "sheet_name": "Table Test",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                    {"pathway_id": "hsa04010", "description": "MAPK signaling", "is_positive": False},
                    {"pathway_id": "hsa00010", "description": "Glycolysis", "is_positive": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = score_pathway_f1(
        prediction_csv=prediction_csv,
        pathway_truth_json=truth_json,
        out_json=out_json,
        score_threshold=0.5,
    )

    assert payload["tp"] == 1
    assert payload["fp"] == 1
    assert payload["fn"] == 0
    assert payload["f1"] == 2 / 3
    assert json.loads(out_json.read_text(encoding="utf-8"))["score_threshold"] == 0.5


def test_score_cci_pathway_f1_cli_writes_metrics(tmp_path):
    prediction_csv = tmp_path / "pathway_predictions.csv"
    truth_json = tmp_path / "truth.json"
    out_json = tmp_path / "metrics.json"
    pd.DataFrame({"pathway_id": ["hsa04350"], "predicted_positive": [True]}).to_csv(
        prediction_csv, index=False
    )
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/score_cci_pathway_f1.py",
            "--prediction-csv",
            prediction_csv.as_posix(),
            "--truth-json",
            truth_json.as_posix(),
            "--out-json",
            out_json.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "f1=1.000000" in completed.stdout
    assert json.loads(out_json.read_text(encoding="utf-8"))["schema_version"] == "cell_communication_pathway_f1.v1"


def test_score_cci_pathway_f1_cli_rejects_missing_prediction(tmp_path):
    truth_json = tmp_path / "truth.json"
    truth_json.write_text(json.dumps({"pathways": []}), encoding="utf-8")
    out_json = tmp_path / "metrics.json"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/score_cci_pathway_f1.py",
            "--prediction-csv",
            (tmp_path / "missing.csv").as_posix(),
            "--truth-json",
            truth_json.as_posix(),
            "--out-json",
            out_json.as_posix(),
        ],
        text=True,
        capture_output=True,
    )

    assert completed.returncode != 0
    assert "prediction CSV does not exist" in completed.stderr
    assert not out_json.exists()


def test_cellphonedb_metadata_columns_from_method_config_preserves_protocol_order():
    config = {
        "drop_columns": ["x", "y", "cell"],
        "input_preprocessing": {
            "drop_columns": [
                "cell_type",
                "Excitatory_neurons",
                "Astrocyte",
                "Endothelial_cells",
            ]
        },
        "cellphonedb": {
            "metadata_columns": "Astrocyte,custom_score",
        },
    }

    assert _cellphonedb_metadata_columns_from_config(config) == [
        "x",
        "y",
        "cell",
        "cell_type",
        "Excitatory_neurons",
        "Astrocyte",
        "Endothelial_cells",
        "custom_score",
    ]


def test_cellphonedb_settings_from_method_config_drive_paper_aligned_runner_values():
    config = {
        "cellphonedb": {
            "iterations": 1000,
            "threshold": 0.1,
            "threads": 5,
            "debug_seed": 42,
            "result_precision": 3,
            "pvalue": 0.05,
            "separator": "|",
            "score_interactions": True,
            "debug": False,
        }
    }

    assert _cellphonedb_settings_from_config(config) == {
        "iterations": 1000,
        "threshold": 0.1,
        "threads": 5,
        "debug_seed": 42,
        "pvalue": 0.05,
        "separator": "|",
        "score_interactions": True,
    }


def test_spacci_settings_from_method_config_drive_runtime_values():
    config = {
        "spacci": {
            "species": "Human",
            "database": "CellPhoneDB",
            "percentage": 0.0,
            "pvalue": 0.05,
            "analysis_scale": "global",
            "timeout_seconds": 3600,
            "debug": False,
        }
    }

    assert _spacci_settings_from_config(config) == {
        "species": "Human",
        "database": "CellPhoneDB",
        "percentage": 0.0,
        "pvalue": 0.05,
        "timeout_seconds": 3600,
    }


def test_summary_method_identity_prefers_adapter_payload_values():
    identity = _summary_method_identity(
        cli_database="CellChat",
        cli_species="Human",
        adapter_payload={
            "tool": "spacci_global_pvalue",
            "database": "CellPhoneDB",
            "species": "Human",
        },
    )

    assert identity == {"database": "CellPhoneDB", "species": "Human"}


def test_summary_method_identity_falls_back_to_cli_values_without_adapter_payload():
    identity = _summary_method_identity(
        cli_database="CellChat",
        cli_species="human",
        adapter_payload=None,
    )

    assert identity == {"database": "CellChat", "species": "human"}


def test_paper_aligned_execution_gate_blocks_bounded_adapter_prefights():
    gate = _paper_aligned_execution_gate(
        requested_paper_aligned=True,
        lr_csv_provided=False,
        max_cells=20,
        max_lr_pairs=5,
        adapter_payload={
            "tool": "cellphonedb_statistical",
            "iterations": 1000,
            "generic_pvalue_exposed": True,
        },
        method_config={"cellphonedb": {"iterations": 1000}},
    )

    assert gate["passed"] is False
    assert "max_cells_limits_observations" in gate["reasons"]
    assert "max_lr_pairs_limits_interactions" in gate["reasons"]


def test_paper_aligned_execution_gate_allows_full_cellphonedb_adapter_run():
    gate = _paper_aligned_execution_gate(
        requested_paper_aligned=True,
        lr_csv_provided=False,
        max_cells=0,
        max_lr_pairs=0,
        adapter_payload={
            "tool": "cellphonedb_statistical",
            "iterations": 1000,
            "generic_pvalue_exposed": True,
        },
        method_config={"cellphonedb": {"iterations": 1000}},
    )

    assert gate["passed"] is True
    assert gate["reasons"] == []


def test_paper_aligned_execution_gate_allows_full_spacci_adapter_run():
    gate = _paper_aligned_execution_gate(
        requested_paper_aligned=True,
        lr_csv_provided=False,
        max_cells=0,
        max_lr_pairs=0,
        adapter_payload={
            "tool": "spacci_global_pvalue",
            "generic_pvalue_exposed": True,
        },
        method_config={"spacci": {"analysis_scale": "global"}},
    )

    assert gate["passed"] is True
    assert gate["reasons"] == []


def test_paper_aligned_execution_gate_rejects_spacci_without_generic_pvalue():
    gate = _paper_aligned_execution_gate(
        requested_paper_aligned=True,
        lr_csv_provided=False,
        max_cells=0,
        max_lr_pairs=0,
        adapter_payload={
            "tool": "spacci_global_pvalue",
            "generic_pvalue_exposed": False,
        },
        method_config={"spacci": {"analysis_scale": "global"}},
    )

    assert gate["passed"] is False
    assert "spacci_generic_pvalue_not_exposed" in gate["reasons"]


def test_build_proxy_pathway_predictions_from_lr_marks_non_benchmark_output(tmp_path):
    cci_csv = tmp_path / "cci.csv"
    truth_json = tmp_path / "truth.json"
    out_csv = tmp_path / "proxy_predictions.csv"
    out_json = tmp_path / "proxy_predictions.json"
    pd.DataFrame(
        {
            "ligand": ["TGFB1", "EGFR"],
            "receptor": ["TGFBR1", "EGF"],
            "coexpression_score": [2.0, 1.0],
        }
    ).to_csv(cci_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                    {"pathway_id": "hsa04010", "description": "MAPK signaling", "is_positive": True},
                    {"pathway_id": "hsa00010", "description": "Glycolysis", "is_positive": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = build_proxy_pathway_predictions_from_lr(
        cci_csv=cci_csv,
        pathway_truth_json=truth_json,
        out_csv=out_csv,
        out_json=out_json,
        top_k=2,
    )

    assert payload["schema_version"] == "cell_communication_proxy_pathway_prediction.v1"
    assert payload["evidence_level"] == "proxy_derived_pathway_prediction"
    assert payload["not_benchmark_method_output"] is True
    rows = pd.read_csv(out_csv)
    assert set(rows["prediction_evidence_level"]) == {"proxy_derived_pathway_prediction"}
    assert rows["not_benchmark_method_output"].all()
    assert rows.loc[rows["pathway_id"] == "hsa04350", "predicted_positive"].iloc[0]

    scored = score_pathway_f1(prediction_csv=out_csv, pathway_truth_json=truth_json)
    assert scored["prediction_evidence_level"] == "proxy_derived_pathway_prediction"
    assert scored["not_benchmark_method_output"] is True
    assert scored["benchmark_claim_ready"] is False


def test_build_native_pathway_predictions_from_lr_uses_pvalue_filter_and_is_claim_ready(tmp_path):
    lr_csv = tmp_path / "native_lr.csv"
    truth_json = tmp_path / "truth.json"
    out_csv = tmp_path / "native_predictions.csv"
    out_json = tmp_path / "native_predictions.json"
    pd.DataFrame(
        {
            "ligand": ["TGFB1", "EGF", "BAD"],
            "receptor": ["TGFBR1", "EGFR", "PAIR"],
            "pathway": ["TGF-beta signaling", "MAPK signaling", "Glycolysis"],
            "pvalue": [0.01, 0.2, 0.001],
            "score": [5.0, 2.0, 1.0],
        }
    ).to_csv(lr_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                    {"pathway_id": "hsa04010", "description": "MAPK signaling", "is_positive": True},
                    {"pathway_id": "hsa00010", "description": "Glycolysis", "is_positive": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = build_native_pathway_predictions_from_lr(
        lr_csv=lr_csv,
        pathway_truth_json=truth_json,
        out_csv=out_csv,
        out_json=out_json,
        pvalue_threshold=0.05,
        paper_aligned=True,
        dataset_id="table_test",
        method_config={"iterations": 1000, "significance": "pvalue<=0.05"},
    )

    assert payload["schema_version"] == "cell_communication_native_pathway_prediction.v1"
    assert payload["benchmark_claim_ready"] is True
    assert payload["not_benchmark_method_output"] is False
    assert payload["paper_aligned"] is True
    assert payload["dataset_id"] == "table_test"
    rows = pd.read_csv(out_csv)
    assert set(rows["prediction_evidence_level"]) == {"paper_aligned_native_method_pathway_enrichment"}
    assert rows["paper_aligned"].all()
    assert not rows["not_benchmark_method_output"].any()
    assert rows.loc[rows["description"] == "TGF-beta signaling", "predicted_positive"].iloc[0]
    assert not rows.loc[rows["description"] == "MAPK signaling", "predicted_positive"].iloc[0]
    scored = score_pathway_f1(prediction_csv=out_csv, pathway_truth_json=truth_json)
    assert scored["benchmark_claim_ready"] is True
    assert scored["tp"] == 1
    assert scored["fp"] == 1
    assert scored["fn"] == 1


def test_build_native_pathway_predictions_marks_bounded_method_config_not_claim_ready(tmp_path):
    lr_csv = tmp_path / "native_lr.csv"
    truth_json = tmp_path / "truth.json"
    out_csv = tmp_path / "native_predictions.csv"
    pd.DataFrame(
        {
            "ligand": ["TGFB1"],
            "receptor": ["TGFBR1"],
            "pathway": ["TGF-beta signaling"],
            "pvalue": [0.01],
            "score": [5.0],
        }
    ).to_csv(lr_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = build_native_pathway_predictions_from_lr(
        lr_csv=lr_csv,
        pathway_truth_json=truth_json,
        out_csv=out_csv,
        pvalue_threshold=0.05,
        paper_aligned=True,
        dataset_id="table_test",
        method_config={
            "spacci": {
                "analysis_scale": "global",
                "max_cells_for_bounded_parserfix_rerun": 96,
            }
        },
    )

    assert payload["benchmark_claim_ready"] is False
    assert payload["claim_gate"]["bounded_method_config"] is True
    assert "bounded_method_config" in payload["claim_gate"]["blocked_reasons"]
    rows = pd.read_csv(out_csv)
    assert rows["not_benchmark_method_output"].all()
    scored = score_pathway_f1(prediction_csv=out_csv, pathway_truth_json=truth_json)
    assert scored["benchmark_claim_ready"] is False
    assert scored["claim_gate"]["not_benchmark_method_output"] is True


def test_build_native_pathway_predictions_maps_cellphonedb_pathway_aliases(tmp_path):
    lr_csv = tmp_path / "cellphonedb_lr.csv"
    truth_json = tmp_path / "truth.json"
    out_csv = tmp_path / "predictions.csv"
    out_json = tmp_path / "predictions.json"
    pd.DataFrame(
        {
            "ligand": ["GABA", "Glutamate", "WNT5A", "L1CAM"],
            "receptor": ["GABBR1", "GRIA2", "FZD1", "L1CAM"],
            "pathway": [
                "Signaling by GABA",
                "Signaling by Glutamate",
                "Signaling by WNT",
                "Adhesion by L1CAM",
            ],
            "pvalue": [0.001, 0.002, 0.003, 0.004],
            "score": [10.0, 9.0, 8.0, 7.0],
        }
    ).to_csv(lr_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04727", "description": "GABAergic synapse", "is_positive": True},
                    {"pathway_id": "hsa04724", "description": "Glutamatergic synapse", "is_positive": True},
                    {"pathway_id": "hsa04310", "description": "Wnt signaling pathway", "is_positive": True},
                    {"pathway_id": "hsa04514", "description": "Cell adhesion molecules", "is_positive": True},
                    {"pathway_id": "hsa00010", "description": "Glycolysis", "is_positive": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = build_native_pathway_predictions_from_lr(
        lr_csv=lr_csv,
        pathway_truth_json=truth_json,
        out_csv=out_csv,
        out_json=out_json,
        pvalue_threshold=0.05,
        paper_aligned=True,
        dataset_id="151507",
        method_config={"cellphonedb": {"iterations": 1000}},
    )

    assert payload["benchmark_claim_ready"] is True
    rows = pd.read_csv(out_csv)
    positives = rows[rows["predicted_positive"]]
    assert set(positives["description"]) == {
        "GABAergic synapse",
        "Glutamatergic synapse",
        "Wnt signaling pathway",
        "Cell adhesion molecules",
    }
    assert all(str(value).startswith("alias:") for value in positives["pathway_match_rules"])
    scored = score_pathway_f1(prediction_csv=out_csv, pathway_truth_json=truth_json)
    assert scored["benchmark_claim_ready"] is True
    assert scored["f1"] == 1.0


def test_build_native_pathway_predictions_from_lr_pvalue_without_paper_alignment_is_not_claim_ready(tmp_path):
    lr_csv = tmp_path / "native_lr.csv"
    truth_json = tmp_path / "truth.json"
    out_csv = tmp_path / "native_predictions.csv"
    pd.DataFrame(
        {
            "ligand": ["TGFB1"],
            "receptor": ["TGFBR1"],
            "pathway": ["TGF-beta signaling"],
            "pvalue": [0.01],
            "score": [5.0],
        }
    ).to_csv(lr_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = build_native_pathway_predictions_from_lr(
        lr_csv=lr_csv,
        pathway_truth_json=truth_json,
        out_csv=out_csv,
        pvalue_threshold=0.05,
    )

    assert payload["benchmark_claim_ready"] is False
    assert payload["claim_gate"]["has_statistical_filter"] is True
    assert payload["claim_gate"]["paper_aligned"] is False
    rows = pd.read_csv(out_csv)
    assert rows["not_benchmark_method_output"].all()
    scored = score_pathway_f1(prediction_csv=out_csv, pathway_truth_json=truth_json)
    assert scored["f1"] == 1.0
    assert scored["benchmark_claim_ready"] is False


def test_build_native_pathway_predictions_from_lr_score_only_is_not_claim_ready(tmp_path):
    lr_csv = tmp_path / "native_lr.csv"
    truth_json = tmp_path / "truth.json"
    out_csv = tmp_path / "native_predictions.csv"
    pd.DataFrame(
        {
            "ligand": ["TGFB1"],
            "receptor": ["TGFBR1"],
            "pathway": ["TGFb"],
            "score": [5.0],
        }
    ).to_csv(lr_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = build_native_pathway_predictions_from_lr(
        lr_csv=lr_csv,
        pathway_truth_json=truth_json,
        out_csv=out_csv,
        top_k=1,
    )

    assert payload["benchmark_claim_ready"] is False
    rows = pd.read_csv(out_csv)
    assert rows["not_benchmark_method_output"].all()
    assert rows.loc[0, "predicted_positive"]
    scored = score_pathway_f1(prediction_csv=out_csv, pathway_truth_json=truth_json)
    assert scored["benchmark_claim_ready"] is False
    assert scored["prediction_evidence_level"] == "native_method_pathway_enrichment"


def test_score_native_lr_topk_stability_is_bounded_not_claim_ready(tmp_path):
    lr_csv = tmp_path / "native_lr.csv"
    truth_json = tmp_path / "truth.json"
    out_csv = tmp_path / "native_topk_stability.csv"
    out_json = tmp_path / "native_topk_stability.json"
    pd.DataFrame(
        {
            "ligand": ["TGFB1", "EGF", "BAD"],
            "receptor": ["TGFBR1", "EGFR", "PAIR"],
            "pathway": ["TGFb", "MAPK signaling", "Glycolysis"],
            "score": [5.0, 3.0, 1.0],
        }
    ).to_csv(lr_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                    {"pathway_id": "hsa04010", "description": "MAPK signaling", "is_positive": True},
                    {"pathway_id": "hsa00010", "description": "Glycolysis", "is_positive": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = score_native_lr_topk_stability(
        lr_csv=lr_csv,
        pathway_truth_json=truth_json,
        out_csv=out_csv,
        out_json=out_json,
        top_k_values=(1, 2, 3),
        min_presence_fraction=2 / 3,
    )

    assert payload["schema_version"] == "cell_communication_native_topk_stability.v1"
    assert payload["not_significance_test"] is True
    assert payload["benchmark_claim_ready"] is False
    assert payload["n_stable_positive"] == 2
    assert payload["n_stable_true_positive"] == 2
    assert payload["n_stable_positive_unique_pathways"] == 2
    assert payload["n_stable_true_positive_unique_pathways"] == 2
    assert payload["stable_positive_unique_truth_recall"] == 1.0
    rows = pd.read_csv(out_csv)
    tgf = rows.loc[rows["description"] == "TGF-beta signaling"].iloc[0]
    mapk = rows.loc[rows["description"] == "MAPK signaling"].iloc[0]
    glycolysis = rows.loc[rows["description"] == "Glycolysis"].iloc[0]
    assert tgf["stable_positive"]
    assert tgf["first_seen_top_k"] == 1
    assert mapk["stable_positive"]
    assert not glycolysis["stable_positive"]
    assert json.loads(out_json.read_text(encoding="utf-8"))["not_benchmark_method_output"] is True


def test_run_cci_native_trial_cli_scores_lr_csv(tmp_path):
    lr_csv = tmp_path / "native_lr.csv"
    truth_json = tmp_path / "truth.json"
    out_dir = tmp_path / "trial"
    pd.DataFrame(
        {
            "ligand": ["TGFB1"],
            "receptor": ["TGFBR1"],
            "pathway": ["TGF-beta signaling"],
            "pvalue": [0.01],
            "score": [5.0],
        }
    ).to_csv(lr_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/run_cci_native_trial.py",
            "--lr-csv",
            lr_csv.as_posix(),
            "--truth-json",
            truth_json.as_posix(),
            "--out-dir",
            out_dir.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "f1=1.000000" in completed.stdout
    summary = json.loads((out_dir / "cci_native_trial_summary.v1.json").read_text(encoding="utf-8"))
    assert summary["benchmark_claim_ready"] is False
    assert summary["claim_gate"]["paper_aligned_input"] is False
    assert summary["f1"] == 1.0


def test_run_cci_native_trial_cli_claim_ready_requires_paper_aligned_flag(tmp_path):
    lr_csv = tmp_path / "native_lr.csv"
    truth_json = tmp_path / "truth.json"
    out_dir = tmp_path / "trial"
    config_json = tmp_path / "method_config.json"
    pd.DataFrame(
        {
            "ligand": ["TGFB1"],
            "receptor": ["TGFBR1"],
            "pathway": ["TGF-beta signaling"],
            "pvalue": [0.01],
            "score": [5.0],
        }
    ).to_csv(lr_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                ],
            }
        ),
        encoding="utf-8",
    )
    config_json.write_text(json.dumps({"iterations": 1000, "significance": "pvalue<=0.05"}), encoding="utf-8")

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/run_cci_native_trial.py",
            "--lr-csv",
            lr_csv.as_posix(),
            "--truth-json",
            truth_json.as_posix(),
            "--out-dir",
            out_dir.as_posix(),
            "--dataset-id",
            "table_test",
            "--paper-aligned",
            "--method-config-json",
            config_json.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "claim_ready=True" in completed.stdout
    summary = json.loads((out_dir / "cci_native_trial_summary.v1.json").read_text(encoding="utf-8"))
    assert summary["benchmark_claim_ready"] is True
    assert summary["paper_aligned"] is True
    assert summary["dataset_id"] == "table_test"
    assert summary["claim_gate"]["passed"] is True


def test_run_cci_native_trial_cli_writes_optional_topk_stability(tmp_path):
    lr_csv = tmp_path / "native_lr.csv"
    truth_json = tmp_path / "truth.json"
    out_dir = tmp_path / "trial"
    pd.DataFrame(
        {
            "ligand": ["TGFB1", "EGF"],
            "receptor": ["TGFBR1", "EGFR"],
            "pathway": ["TGF-beta signaling", "MAPK signaling"],
            "score": [5.0, 2.0],
        }
    ).to_csv(lr_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                    {"pathway_id": "hsa04010", "description": "MAPK signaling", "is_positive": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/run_cci_native_trial.py",
            "--lr-csv",
            lr_csv.as_posix(),
            "--truth-json",
            truth_json.as_posix(),
            "--out-dir",
            out_dir.as_posix(),
            "--top-k",
            "2",
            "--stability-top-k-grid",
            "1,2",
            "--stability-min-presence-fraction",
            "1.0",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    summary = json.loads((out_dir / "cci_native_trial_summary.v1.json").read_text(encoding="utf-8"))
    assert summary["benchmark_claim_ready"] is False
    assert summary["topk_stability_json"].endswith("native_topk_stability.v1.json")
    assert summary["topk_stability_benchmark_claim_ready"] is False
    assert summary["topk_stability_n_stable_positive_unique_pathways"] == 1
    stability = json.loads((out_dir / "native_topk_stability.v1.json").read_text(encoding="utf-8"))
    assert stability["top_k_values"] == [1, 2]
    assert stability["n_stable_positive"] == 1
    assert stability["n_stable_positive_unique_pathways"] == 1


def test_real_cci_pathway_truth_tables_are_extracted_from_resource_workbook():
    expected = {
        "table_s1_pathway_truth.v1.json": ("Table S1", 18, 18),
        "table_s2_pathway_truth.v1.json": ("Table S2", 107, 28),
        "table_s3_pathway_truth.v1.json": ("Table S3", 132, 33),
        "table_s4_pathway_truth.v1.json": ("Table S4", 133, 57),
    }

    for filename, (sheet_name, pathway_count, positive_count) in expected.items():
        payload = json.loads(
            (Path("data/derived/_audits/cell_communication_trials") / filename).read_text(
                encoding="utf-8"
            )
        )
        assert payload["source_xlsx"] == (
            "data/functions/cci/paper/"
            "13059_2026_4063_MOESM2_ESM.xlsx"
        )
        assert payload["sheet_name"] == sheet_name
        assert payload["pathway_count"] == pathway_count
        assert payload["positive_count"] == positive_count


def test_native_path_credits_pathway_via_lr_family_crosswalk(tmp_path):
    """Regression for the native-path crosswalk bug (CCI recall floor).

    COMMOT/SpaCCI report CellChatDB pathway names ('CXCL', 'EGF') that differ from the KEGG
    truth names ('Cytokine-receptor', 'MAPK signaling'). The Benchmarking-CCI truth also lists
    downstream/intracellular KEGG pathways (MAPK, PI3K-Akt) that LR methods credit via upstream
    receptors. Before the fix the native path only matched literal names -> missed ~half the truth
    (recall ~0.28). After applying the curated _LR_PATHWAY_RULES crosswalk it credits them.
    """
    lr = tmp_path / "lr.csv"
    pd.DataFrame([
        {"ligand": "CXCL12", "receptor": "CXCR4", "pathway": "CXCL", "score": 5.0},
        {"ligand": "EGF", "receptor": "EGFR", "pathway": "EGF", "score": 4.0},
    ]).to_csv(lr, index=False)
    truth = tmp_path / "truth.json"
    truth.write_text(json.dumps({"pathways": [
        {"pathway_id": "hsa04060", "description": "Cytokine-receptor", "is_positive": True},
        {"pathway_id": "hsa04010", "description": "MAPK signaling", "is_positive": True},
        {"pathway_id": "hsa04151", "description": "PI3K-Akt signaling", "is_positive": True},
        {"pathway_id": "hsa99999", "description": "Photosynthesis", "is_positive": True},
    ]}), encoding="utf-8")
    out = tmp_path / "pred.csv"
    build_native_pathway_predictions_from_lr(lr_csv=lr, pathway_truth_json=truth, out_csv=out)
    pred = pd.read_csv(out).drop_duplicates("pathway_id").set_index("pathway_id")
    assert bool(pred.loc["hsa04060", "predicted_positive"]), "CXCL must credit Cytokine-receptor"
    assert bool(pred.loc["hsa04010", "predicted_positive"]), "EGF must credit MAPK (downstream)"
    assert bool(pred.loc["hsa04151", "predicted_positive"]), "EGF must credit PI3K-Akt (downstream)"
    # honest: an unrelated pathway with no LR support stays negative (no blanket crediting)
    assert not bool(pred.loc["hsa99999", "predicted_positive"]), "no LR family -> must stay negative"


# ── paper-aligned false positives (docs/tier2/prereg/cci_scorer_alignment_20260923.md) ──


def _write_truth(path, rows):
    path.write_text(json.dumps({"schema_version": "cell_communication_pathway_truth.v1",
                                "sheet_name": "Table Test", "pathways": rows}), encoding="utf-8")


def test_a_predicted_pathway_the_table_does_not_list_is_a_false_positive(tmp_path):
    """Benchmarking-CCI eq. 1: FP = predicted pathways lacking literature support. A table
    of supported pathways only (Table S1) used to leave precision at 1.0 whatever was predicted."""
    prediction_csv = tmp_path / "pred.csv"
    truth_json = tmp_path / "truth.json"
    pd.DataFrame({"pathway_id": ["hsa04350", "hsa04910", "hsa05200"],
                  "predicted_positive": [True, True, True]}).to_csv(prediction_csv, index=False)
    _write_truth(truth_json, [
        {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "indicator": "YES", "is_positive": True},
        {"pathway_id": "hsa04010", "description": "MAPK signaling", "indicator": "YES", "is_positive": True},
    ])

    payload = score_pathway_f1(prediction_csv=prediction_csv, pathway_truth_json=truth_json)

    assert (payload["tp"], payload["fp"], payload["fn"]) == (1, 2, 1)
    assert payload["fp_unlisted"] == 2
    assert payload["precision"] == 1 / 3


def test_a_pathway_the_table_marks_unknown_counts_neither_way(tmp_path):
    prediction_csv = tmp_path / "pred.csv"
    truth_json = tmp_path / "truth.json"
    pd.DataFrame({"pathway_id": ["hsa04350", "hsa04520", "hsa04920"],
                  "predicted_positive": [True, True, True]}).to_csv(prediction_csv, index=False)
    _write_truth(truth_json, [
        {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "indicator": "Yes", "is_positive": True},
        {"pathway_id": "hsa04520", "description": "Adherens junction", "indicator": "Unkown", "is_positive": False},
        {"pathway_id": "hsa04920", "description": "Adipocytokine signaling", "indicator": "No", "is_positive": False},
    ])

    payload = score_pathway_f1(prediction_csv=prediction_csv, pathway_truth_json=truth_json)

    # Unknown: excluded; No: false positive; nothing unlisted.
    assert (payload["tp"], payload["fp"], payload["fn"], payload["fp_unlisted"]) == (1, 1, 0, 0)


def test_the_hook_scores_each_ipmn_sample_against_its_own_grade():
    from spatial_explorer.agent_runtime.core8_figures import _CCI_TISSUE_TRUTH

    def pick(name):
        return next((v for k, v in _CCI_TISSUE_TRUTH.items() if k in name), None)

    assert pick("ipmn_lg1_cci") == "table_s1_ipmn_low_grade_pathway_truth.v1.json"
    assert pick("ipmn_hg1_cci") == "table_s1_ipmn_high_grade_pathway_truth.v1.json"
    assert pick("ipmn_pdac3_cci") == "table_s1_ipmn_associated_cancer_pathway_truth.v1.json"
    assert pick("ipmn_unknown_grade") is None


def test_table_s1_splits_into_one_truth_file_per_grade(tmp_path):
    from _artifacts import missing_artifacts

    xlsx = "data/functions/cci/paper/13059_2026_4063_MOESM2_ESM.xlsx"
    if missing_artifacts(xlsx):
        import pytest

        pytest.skip(f"local paper supplement not present: {xlsx}")
    from spatial_explorer.core5.cci_metrics import extract_ipmn_section_truth

    written = extract_ipmn_section_truth(moesm_xlsx=Path(xlsx), out_dir=tmp_path)
    counts = {json.loads(p.read_text())["section"]: json.loads(p.read_text())["pathway_count"] for p in written}
    assert counts == {"IPMN Associated Cancer": 7, "IPMN High Grade": 8, "IPMN Low Grade": 3}


def test_enriched_pathways_outside_the_truth_table_reach_the_scorer():
    """Building prediction rows for the truth universe only dropped every enriched pathway the
    table does not list -- so the scorer never saw them and IPMN precision stayed 1.0."""
    from spatial_explorer.core5.cci_metrics import _kegg_predictions_from_enriched

    truth = [{"pathway_id": "hsa04350", "description": "TGF-beta signaling"},
             {"pathway_id": "hsa04010", "description": "MAPK signaling"}]
    enriched = ["TGF-beta signaling pathway_Homo sapiens_hsa04350",
                "Insulin signaling pathway_Homo sapiens_hsa04910"]

    rows = _kegg_predictions_from_enriched(enriched, truth)

    by_id = {r["pathway_id"]: r["predicted_positive"] for r in rows}
    assert by_id == {"hsa04350": True, "hsa04010": False, "kegg04910": True}


def test_lr_genes_come_from_symbol_columns_when_the_database_names_complexes():
    from spatial_explorer.core5.cci_metrics import _extract_lr_genes

    frame = pd.DataFrame({"ligand": ["Tgfb2"], "receptor": ["TGFbR1_R2"],
                          "ligand_symbol": ["Tgfb2"], "receptor_symbol": ["Tgfbr1, Tgfbr2"]})
    assert _extract_lr_genes(frame) == ["TGFB2", "TGFBR1", "TGFBR2"]
    # a side without a symbol column still falls back to its own name column
    assert _extract_lr_genes(frame.drop(columns=["ligand_symbol"])) == ["TGFB2", "TGFBR1", "TGFBR2"]
