import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.selection_capability_audit import (
    build_selection_capability_audit,
)
from spatial_explorer.agent_runtime.selection_handoff_gate import (
    SELECTION_HANDOFF_GATE_SCHEMA_VERSION,
    build_selection_handoff_gate,
)
from spatial_explorer.agent_runtime.selection_policy import build_selection_report
from spatial_explorer.agent_runtime.selection_shadow_ranking import (
    build_selection_shadow_ranking_report,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")
SCRIPT = Path("scripts/build_agent_runtime_selection_handoff_gate.py")


def _manifest_payload() -> dict:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _selection_payload() -> dict:
    manifest = _manifest_payload()
    return build_selection_report(manifest["leaderboards"], top_n=4).to_dict()


def _capability_payload() -> dict:
    return build_selection_capability_audit(_selection_payload()).to_dict()


def _shadow_payload() -> dict:
    manifest = _manifest_payload()
    return build_selection_shadow_ranking_report(
        selection_report=_selection_payload(),
        leaderboard_manifest=manifest,
    ).to_dict()


def test_selection_handoff_gate_requires_manual_review_for_changed_orders():
    payload = build_selection_handoff_gate(
        capability_audit=_capability_payload(),
        shadow_ranking=_shadow_payload(),
        capability_audit_source="capability.json",
        shadow_ranking_source="shadow.json",
    ).to_dict()

    assert payload["schema_version"] == SELECTION_HANDOFF_GATE_SCHEMA_VERSION
    assert payload["handoff_status"] == "manual_review_required"
    assert payload["auto_handoff_allowed"] is False
    assert payload["would_update_selection"] is False
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["order_changed_count"] == 2
    assert payload["blocker_counts"] == {"shadow_order_changed": 2}
    assert payload["warning_counts"] == {"no_selected_candidates": 1}
    assert payload["source_paths"] == {
        "capability_audit": "capability.json",
        "shadow_ranking": "shadow.json",
    }

    changed_tasks = [
        task
        for task in payload["tasks"]
        if task["handoff_decision"] == "manual_review_required"
    ]
    assert [task["leaderboard_id"] for task in changed_tasks] == [
        "sdd_dlpfc_12_slices_crossbenchmark",
        "sdd_istbench_dlpfc_block_f",
    ]
    assert all(task["would_update_selection"] is False for task in payload["tasks"])


def test_selection_handoff_gate_can_be_auto_ready_when_shadow_order_matches():
    capability = _capability_payload()
    shadow = _shadow_payload()
    for task in shadow["tasks"]:
        task["shadow_data_feature_order"] = list(task["current_static_order"])
        task["order_changed"] = False
    shadow["order_changed_count"] = 0

    payload = build_selection_handoff_gate(
        capability_audit=capability,
        shadow_ranking=shadow,
    ).to_dict()

    assert payload["handoff_status"] == "auto_handoff_ready"
    assert payload["auto_handoff_allowed"] is True
    assert payload["blocker_counts"] == {}
    assert payload["warning_counts"] == {"no_selected_candidates": 1}


def test_selection_handoff_gate_blocks_when_capability_audit_not_ready():
    capability = {**_capability_payload(), "audit_status": "data_feature_ranking_blocked"}
    shadow = _shadow_payload()

    payload = build_selection_handoff_gate(
        capability_audit=capability,
        shadow_ranking=shadow,
    ).to_dict()

    assert payload["handoff_status"] == "blocked"
    assert payload["auto_handoff_allowed"] is False
    assert payload["blocker_counts"]["capability_audit_not_ready"] == 1


def test_selection_handoff_gate_rejects_execution_flags():
    shadow = {**_shadow_payload(), "would_execute": True}

    payload = build_selection_handoff_gate(
        capability_audit=_capability_payload(),
        shadow_ranking=shadow,
    ).to_dict()

    assert payload["handoff_status"] == "blocked"
    assert payload["blocker_counts"]["execution_flag_violation"] == 1
    assert payload["auto_handoff_allowed"] is False


def test_build_agent_runtime_selection_handoff_gate_script(tmp_path):
    capability = tmp_path / "capability.v1.json"
    shadow = tmp_path / "shadow.v1.json"
    out = tmp_path / "handoff_gate.v1.json"
    capability.write_text(
        json.dumps(_capability_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    shadow.write_text(
        json.dumps(_shadow_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--capability-audit",
            str(capability),
            "--shadow-ranking",
            str(shadow),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=manual_review_required" in result.stdout
    assert "auto_handoff_allowed=False" in result.stdout
    assert payload["schema_version"] == SELECTION_HANDOFF_GATE_SCHEMA_VERSION
    assert payload["handoff_status"] == "manual_review_required"
