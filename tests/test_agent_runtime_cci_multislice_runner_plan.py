import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.cci_multislice_inputs import (
    build_cci_multislice_input_contract,
)
from spatial_explorer.agent_runtime.cci_multislice_runner_plan import (
    CCI_MULTISLICE_RUNNER_SCRIPT,
    build_cci_multislice_runner_plan,
)
from spatial_explorer.agent_runtime import (
    CCI_MULTISLICE_RUNNER_PLAN_SCHEMA_VERSION,
    AgentRuntimeCciMultisliceRunnerPlan,
    CciMultislicePlannedCommand,
    CciMultisliceRunnerTaskPlan,
    CciMultisliceSubjob,
)
from spatial_explorer.agent_runtime.leaderboard_dryrun import (
    build_leaderboard10_dry_run_plan,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")
PREPARED = Path("docs/leaderboard10_20260609/agent_runtime_cci_prepared_h5ad_manifest.v1.json")
INPUT_CONTRACT_PATH = Path(
    "docs/leaderboard10_20260609/agent_runtime_cci_multislice_input_contract.v1.json"
)
SCRIPT = Path("scripts/build_agent_runtime_cci_multislice_runner_plan.py")


def _payload(top_n: int = 4) -> dict:
    manifest = json.loads(MANIFEST.read_text(encoding="utf-8"))
    prepared = json.loads(PREPARED.read_text(encoding="utf-8"))
    dry_run = build_leaderboard10_dry_run_plan(MANIFEST, top_n=top_n)
    input_contract = build_cci_multislice_input_contract(
        manifest["leaderboards"],
        prepared_h5ad_manifest=prepared,
        root=Path("."),
    )
    return build_cci_multislice_runner_plan(
        input_contract,
        dry_run,
        input_contract_path=INPUT_CONTRACT_PATH,
    ).to_dict()


def test_cci_multislice_runner_plan_builds_topn_tool_commands_without_execution():
    payload = _payload(top_n=4)

    assert payload["schema_version"] == CCI_MULTISLICE_RUNNER_PLAN_SCHEMA_VERSION
    assert payload["task_count"] == 1
    assert payload["command_count"] == 4
    assert payload["status_counts"] == {"adapter_planned": 1}
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False


def test_cci_multislice_runner_plan_keeps_dlpfc_s36b_slices_explicit():
    payload = _payload(top_n=4)
    task = payload["tasks"][0]

    assert task["leaderboard_id"] == "cci_dlpfc_s36b"
    assert task["subjob_strategy"] == "slicewise_prepared_h5ad_jobs"
    assert task["slice_count"] == 4
    assert task["subjob_count"] == 4
    assert task["planned_commands"][0]["tool_id"] == "spacci"
    assert task["planned_commands"][0]["runtime_tool_id"] == "spacci"
    assert task["planned_commands"][0]["runner_script"] == CCI_MULTISLICE_RUNNER_SCRIPT
    assert "--input-contract" in task["planned_commands"][0]["command_argv"]
    assert "--h5ad-path" not in task["planned_commands"][0]["command_argv"]
    assert "--expression-csv" not in task["planned_commands"][0]["command_argv"]
    assert [subjob["slice_id"] for subjob in task["planned_commands"][0]["subjobs"]] == [
        "151507",
        "151508",
        "151509",
        "151510",
    ]
    assert task["planned_commands"][0]["subjobs"][3]["h5ad_path"].endswith(
        "DLPFC_151510_exprsn_df.h5ad"
    )


def test_cci_multislice_runner_plan_uses_runtime_tool_id_for_command_tool_argument():
    payload = _payload(top_n=4)
    command = payload["tasks"][0]["planned_commands"][0]
    tool_arg_index = command["command_argv"].index("--tool") + 1

    assert command["command_argv"][tool_arg_index] == command["runtime_tool_id"]


def test_cci_multislice_runner_plan_is_exported_from_agent_runtime_package():
    assert AgentRuntimeCciMultisliceRunnerPlan.__name__ == "AgentRuntimeCciMultisliceRunnerPlan"
    assert CciMultisliceRunnerTaskPlan.__name__ == "CciMultisliceRunnerTaskPlan"
    assert CciMultislicePlannedCommand.__name__ == "CciMultislicePlannedCommand"
    assert CciMultisliceSubjob.__name__ == "CciMultisliceSubjob"


def test_build_agent_runtime_cci_multislice_runner_plan_script(tmp_path):
    out = tmp_path / "cci_multislice_runner_plan.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--manifest",
            str(MANIFEST),
            "--prepared-h5ad-manifest",
            str(PREPARED),
            "--input-contract",
            str(INPUT_CONTRACT_PATH),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "tasks=1" in result.stdout
    assert "commands=4" in result.stdout
    assert payload["schema_version"] == "agent_runtime_cci_multislice_runner_plan.v1"
    assert payload["command_count"] == 4
