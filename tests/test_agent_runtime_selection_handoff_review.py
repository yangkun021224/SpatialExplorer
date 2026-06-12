import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.selection_handoff_review import (
    SELECTION_HANDOFF_REVIEW_SCHEMA_VERSION,
    build_selection_handoff_review,
)


ROOT = Path("docs/leaderboard10_20260609")
SELECTION = ROOT / "agent_runtime_selection_report.v1.json"
SHADOW = ROOT / "agent_runtime_selection_shadow_ranking.v1.json"
GATE = ROOT / "agent_runtime_selection_handoff_gate.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_selection_handoff_review.py")


def _selection_payload() -> dict:
    return json.loads(SELECTION.read_text(encoding="utf-8"))


def _shadow_payload() -> dict:
    return json.loads(SHADOW.read_text(encoding="utf-8"))


def _gate_payload() -> dict:
    return json.loads(GATE.read_text(encoding="utf-8"))


def test_selection_handoff_review_explains_sdd_order_changes():
    payload = build_selection_handoff_review(
        selection_report=_selection_payload(),
        shadow_ranking=_shadow_payload(),
        handoff_gate=_gate_payload(),
        selection_report_source="selection.json",
        shadow_ranking_source="shadow.json",
        handoff_gate_source="gate.json",
    ).to_dict()

    assert payload["schema_version"] == SELECTION_HANDOFF_REVIEW_SCHEMA_VERSION
    assert payload["review_status"] == "manual_review_required"
    assert payload["recommended_action"] == "keep_static_selector_until_hybrid_policy_reviewed"
    assert payload["changed_task_count"] == 2
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["would_update_selection"] is False
    assert payload["source_paths"] == {
        "selection_report": "selection.json",
        "shadow_ranking": "shadow.json",
        "handoff_gate": "gate.json",
    }

    assert [task["leaderboard_id"] for task in payload["changed_tasks"]] == [
        "sdd_dlpfc_12_slices_crossbenchmark",
        "sdd_istbench_dlpfc_block_f",
    ]
    for task in payload["changed_tasks"]:
        assert task["function"] == "spatial_domain_detection"
        assert task["current_static_order"] == ["graphst", "banksy", "stagate", "spagcn"]
        assert task["shadow_data_feature_order"] == [
            "stagate",
            "banksy",
            "graphst",
            "spagcn",
        ]
        assert task["top_static_tool"] == "graphst"
        assert task["top_shadow_tool"] == "stagate"
        assert task["review_decision"] == "do_not_auto_promote"
        assert any(
            "base_prior[spatial_domain_detection]=7.00" in reason
            for reason in task["top_static_rationale"]
        )
        assert any(
            "pilot_prior[visium]=+0.90" in reason
            for reason in task["top_shadow_rationale"]
        )
        assert "requires GPU" in " ".join(task["top_shadow_warnings"])


def test_selection_handoff_review_has_auto_ready_path_when_no_changes():
    selection = _selection_payload()
    shadow = _shadow_payload()
    gate = _gate_payload()
    for task in shadow["tasks"]:
        task["shadow_data_feature_order"] = list(task["current_static_order"])
        task["order_changed"] = False
    shadow["order_changed_count"] = 0
    gate["handoff_status"] = "auto_handoff_ready"
    gate["auto_handoff_allowed"] = True
    gate["order_changed_count"] = 0
    gate["blocker_counts"] = {}
    for task in gate["tasks"]:
        task["order_changed"] = False
        task["handoff_decision"] = "auto_handoff_ready"
        task["shadow_data_feature_order"] = list(task["current_static_order"])
        task["issues"] = []

    payload = build_selection_handoff_review(
        selection_report=selection,
        shadow_ranking=shadow,
        handoff_gate=gate,
    ).to_dict()

    assert payload["review_status"] == "auto_handoff_ready"
    assert payload["recommended_action"] == "promote_data_feature_ranking_after_standard_preflight"
    assert payload["changed_task_count"] == 0
    assert payload["changed_tasks"] == []


def test_build_agent_runtime_selection_handoff_review_script(tmp_path):
    selection = tmp_path / "selection.json"
    shadow = tmp_path / "shadow.json"
    gate = tmp_path / "gate.json"
    out = tmp_path / "review.json"
    selection.write_text(
        json.dumps(_selection_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    shadow.write_text(
        json.dumps(_shadow_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    gate.write_text(
        json.dumps(_gate_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--selection-report",
            str(selection),
            "--shadow-ranking",
            str(shadow),
            "--handoff-gate",
            str(gate),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=manual_review_required" in result.stdout
    assert "changed_tasks=2" in result.stdout
    assert payload["schema_version"] == SELECTION_HANDOFF_REVIEW_SCHEMA_VERSION
    assert payload["changed_task_count"] == 2
