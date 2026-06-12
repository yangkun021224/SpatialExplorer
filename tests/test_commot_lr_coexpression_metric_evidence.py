import json
import subprocess
from pathlib import Path

import pandas as pd

from scripts.build_commot_lr_coexpression_metric_evidence import (
    build_commot_lr_coexpression_metric_evidence,
    write_commot_lr_coexpression_metric_evidence,
)


def test_build_commot_lr_coexpression_metric_evidence_marks_proxy_boundary(tmp_path):
    cci_csv = tmp_path / "cci.csv"
    truth_json = tmp_path / "truth.json"
    pd.DataFrame(
        {
            "ligand": ["TGFB1", "EGFR", "MIF"],
            "receptor": ["TGFBR1", "EGF", "CD74"],
            "coexpression_score": [3.0, 2.0, 1.0],
        }
    ).to_csv(cci_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "sheet_name": "Table S1",
                "pathways": [
                    {"pathway_id": "hsa04350", "description": "TGF-beta signaling", "is_positive": True},
                    {"pathway_id": "hsa04010", "description": "MAPK signaling", "is_positive": True},
                    {"pathway_id": "hsa00010", "description": "Glycolysis", "is_positive": False},
                ],
            }
        ),
        encoding="utf-8",
    )

    payload = build_commot_lr_coexpression_metric_evidence(
        cci_csv=cci_csv,
        truth_json=truth_json,
        out_dir=tmp_path / "out",
        agent_evidence="outputs/agent_run",
        top_k=3,
    )

    assert payload["schema_version"] == "commot_lr_coexpression_metric_evidence.v1"
    assert payload["tool"] == "commot_lr_coexpression"
    assert payload["benchmark_claim_ready"] is False
    assert payload["not_benchmark_method_output"] is True
    assert payload["metrics"]["f1"] == 1.0
    assert payload["metrics"]["precision"] == 1.0
    assert payload["metrics"]["recall"] == 1.0
    assert Path(payload["supporting_files"]["proxy_pathway_predictions_csv"]).exists()
    assert Path(payload["supporting_files"]["proxy_pathway_f1_json"]).exists()


def test_write_commot_lr_coexpression_metric_evidence_outputs_json_and_md(tmp_path):
    payload = {
        "schema_version": "commot_lr_coexpression_metric_evidence.v1",
        "tool": "commot_lr_coexpression",
        "evidence_level": "bounded_proxy_pathway_recovery",
        "benchmark_claim_ready": False,
        "not_benchmark_method_output": True,
        "metrics": {"f1": 0.5, "precision": 1.0, "recall": 1 / 3, "tp": 1, "fp": 0, "fn": 2},
        "supporting_files": {},
        "warnings": ["proxy boundary"],
    }

    json_path, md_path = write_commot_lr_coexpression_metric_evidence(
        payload,
        out_json=tmp_path / "evidence.json",
        out_md=tmp_path / "evidence.md",
    )

    assert json_path.exists()
    assert md_path.exists()
    markdown = md_path.read_text(encoding="utf-8")
    assert "COMMOT LR Coexpression Metric Evidence" in markdown
    assert "benchmark claim-ready: `false`" in markdown


def test_build_commot_lr_coexpression_metric_evidence_cli(tmp_path):
    cci_csv = tmp_path / "cci.csv"
    truth_json = tmp_path / "truth.json"
    out_dir = tmp_path / "out"
    out_json = tmp_path / "commot_lr_evidence.json"
    out_md = tmp_path / "commot_lr_evidence.md"
    pd.DataFrame(
        {
            "ligand": ["TGFB1"],
            "receptor": ["TGFBR1"],
            "coexpression_score": [3.0],
        }
    ).to_csv(cci_csv, index=False)
    truth_json.write_text(
        json.dumps(
            {
                "schema_version": "cell_communication_pathway_truth.v1",
                "sheet_name": "Table S1",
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
            "scripts/build_commot_lr_coexpression_metric_evidence.py",
            "--cci-csv",
            cci_csv.as_posix(),
            "--truth-json",
            truth_json.as_posix(),
            "--out-dir",
            out_dir.as_posix(),
            "--out-json",
            out_json.as_posix(),
            "--out-md",
            out_md.as_posix(),
            "--top-k",
            "1",
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    assert "benchmark_claim_ready=False" in completed.stdout
    assert json.loads(out_json.read_text(encoding="utf-8"))["metrics"]["f1"] == 1.0
    assert out_md.exists()
