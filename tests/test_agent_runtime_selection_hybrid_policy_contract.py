import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.selection_hybrid_policy_contract import (
    SELECTION_HYBRID_POLICY_CONTRACT_SCHEMA_VERSION,
    build_selection_hybrid_policy_contract,
)


ROOT = Path("docs/leaderboard10_20260609")
HYBRID_PREVIEW = ROOT / "agent_runtime_selection_hybrid_preview.v1.json"
HANDOFF_REVIEW = ROOT / "agent_runtime_selection_handoff_review.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_selection_hybrid_policy_contract.py")


def _preview_payload() -> dict:
    return json.loads(HYBRID_PREVIEW.read_text(encoding="utf-8"))


def _review_payload() -> dict:
    return json.loads(HANDOFF_REVIEW.read_text(encoding="utf-8"))


def test_hybrid_policy_contract_requires_review_for_current_preview():
    payload = build_selection_hybrid_policy_contract(
        hybrid_preview=_preview_payload(),
        handoff_review=_review_payload(),
        hybrid_preview_source="preview.json",
        handoff_review_source="review.json",
    ).to_dict()

    assert payload["schema_version"] == SELECTION_HYBRID_POLICY_CONTRACT_SCHEMA_VERSION
    assert payload["contract_status"] == "review_required_before_activation"
    assert payload["activation_allowed"] is False
    assert payload["would_update_selection"] is False
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["rank_fusion_weights"] == {"static_rank": 0.6, "data_feature_rank": 0.4}
    assert payload["gate_counts"] == {
        "blocked": 0,
        "passed": 3,
        "review_required": 1,
    }
    assert payload["review_required_counts"] == {"data_feature_top_disagreement": 2}
    assert payload["source_paths"] == {
        "hybrid_preview": "preview.json",
        "handoff_review": "review.json",
    }
    assert payload["activation_requirements"] == [
        "review_data_feature_top_disagreements",
        "decide_static_vs_hybrid_tie_break_policy",
        "record_gpu_runtime_policy_for_shadow_promoted_tools",
        "rebuild_selection_report_only_after_explicit_policy_update",
    ]


def test_hybrid_policy_contract_can_activate_when_no_disagreements():
    preview = _preview_payload()
    preview["data_feature_top_disagreement_count"] = 0
    for task in preview["tasks"]:
        task["data_feature_top_disagrees"] = False
        task["top_data_feature_tool"] = task["top_static_tool"]
        task["preview_decision"] = "retain_static_order"
    review = {**_review_payload(), "review_status": "auto_handoff_ready"}

    payload = build_selection_hybrid_policy_contract(
        hybrid_preview=preview,
        handoff_review=review,
    ).to_dict()

    assert payload["contract_status"] == "activation_ready"
    assert payload["activation_allowed"] is True
    assert payload["review_required_counts"] == {}
    assert payload["gate_counts"] == {"blocked": 0, "passed": 4, "review_required": 0}


def test_hybrid_policy_contract_blocks_execution_flag_violation():
    preview = {**_preview_payload(), "would_update_selection": True}

    payload = build_selection_hybrid_policy_contract(
        hybrid_preview=preview,
        handoff_review=_review_payload(),
    ).to_dict()

    assert payload["contract_status"] == "blocked"
    assert payload["activation_allowed"] is False
    assert payload["blocked_counts"]["execution_flag_violation"] == 1


def test_build_agent_runtime_selection_hybrid_policy_contract_script(tmp_path):
    preview = tmp_path / "preview.json"
    review = tmp_path / "review.json"
    out = tmp_path / "hybrid_policy_contract.json"
    preview.write_text(
        json.dumps(_preview_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    review.write_text(
        json.dumps(_review_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--hybrid-preview",
            str(preview),
            "--handoff-review",
            str(review),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=review_required_before_activation" in result.stdout
    assert "activation_allowed=False" in result.stdout
    assert payload["schema_version"] == SELECTION_HYBRID_POLICY_CONTRACT_SCHEMA_VERSION
    assert payload["contract_status"] == "review_required_before_activation"
