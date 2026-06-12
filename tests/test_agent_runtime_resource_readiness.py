from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)
from spatial_explorer.agent_runtime.resource_readiness import (
    build_readiness_report,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")


def test_readiness_report_checks_real_leaderboard10_plan_without_execution():
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)
    report = build_readiness_report(plan, manifest_path=MANIFEST)
    payload = report.to_dict()

    assert payload["schema_version"] == "agent_runtime_readiness_report.v1"
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["executes_tools"] is False
    assert payload["status_counts"]["blocked"] == 1
    assert payload["status_counts"]["ready_for_execution_planning"] == 9
    assert "needs_resource_review" not in payload["status_counts"]


def test_readiness_separates_existing_inputs_from_future_outputs():
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)
    report = build_readiness_report(plan, manifest_path=MANIFEST)
    by_id = {task.leaderboard_id: task.to_dict() for task in report.tasks}

    sdd = by_id["sdd_dlpfc_12_slices_crossbenchmark"]
    assert any(check["kind"] == "target_file" for check in sdd["resource_checks"])
    assert any(check["kind"] == "local_evidence" for check in sdd["resource_checks"])
    assert all(
        check["kind"] != "future_artifact"
        or check["status"] == "expected_after_execution"
        for check in sdd["resource_checks"]
    )


def test_known_resource_gaps_and_resolved_reviews_stay_visible_in_readiness():
    plan = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)
    report = build_readiness_report(plan, manifest_path=MANIFEST)
    by_id = {task.leaderboard_id: task.to_dict() for task in report.tasks}

    merfish = by_id["deconv_merfish_figure3b"]
    assert merfish["fresh_execution_status"] == "blocked"
    assert merfish["readiness_status"] == "blocked"
    assert any("ground truth" in item.lower() for item in merfish["blockers"])

    mosta = by_id["cci_mosta_s37b_detail"]
    assert mosta["fresh_execution_status"] == "planned"
    assert mosta["readiness_status"] == "ready_for_execution_planning"
    assert any("fresh" in item.lower() for item in mosta["blockers"])
