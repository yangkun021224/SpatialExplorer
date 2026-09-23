from _artifacts import requires_artifacts
import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.active9_status_report import (
    ACTIVE9_STATUS_REPORT_SCHEMA_VERSION,
    build_active9_status_report,
    render_active9_status_report_markdown,
)


ROOT = Path("docs/leaderboard10_20260609")
REPRESENTATIVE_CLAIM_GATE = Path(
    "outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/agent_runtime_postrun_claim_gate.v1.json"
)
REPRESENTATIVE_PAPER_TARGET_GAP = Path(
    "outputs/representative_tuning_20260611/fresh_llm_overlay_20260612/postrun_gatefix_20260612_svg_truth_kendall_rearbitrated/representative_top4_paper_target_gap_report.v1.json"
)
SCRIPT = Path("scripts/build_agent_runtime_active9_status_report.py")


def _load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


@requires_artifacts('outputs/representative_tuning_20260611')
def test_active9_status_report_summarizes_current_scope_and_representatives():
    payload = build_active9_status_report(
        manifest=_load(ROOT / "leaderboard10_manifest.v1.json"),
        readiness_handoff=_load(ROOT / "agent_runtime_real_run_readiness_handoff.v1.json"),
        scorer_preflight=_load(ROOT / "agent_runtime_scorer_preflight.v1.json"),
        representative_claim_gate=_load(REPRESENTATIVE_CLAIM_GATE),
        representative_paper_target_gap_report=_load(REPRESENTATIVE_PAPER_TARGET_GAP),
    )

    assert payload["schema_version"] == ACTIVE9_STATUS_REPORT_SCHEMA_VERSION
    assert payload["active_leaderboard_count"] == 9
    assert payload["excluded_leaderboard_count"] == 1
    assert payload["manifest_scope_status"] == "aligned"
    assert payload["representative_status"] == "claim_ready"
    assert payload["representative_claim_ready_count"] == 5
    assert payload["representative_task_count"] == 5
    assert payload["representative_paper_target_beaten_count"] == 5
    assert payload["representative_paper_target_count"] == 16
    assert payload["unsupported_metric_warning_count"] == 4
    assert payload["active_function_counts"] == {
        "cell_communication": 2,
        "cell_type_annotation": 2,
        "deconvolution": 1,
        "spatial_domain_detection": 2,
        "spatial_variable_genes": 2,
    }
    assert all(
        item["after_confirmation_runnable"]
        for item in payload["active_leaderboards"]
    )
    assert payload["excluded_leaderboards"] == [
        {
            "leaderboard_id": "deconv_merfish_figure3b",
            "reason": "excluded_by_user_due_to_unverified_ground_truth",
        }
    ]

    sdd = next(
        item
        for item in payload["representative_tasks"]
        if item["leaderboard_id"] == "sdd_dlpfc_12_slices_crossbenchmark"
    )
    assert sdd["claim_ready"] is True
    assert sdd["selected_tool_id"] == "graphst"
    assert sdd["selected_metrics"]["ARI"] == 0.5256916666666666
    assert sdd["selected_metrics"]["PAS"] == 0.013975749999999997
    assert sdd["selected_metrics"]["CHAOS"] == 0.058697454545454546

    svg = next(
        item
        for item in payload["representative_tasks"]
        if item["leaderboard_id"] == "svg_01_10x_visium_mouse_brain"
    )
    assert svg["claim_ready"] is True
    assert svg["selected_tool_id"] == "nnsvg"
    assert svg["paper_target_summary"] == {
        "beaten": 0,
        "missing_agent_metric": 0,
        "not_beaten": 2,
    }

    cci = next(
        item
        for item in payload["representative_tasks"]
        if item["leaderboard_id"] == "cci_mosta_s37b_detail"
    )
    assert cci["claim_ready"] is True
    assert cci["claim_ready"] is True
    assert cci["selected_tool_id"] == "spacci"
    assert cci["selected_metrics"]["f1"] == 0.43478260869565216


@requires_artifacts('outputs/representative_tuning_20260611')
def test_active9_status_report_markdown_is_review_friendly():
    payload = build_active9_status_report(
        manifest=_load(ROOT / "leaderboard10_manifest.v1.json"),
        readiness_handoff=_load(ROOT / "agent_runtime_real_run_readiness_handoff.v1.json"),
        scorer_preflight=_load(ROOT / "agent_runtime_scorer_preflight.v1.json"),
        representative_claim_gate=_load(REPRESENTATIVE_CLAIM_GATE),
        representative_paper_target_gap_report=_load(REPRESENTATIVE_PAPER_TARGET_GAP),
    )

    markdown = render_active9_status_report_markdown(payload)

    assert "Active9 Status Report" in markdown
    assert "active leaderboards: `9`" in markdown
    assert "representative claim-ready: `5/5`" in markdown
    assert "representative paper targets beaten: `5/16`" in markdown
    assert "not the same as beating the best paper baseline" in markdown
    assert "deconv_merfish_figure3b" in markdown
    assert "sdd_dlpfc_12_slices_crossbenchmark" in markdown
    assert "0.525692" in markdown
    assert "spacci" in markdown


@requires_artifacts('outputs/representative_tuning_20260611')
def test_build_agent_runtime_active9_status_report_script(tmp_path):
    out_json = tmp_path / "active9_status.json"
    out_md = tmp_path / "active9_status.md"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--root-dir",
            str(ROOT),
            "--representative-claim-gate",
            str(REPRESENTATIVE_CLAIM_GATE),
            "--representative-paper-target-gap",
            str(REPRESENTATIVE_PAPER_TARGET_GAP),
            "--out-json",
            str(out_json),
            "--out-md",
            str(out_md),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out_json.read_text(encoding="utf-8"))
    markdown = out_md.read_text(encoding="utf-8")
    assert "active=9 excluded=1 representatives=5/5" in result.stdout
    assert payload["schema_version"] == ACTIVE9_STATUS_REPORT_SCHEMA_VERSION
    assert "representative claim-ready: `5/5`" in markdown
    assert "representative paper targets beaten: `5/16`" in markdown
