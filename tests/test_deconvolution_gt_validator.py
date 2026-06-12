from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pandas as pd

from spatial_explorer.core5.deconvolution_gt_validator import (
    validate_deconvolution_gt_candidate,
)


def test_deconvolution_gt_candidate_validator_marks_ready_when_truth_aligns(tmp_path):
    prediction_dir = tmp_path / "predictions"
    prediction_dir.mkdir()
    pd.DataFrame(
        {
            "spot": ["s1", "s2"],
            "Type A": [0.8, 0.2],
            "Type B": [0.2, 0.8],
        }
    ).to_csv(prediction_dir / "tool_a.csv", index=False)
    truth_csv = tmp_path / "Out_cell_ratio_1x.csv"
    pd.DataFrame(
        {
            "spot": ["s1", "s2"],
            "Type A": [1.0, 0.0],
            "Type B": [0.0, 1.0],
        }
    ).to_csv(truth_csv, index=False)

    payload = validate_deconvolution_gt_candidate(
        tmp_path,
        truth_csv=truth_csv,
        prediction_dir=prediction_dir,
    )

    assert payload["schema_version"] == "deconvolution_gt_candidate_validation.v1"
    assert payload["status"] == "ready_for_seqfish_jsd_rmse_scoring"
    assert payload["scoring_gate"]["seqfish_jsd_rmse_ready"] is True
    overlap = payload["prediction_summary"]["overlap_with_truth"]
    assert overlap["has_scoring_candidate"] is True
    assert overlap["best_shared_spots"] == 2
    assert overlap["best_shared_cell_types"] == 2


def test_deconvolution_gt_candidate_validator_blocks_schema_mismatch(tmp_path):
    prediction_dir = tmp_path / "predictions"
    prediction_dir.mkdir()
    pd.DataFrame({"spot": ["p1"], "Other": [1.0]}).to_csv(prediction_dir / "tool_a.csv", index=False)
    truth_csv = tmp_path / "Out_cell_ratio_1x.csv"
    pd.DataFrame({"spot": ["s1"], "Type A": [1.0]}).to_csv(truth_csv, index=False)

    payload = validate_deconvolution_gt_candidate(
        tmp_path,
        truth_csv=truth_csv,
        prediction_dir=prediction_dir,
    )

    assert payload["status"] == "blocked_truth_prediction_schema_mismatch"
    assert payload["scoring_gate"]["seqfish_jsd_rmse_ready"] is False


def test_deconvolution_gt_candidate_validator_script_writes_outputs(tmp_path):
    prediction_dir = tmp_path / "predictions"
    prediction_dir.mkdir()
    pd.DataFrame({"spot": ["s1"], "Type A": [1.0]}).to_csv(prediction_dir / "tool_a.csv", index=False)
    truth_csv = tmp_path / "Out_cell_ratio_1x.csv"
    pd.DataFrame({"spot": ["s1"], "Type A": [1.0]}).to_csv(truth_csv, index=False)
    out_json = tmp_path / "validation.json"
    out_md = tmp_path / "validation.md"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/validate_deconvolution_gt_candidate.py",
            "--root",
            tmp_path.as_posix(),
            "--truth-csv",
            truth_csv.as_posix(),
            "--prediction-dir",
            prediction_dir.as_posix(),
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
    assert "status=ready_for_seqfish_jsd_rmse_scoring exact_seqfish_ready=True" in completed.stdout
    assert payload["status"] == "ready_for_seqfish_jsd_rmse_scoring"
    assert "Deconvolution GT Candidate Validation" in markdown
