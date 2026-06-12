import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.selection_capability_audit import (
    build_selection_capability_audit,
)
from spatial_explorer.agent_runtime.selection_policy import build_selection_report


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")
SCRIPT = Path("scripts/build_agent_runtime_selection_capability_audit.py")


def _selection_payload() -> dict:
    data = json.loads(MANIFEST.read_text(encoding="utf-8"))
    return build_selection_report(data["leaderboards"], top_n=4).to_dict()


def test_selection_capability_audit_blocks_data_feature_ranking_on_metadata_gaps():
    payload = build_selection_capability_audit(_selection_payload()).to_dict()

    assert payload["schema_version"] == "agent_runtime_selection_capability_audit.v1"
    assert payload["audit_status"] == "data_feature_ranking_ready"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["candidate_count"] > 0
    assert payload["blocker_counts"] == {}

    by_function = {row["function"]: row for row in payload["functions"]}
    assert by_function["spatial_domain_detection"]["data_feature_ranking_ready"] is True
    assert by_function["spatial_variable_genes"]["data_feature_ranking_ready"] is True
    assert by_function["cell_type_annotation"]["data_feature_ranking_ready"] is True
    assert by_function["deconvolution"]["data_feature_ranking_ready"] is True
    assert by_function["cell_communication"]["data_feature_ranking_ready"] is True


def test_selection_capability_audit_allows_data_feature_ranking_when_all_candidates_ready():
    selection_report = {
        "schema_version": "agent_runtime_selection_report.v1",
        "tasks": [
            {
                "leaderboard_id": "synthetic_sdd",
                "function": "spatial_domain_detection",
                "candidate_tools": [
                    {
                        "tool_id": "graphst",
                        "rank": 1,
                        "selection_basis": "static_prior_with_capability_audit",
                        "capability_audit": {
                            "registry_tool_found": True,
                            "registry_alias_found": False,
                            "registry_category_matches_function": True,
                            "runner_available": True,
                            "has_data_feature_match": True,
                            "data_feature_match_ready_for_ranking": True,
                        },
                        "risks": [],
                    }
                ],
            }
        ],
    }

    payload = build_selection_capability_audit(selection_report).to_dict()

    assert payload["audit_status"] == "data_feature_ranking_ready"
    assert payload["blocker_counts"] == {}
    assert payload["functions"][0]["data_feature_ranking_ready"] is True


def test_build_agent_runtime_selection_capability_audit_script(tmp_path):
    report = tmp_path / "selection_report.v1.json"
    out = tmp_path / "selection_capability_audit.v1.json"
    report.write_text(
        json.dumps(_selection_payload(), indent=2) + "\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--selection-report",
            str(report),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=data_feature_ranking_ready" in result.stdout
    assert payload["schema_version"] == "agent_runtime_selection_capability_audit.v1"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
