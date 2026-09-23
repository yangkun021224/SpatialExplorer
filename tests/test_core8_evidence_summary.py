from __future__ import annotations

from _artifacts import requires_artifacts

import json
import subprocess
from pathlib import Path

from spatial_explorer.core8_evidence_summary import (
    build_core8_evidence_summary,
    discover_core8_evidence_summary,
)


CURRENT_CORE8_CONTRACT = Path(
    "outputs/overnight_core8_20260604_2224/"
    "core8_combined_bridge_smoke_regression/core8_result_contract.v1.json"
)


@requires_artifacts('outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression')
def test_core8_evidence_summary_keeps_scope_labels_and_key_metrics():
    contract_path = CURRENT_CORE8_CONTRACT

    summary = build_core8_evidence_summary(contract_path)

    assert summary["schema_version"] == "core8_evidence_summary.v1"
    assert summary["contract_status"] == "passed"
    assert summary["result_count"] == 8
    assert summary["scope"] == "bounded_bridge_smoke"
    assert summary["functions"][0]["function"] == "quality_control"
    assert summary["functions"][0]["tool"] == "scrublet"
    assert summary["functions"][0]["scope_label"] == "bounded smoke; no doublet ground truth"
    assert summary["functions"][1]["tool"] == "graphst_domains"
    assert summary["functions"][-1]["function"] == "gene_regulatory_network"
    assert summary["functions"][-1]["tool"] == "coexpression_proxy_fallback"
    assert summary["functions"][-1]["key_metrics"]["fallback"] is True
    assert summary["functions"][-1]["key_metrics"]["n_rows"] == 200
    assert any("not a full benchmark" in warning for warning in summary["warnings"])


@requires_artifacts('outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression')
def test_core8_evidence_summary_markdown_is_report_ready():
    contract_path = CURRENT_CORE8_CONTRACT

    markdown = build_core8_evidence_summary(contract_path, markdown=True)

    assert "## Core8 Evidence Summary" in markdown
    assert "| quality_control | scrublet | passed |" in markdown
    assert "bounded_bridge_smoke" in markdown
    assert "not a full benchmark" in markdown


@requires_artifacts('outputs/overnight_core8_20260604_2224/core8_combined_bridge_smoke_regression')
def test_core8_evidence_summary_script_writes_json_and_markdown(tmp_path):
    out_json = tmp_path / "core8_evidence_summary.json"
    out_md = tmp_path / "core8_evidence_summary.md"

    completed = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            "scripts/summarize_core8_result_contract.py",
            CURRENT_CORE8_CONTRACT.as_posix(),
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
    assert "status=passed functions=8" in completed.stdout
    assert payload["schema_version"] == "core8_evidence_summary.v1"
    assert "Core8 Evidence Summary" in markdown


def test_discover_core8_evidence_summary_builds_from_contract(tmp_path):
    contract = {
        "schema_version": "core8_result_contract.v1",
        "source_dir": tmp_path.as_posix(),
        "status": "passed",
        "results": [
            {
                "function": "quality_control",
                "tool": "scrublet",
                "status": "passed",
                "metrics": {"n_obs": 12, "n_vars": 7},
                "result_json": "qc_result.v1.json",
            }
        ],
        "warnings": [],
    }
    (tmp_path / "core8_result_contract.v1.json").write_text(
        json.dumps(contract),
        encoding="utf-8",
    )

    summary = discover_core8_evidence_summary(tmp_path, write_missing=True)

    assert summary["schema_version"] == "core8_evidence_summary.v1"
    assert summary["result_count"] == 1
    assert summary["functions"][0]["scope_label"] == "bounded smoke; no doublet ground truth"
    assert (tmp_path / "core8_evidence_summary.v1.json").exists()
    assert (tmp_path / "core8_evidence_summary.v1.md").exists()
