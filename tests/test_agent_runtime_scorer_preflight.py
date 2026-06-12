import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_scope import all_leaderboard_count

from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)
from spatial_explorer.agent_runtime.scorer_preflight import (
    SUPPORTED_METRIC_OUTPUT_KEYS,
    build_scorer_preflight_report,
)
from spatial_explorer.agent_runtime.scorer_dispatch import (
    DISPATCH_PRODUCIBLE_OUTPUT_KEYS,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")
SCORING_GATE = Path("docs/leaderboard10_20260609/agent_runtime_scoring_arbitration_gate.v1.json")


def _payload() -> dict:
    dry_run = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)
    scoring_gate = json.loads(SCORING_GATE.read_text(encoding="utf-8"))
    return build_scorer_preflight_report(dry_run, scoring_gate=scoring_gate).to_dict()


def test_scorer_preflight_covers_all_leaderboard10_tasks_without_execution():
    payload = _payload()

    assert payload["schema_version"] == "agent_runtime_scorer_preflight.v1"
    assert payload["task_count"] == all_leaderboard_count()
    assert payload["status_counts"] == {"supported": 8, "unsupported": 2}
    assert payload["unsupported_metric_count"] == 4
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["would_score"] is False


def test_scorer_preflight_declared_output_keys_are_dispatch_producible():
    for function, metric_mapping in SUPPORTED_METRIC_OUTPUT_KEYS.items():
        declared_output_keys = set(metric_mapping.values())
        producible_output_keys = DISPATCH_PRODUCIBLE_OUTPUT_KEYS.get(function, set())
        assert declared_output_keys <= producible_output_keys


def test_scorer_preflight_maps_sdd_multislice_metrics_and_directions():
    payload = _payload()
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    sdd = by_id["sdd_istbench_dlpfc_block_f"]
    by_metric = {metric["metric_name"]: metric for metric in sdd["metric_checks"]}

    assert sdd["support_status"] == "unsupported"
    assert by_metric["ARI"]["output_key"] == "ARI"
    assert by_metric["ARI"]["support_status"] == "supported"
    assert by_metric["PAS"]["direction"] == "lower"
    assert by_metric["PAS"]["support_status"] == "supported"
    assert by_metric["PAS"]["output_key"] == "PAS"
    assert by_metric["CHAOS"]["output_key"] == "CHAOS"
    assert by_metric["CHAOS"]["support_status"] == "supported"
    assert by_metric["bASW"]["direction"] == "higher"
    assert by_metric["bASW"]["support_status"] == "unsupported"
    assert by_metric["iLISI"]["output_key"] == ""
    assert by_metric["GC"]["output_key"] == ""


def test_scorer_preflight_maps_alias_metrics_for_cell_type_and_cci():
    payload = _payload()
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    retina = by_id["celltype_merfish_retina"]
    assert retina["metric_checks"][0]["metric_name"] == "median_Accuracy"
    assert retina["metric_checks"][0]["output_key"] == "median_accuracy"

    cci = by_id["cci_dlpfc_s36b"]
    by_metric = {metric["metric_name"]: metric for metric in cci["metric_checks"]}
    assert by_metric["Avg_F1"]["output_key"] == ""
    assert by_metric["Avg_F1"]["support_status"] == "unsupported"
    assert by_metric["F1"]["output_key"] == "f1"


def test_scorer_preflight_flags_unsupported_metrics():
    dry_run = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)
    first = dry_run.tasks[0]
    mutated_task = type(first)(
        **{
            **first.__dict__,
            "metrics": [
                *first.metrics,
                type(first.metrics[0])(name="UnsupportedMetric", direction="higher"),
            ],
        }
    )
    mutated_plan = type(dry_run)(
        tasks=[mutated_task, *dry_run.tasks[1:]],
        generated_from=dry_run.generated_from,
        top_n=dry_run.top_n,
    )

    payload = build_scorer_preflight_report(
        mutated_plan,
        scoring_gate=json.loads(SCORING_GATE.read_text(encoding="utf-8")),
    ).to_dict()

    assert payload["status_counts"] == {"supported": 7, "unsupported": 3}
    assert payload["unsupported_metric_count"] == 5
    task = next(item for item in payload["tasks"] if item["support_status"] == "unsupported")
    assert any(
        metric["metric_name"] == "UnsupportedMetric"
        and metric["support_status"] == "unsupported"
        and "no dispatch-producible" in metric["detail"]
        for metric in task["metric_checks"]
    )


def test_scorer_preflight_flags_conflicting_metric_directions_within_task():
    dry_run = build_leaderboard10_dry_run_plan(MANIFEST, top_n=4)
    first = dry_run.tasks[0]
    mutated_task = type(first)(
        **{
            **first.__dict__,
            "metrics": [
                *first.metrics,
                type(first.metrics[0])(name="ARI", direction="lower"),
            ],
        }
    )
    mutated_plan = type(dry_run)(
        tasks=[mutated_task, *dry_run.tasks[1:]],
        generated_from=dry_run.generated_from,
        top_n=dry_run.top_n,
    )

    payload = build_scorer_preflight_report(
        mutated_plan,
        scoring_gate=json.loads(SCORING_GATE.read_text(encoding="utf-8")),
    ).to_dict()

    assert payload["status_counts"] == {"supported": 7, "unsupported": 3}
    assert payload["unsupported_metric_count"] == 7
    task = next(item for item in payload["tasks"] if item["support_status"] == "unsupported")
    assert any(
        metric["metric_name"] == "ARI"
        and metric["support_status"] == "unsupported"
        and "conflicting directions" in metric["detail"]
        for metric in task["metric_checks"]
    )
