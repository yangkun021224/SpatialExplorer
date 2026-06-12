import json
from pathlib import Path

from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)
from spatial_explorer.agent_runtime.sdd_multislice_inputs import (
    build_sdd_multislice_input_contract,
)
from spatial_explorer.agent_runtime.sdd_multislice_runner_plan import (
    build_sdd_multislice_runner_plan,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")
INPUT_CONTRACT_PATH = Path(
    "docs/leaderboard10_20260609/agent_runtime_sdd_multislice_input_contract.v1.json"
)


def _payload(top_n: int = 4) -> dict:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    dry_run = build_leaderboard10_dry_run_plan(MANIFEST, top_n=top_n)
    input_contract = build_sdd_multislice_input_contract(
        manifest["leaderboards"],
        root=Path("."),
    )
    return build_sdd_multislice_runner_plan(
        input_contract,
        dry_run,
        input_contract_path=INPUT_CONTRACT_PATH,
    ).to_dict()


def test_sdd_multislice_runner_plan_builds_topn_adapter_commands_without_execution():
    payload = _payload(top_n=4)

    assert payload["schema_version"] == "agent_runtime_sdd_multislice_runner_plan.v1"
    assert payload["task_count"] == 2
    assert payload["command_count"] == 8
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert payload["status_counts"] == {"adapter_planned": 2}
    assert all(task["adapter_status"] == "adapter_planned" for task in payload["tasks"])


def test_sdd_multislice_runner_plan_keeps_dlpfc_12_slices_explicit():
    payload = _payload(top_n=4)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    task = by_id["sdd_dlpfc_12_slices_crossbenchmark"]

    assert task["subjob_strategy"] == "slicewise_original_h5ad_jobs"
    assert task["subjob_count"] == 12
    assert task["original_slice_count"] == 12
    assert task["sample_group_count"] == 3
    assert task["planned_commands"][0]["tool_id"] == "graphst"
    assert task["planned_commands"][0]["runtime_tool_id"] == "graphst"
    assert task["planned_commands"][0]["subjob_count"] == 12
    assert "--input-contract" in task["planned_commands"][0]["command_argv"]
    assert "--leaderboard-id" in task["planned_commands"][0]["command_argv"]
    assert "--h5ad-path" not in task["planned_commands"][0]["command_argv"]
    assert "--max-obs" in task["planned_commands"][0]["command_argv"]
    assert "--max-vars" in task["planned_commands"][0]["command_argv"]
    max_obs_index = task["planned_commands"][0]["command_argv"].index("--max-obs") + 1
    max_vars_index = task["planned_commands"][0]["command_argv"].index("--max-vars") + 1
    assert task["planned_commands"][0]["command_argv"][max_obs_index] == "0"
    assert task["planned_commands"][0]["command_argv"][max_vars_index] == "0"
    assert any(
        subjob["slice_id"] == "151507"
        and subjob["h5ad_path"].endswith("DLPFC_sample1/original_data/151507.h5ad")
        for subjob in task["planned_commands"][0]["subjobs"]
    )


def test_sdd_multislice_runner_plan_uses_runtime_tool_id_for_command_tool_argument():
    payload = _payload(top_n=4)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    command = by_id["sdd_dlpfc_12_slices_crossbenchmark"]["planned_commands"][0]
    tool_arg_index = command["command_argv"].index("--tool") + 1

    assert command["tool_id"] == "graphst"
    assert command["runtime_tool_id"] == "graphst"
    assert command["command_argv"][tool_arg_index] == command["runtime_tool_id"]


def test_sdd_multislice_runner_plan_keeps_istbench_sample_groups_for_integration_metrics():
    payload = _payload(top_n=4)
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    task = by_id["sdd_istbench_dlpfc_block_f"]

    assert task["subjob_strategy"] == "sample_group_combined_h5ad_jobs"
    assert task["subjob_count"] == 3
    assert task["original_slice_count"] == 12
    assert task["sample_group_count"] == 3
    assert {subjob["sample_id"] for subjob in task["planned_commands"][0]["subjobs"]} == {
        "DLPFC_sample1",
        "DLPFC_sample2",
        "DLPFC_sample3",
    }
    assert all(
        subjob["h5ad_path"].endswith("sample_all_data/Slices_combind_data.h5ad")
        for subjob in task["planned_commands"][0]["subjobs"]
    )
    assert any("bASW" in metric["name"] for metric in task["metric_targets"])
    assert any("iLISI" in metric["name"] for metric in task["metric_targets"])
    assert any("GC" in metric["name"] for metric in task["metric_targets"])
