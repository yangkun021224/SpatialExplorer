import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.selection_hybrid_policy_spec import (
    SELECTION_HYBRID_POLICY_SPEC_SCHEMA_VERSION,
    build_selection_hybrid_policy_spec,
)


ROOT = Path("docs/leaderboard10_20260609")
CONTRACT = ROOT / "agent_runtime_selection_hybrid_policy_contract.v1.json"
HYBRID_PREVIEW = ROOT / "agent_runtime_selection_hybrid_preview.v1.json"
SCRIPT = Path("scripts/build_agent_runtime_selection_hybrid_policy_spec.py")


def _contract_payload() -> dict:
    return json.loads(CONTRACT.read_text(encoding="utf-8"))


def _preview_payload() -> dict:
    return json.loads(HYBRID_PREVIEW.read_text(encoding="utf-8"))


def test_hybrid_policy_spec_covers_activation_requirements_without_activation():
    payload = build_selection_hybrid_policy_spec(
        hybrid_policy_contract=_contract_payload(),
        hybrid_preview=_preview_payload(),
        contract_source="contract.json",
        preview_source="preview.json",
    ).to_dict()

    assert payload["schema_version"] == SELECTION_HYBRID_POLICY_SPEC_SCHEMA_VERSION
    assert payload["spec_status"] == "draft_not_active"
    assert payload["activation_allowed"] is False
    assert payload["would_update_selection"] is False
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False
    assert payload["rank_fusion_weights"] == {"static_rank": 0.6, "data_feature_rank": 0.4}
    assert payload["tie_break_policy"] == {
        "primary": "lower_hybrid_rank",
        "secondary": "lower_static_rank",
        "tertiary": "lower_data_feature_rank",
        "quaternary": "tool_id_alphabetical",
    }
    assert payload["gpu_runtime_policy"]["shadow_promoted_gpu_tools_require_review"] is True
    assert payload["selection_report_update_policy"] == {
        "requires_explicit_policy_update": True,
        "current_policy_update_explicit": False,
        "rebuild_selection_report_allowed": False,
    }
    assert payload["activation_requirement_coverage"] == {
        "decide_static_vs_hybrid_tie_break_policy": "covered_by_tie_break_policy",
        "rebuild_selection_report_only_after_explicit_policy_update": "covered_by_selection_report_update_policy",
        "record_gpu_runtime_policy_for_shadow_promoted_tools": "covered_by_gpu_runtime_policy",
        "review_data_feature_top_disagreements": "covered_by_disagreement_review_policy",
    }
    assert payload["source_paths"] == {
        "hybrid_policy_contract": "contract.json",
        "hybrid_preview": "preview.json",
    }


def test_hybrid_policy_spec_can_mark_activation_ready_after_explicit_update():
    contract = _contract_payload()
    contract["contract_status"] = "activation_ready"
    contract["activation_allowed"] = True
    contract["review_required_counts"] = {}
    contract["gate_counts"] = {"blocked": 0, "passed": 4, "review_required": 0}

    payload = build_selection_hybrid_policy_spec(
        hybrid_policy_contract=contract,
        hybrid_preview=_preview_payload(),
        policy_update_explicit=True,
    ).to_dict()

    assert payload["spec_status"] == "active_policy_ready"
    assert payload["activation_allowed"] is True
    assert payload["selection_report_update_policy"]["current_policy_update_explicit"] is True
    assert payload["selection_report_update_policy"]["rebuild_selection_report_allowed"] is True


def test_hybrid_policy_spec_does_not_allow_rebuild_when_contract_still_review_required():
    payload = build_selection_hybrid_policy_spec(
        hybrid_policy_contract=_contract_payload(),
        hybrid_preview=_preview_payload(),
        policy_update_explicit=True,
    ).to_dict()

    assert payload["spec_status"] == "draft_not_active"
    assert payload["activation_allowed"] is False
    assert payload["selection_report_update_policy"] == {
        "requires_explicit_policy_update": True,
        "current_policy_update_explicit": True,
        "rebuild_selection_report_allowed": False,
    }


def test_hybrid_policy_spec_blocks_execution_flags():
    preview = {**_preview_payload(), "would_score": True}

    payload = build_selection_hybrid_policy_spec(
        hybrid_policy_contract=_contract_payload(),
        hybrid_preview=preview,
    ).to_dict()

    assert payload["spec_status"] == "blocked"
    assert payload["activation_allowed"] is False
    assert payload["blocked_counts"]["execution_flag_violation"] == 1


def test_build_agent_runtime_selection_hybrid_policy_spec_script(tmp_path):
    contract = tmp_path / "contract.json"
    preview = tmp_path / "preview.json"
    out = tmp_path / "hybrid_policy_spec.json"
    contract.write_text(
        json.dumps(_contract_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    preview.write_text(
        json.dumps(_preview_payload(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--hybrid-policy-contract",
            str(contract),
            "--hybrid-preview",
            str(preview),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "status=draft_not_active" in result.stdout
    assert "activation_allowed=False" in result.stdout
    assert payload["schema_version"] == SELECTION_HYBRID_POLICY_SPEC_SCHEMA_VERSION
    assert payload["spec_status"] == "draft_not_active"
