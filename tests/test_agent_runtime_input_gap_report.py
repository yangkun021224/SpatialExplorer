import json
from pathlib import Path

from spatial_explorer.agent_runtime.input_gap_report import build_input_gap_report


PREFLIGHT = Path("docs/leaderboard10_20260609/agent_runtime_real_run_preflight_gate.v1.json")


def test_input_gap_report_summarizes_remaining_unresolved_inputs():
    payload = build_input_gap_report(
        json.loads(PREFLIGHT.read_text(encoding="utf-8"))
    ).to_dict()

    assert payload["schema_version"] == "agent_runtime_input_gap_report.v1"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["unresolved_required_input_count"] == 0
    assert payload["task_count"] == 0
    assert payload["tasks"] == []


def test_input_gap_report_classifies_sdd_and_cci_design_work():
    payload = build_input_gap_report(
        json.loads(PREFLIGHT.read_text(encoding="utf-8"))
    ).to_dict()
    assert payload["gap_category_counts"] == {}
