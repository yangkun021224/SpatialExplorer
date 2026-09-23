from __future__ import annotations

from _artifacts import requires_artifacts

import json
import subprocess
from pathlib import Path

from spatial_explorer.result_arbitration import arbitrate_core8_result_contract


CURRENT_CORE8_CONTRACT = Path(
    "outputs/overnight_core8_20260604_2224/"
    "core8_combined_bridge_smoke_regression/core8_result_contract.v1.json"
)


@requires_artifacts('outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression')
def test_arbitrate_core8_result_contract_marks_passed_bridge_results_as_primary_limited():
    report = arbitrate_core8_result_contract(CURRENT_CORE8_CONTRACT)

    assert report["schema_version"] == "core8_result_arbitration_report.v1"
    assert report["contract_status"] == "passed"
    assert report["selected_count"] == 5
    assert report["blocked_count"] == 3
    assert report["decision_basis"]["strategy"] == "contract_evidence_completeness"
    assert report["selected_results"][0]["function"] == "quality_control"
    assert report["selected_results"][0]["arbitration_status"] == "primary_limited"
    assert report["selected_results"][0]["evidence_label"] == "bridge_smoke"
    assert report["selected_results"][1]["tool"] == "graphst_domains"
    assert report["selected_results"][1]["evidence_complete"] is True
    assert report["selected_results"][-1]["function"] == "cell_communication"
    assert [row["function"] for row in report["blocked_results"]] == [
        "cell_type_annotation",
        "deconvolution",
        "gene_regulatory_network",
    ]
    assert report["evidence_label_counts"]["bridge_smoke"] == 5
    assert report["evidence_label_counts"]["blocked"] == 3
    assert any("not full benchmark" in note for note in report["decision_basis"]["notes"])
    assert "blocked" in report["decision_basis"]["evidence_labels"]


def test_arbitrate_core8_result_contract_blocks_failed_or_incomplete_result(tmp_path):
    payload = {
        "schema_version": "core8_result_contract.v1",
        "source_dir": "outputs/toy",
        "status": "partial",
        "summary_json": "summary.json",
        "results": [
            {
                "function": "quality_control",
                "schema_version": "qc_doublet_result.v1",
                "tool": "scrublet",
                "status": "failed",
                "result_json": None,
                "result_csv": None,
                "metrics": {},
                "warnings": ["adapter failed"],
            }
        ],
        "warnings": [],
    }
    contract = tmp_path / "core8_result_contract.v1.json"
    contract.write_text(json.dumps(payload), encoding="utf-8")

    report = arbitrate_core8_result_contract(contract)

    assert report["selected_results"] == []
    assert report["blocked_count"] == 1
    assert report["blocked_results"][0]["function"] == "quality_control"
    assert report["blocked_results"][0]["arbitration_status"] == "blocked"
    assert report["blocked_results"][0]["evidence_label"] == "blocked"
    assert report["evidence_label_counts"]["blocked"] == 1
    assert "status_not_passed" in report["blocked_results"][0]["blocked_reasons"]
    assert "missing_metrics" in report["blocked_results"][0]["blocked_reasons"]


def test_arbitrate_core8_result_contract_labels_proxy_evidence(tmp_path):
    payload = {
        "schema_version": "core8_result_contract.v1",
        "source_dir": "outputs/toy",
        "status": "passed",
        "results": [
            {
                "function": "cell_communication",
                "schema_version": "cci_proxy_result.v1",
                "tool": "spatial_contact_proxy_fallback",
                "status": "passed",
                "result_json": "cci_proxy_result.v1.json",
                "result_csv": "cci_proxy_result.v1.csv",
                "metrics": {"n_candidate_interactions": 3},
                "warnings": ["spatial-contact proxy only"],
            }
        ],
        "warnings": [],
    }
    contract = tmp_path / "core8_result_contract.v1.json"
    contract.write_text(json.dumps(payload), encoding="utf-8")

    report = arbitrate_core8_result_contract(contract)

    assert report["selected_count"] == 1
    assert report["selected_results"][0]["arbitration_status"] == "primary_limited"
    assert report["selected_results"][0]["evidence_label"] == "proxy"
    assert report["evidence_label_counts"]["proxy"] == 1


@requires_artifacts('outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression')
def test_core8_result_arbitration_script_writes_json(tmp_path):
    out = tmp_path / "core8_arbitration.json"
    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/arbitrate_core8_result_contract.py",
            CURRENT_CORE8_CONTRACT.as_posix(),
            "--out",
            out.as_posix(),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "selected=5 blocked=3" in completed.stdout
    assert payload["schema_version"] == "core8_result_arbitration_report.v1"
