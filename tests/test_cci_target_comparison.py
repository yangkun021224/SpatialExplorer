from __future__ import annotations

import json
import subprocess
from pathlib import Path

from spatial_explorer.core5.cci_target_comparison import build_cci_target_comparison


def _write_json(path: Path, payload: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def test_cci_target_comparison_summarizes_claim_ready_dlpfc_gaps(tmp_path):
    root = tmp_path
    trial_root = root / "data/derived/_audits/cell_communication_trials"
    _write_json(
        trial_root / "cci_dlpfc_s36b_spacci_full4_summary_20260605.v1.json",
        {
            "schema_version": "cci_dlpfc_s36b_spacci_full4_summary.v1",
            "status": "claim_ready_below_spacci_targets",
            "dataset_scope": "DLPFC_S36B",
            "tool": "SpaCCI",
            "dataset_level_target": {
                "target_id": "cci_dlpfc_s36b_spacci_avg_f1",
                "target_value": 0.492,
            },
            "aggregate_scores": {
                "n_slices": 4,
                "avg_f1": 0.4,
                "avg_precision": 1.0,
                "avg_recall": 0.25,
                "avg_f1_gap": -0.092,
                "beats_dataset_level_target": False,
                "slice_targets_met_count": 0,
                "slice_targets_missed_count": 4,
            },
            "slices": [
                {
                    "dataset_id": "151507",
                    "target": {"target_value": 0.49},
                    "score": {"f1": 0.4, "target_f1_gap": -0.09, "beats_target": False},
                }
            ],
        },
    )
    _write_json(
        trial_root / "cci_dlpfc_s36b_cellphonedb_full4_summary_20260605.v1.json",
        {
            "schema_version": "cci_dlpfc_s36b_cellphonedb_full4_summary.v1",
            "status": "claim_ready_below_cellphonedb_v3_targets_alias_aware",
            "dataset_scope": "DLPFC_S36B",
            "tool": "CellPhoneDB_v3",
            "dataset_level_target": {
                "target_id": "cci_dlpfc_s36b_cellphonedb_v3_avg_f1",
                "target_value": 0.494,
            },
            "aggregate_scores": {
                "n_slices": 4,
                "unified_alias_aware_avg_f1": 0.35294117647058826,
                "strict_native_pathway_text_avg_f1": 0.2647058823529412,
                "unified_alias_aware_avg_f1_gap": -0.14105882352941174,
                "unified_alias_aware_beats_dataset_level_target": False,
                "slice_targets_met_count": 0,
                "slice_targets_missed_count": 4,
            },
            "slices": [
                {
                    "dataset_id": "151507",
                    "target": {"target_value": 0.48},
                    "unified_alias_aware_score": {
                        "f1": 0.35294117647058826,
                        "target_f1_gap": -0.12705882352941172,
                        "beats_target": False,
                    },
                    "strict_native_pathway_text_score": {"f1": 0.0},
                }
            ],
        },
    )

    payload = build_cci_target_comparison(root)

    assert payload["schema_version"] == "cell_communication_target_comparison.v1"
    assert payload["status"] == "claim_ready_below_paper_targets"
    assert payload["summary"]["claim_ready_tool_count"] == 2
    assert payload["summary"]["tools_beating_dataset_target_count"] == 0
    rows = {row["tool"]: row for row in payload["rows"]}
    assert rows["SpaCCI"]["score_mode"] == "paper_aligned_native"
    assert rows["SpaCCI"]["avg_f1"] == 0.4
    assert rows["SpaCCI"]["avg_f1_gap"] == -0.092
    assert rows["CellPhoneDB_v3"]["score_mode"] == "unified_alias_aware"
    assert rows["CellPhoneDB_v3"]["avg_f1_gap"] == -0.14105882352941174
    assert rows["CellPhoneDB_v3"]["strict_native_pathway_text_avg_f1"] == 0.2647058823529412
    assert all(row["claim_ready"] for row in payload["slice_rows"])
    assert all(not row["beats_target"] for row in payload["slice_rows"])


def test_cci_target_comparison_script_writes_json_and_markdown(tmp_path):
    trial_root = tmp_path / "data/derived/_audits/cell_communication_trials"
    _write_json(
        trial_root / "cci_dlpfc_s36b_spacci_full4_summary_20260605.v1.json",
        {
            "dataset_scope": "DLPFC_S36B",
            "tool": "SpaCCI",
            "dataset_level_target": {"target_id": "spacci_avg", "target_value": 0.5},
            "aggregate_scores": {
                "n_slices": 1,
                "avg_f1": 0.4,
                "avg_f1_gap": -0.1,
                "beats_dataset_level_target": False,
                "slice_targets_met_count": 0,
                "slice_targets_missed_count": 1,
            },
            "slices": [],
        },
    )
    out_json = tmp_path / "comparison.json"
    out_md = tmp_path / "comparison.md"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/build_cci_target_comparison.py",
            "--root",
            tmp_path.as_posix(),
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    markdown = out_md.read_text(encoding="utf-8")
    assert "status=claim_ready_below_paper_targets tools=1 beating=0" in completed.stdout
    assert payload["summary"]["claim_ready_tool_count"] == 1
    assert "CCI Target Comparison" in markdown
    assert "below paper target" in markdown
