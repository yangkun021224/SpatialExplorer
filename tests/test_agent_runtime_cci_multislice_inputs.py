import json
import subprocess
from pathlib import Path

from spatial_explorer.agent_runtime.cci_multislice_inputs import (
    build_cci_multislice_input_contract,
)
from spatial_explorer.agent_runtime import (
    CCI_MULTISLICE_INPUT_CONTRACT_SCHEMA_VERSION,
    AgentRuntimeCciMultisliceInputContract,
    CciMultisliceTaskInput,
    CciSliceInput,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")
PREPARED = Path("docs/leaderboard10_20260609/agent_runtime_cci_prepared_h5ad_manifest.v1.json")
SCRIPT = Path("scripts/build_agent_runtime_cci_multislice_input_contract.py")


def _leaderboards() -> list[dict]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["leaderboards"]


def _prepared_manifest() -> dict:
    return json.loads(PREPARED.read_text(encoding="utf-8"))


def test_cci_multislice_contract_resolves_dlpfc_s36b_four_slices_without_execution():
    payload = build_cci_multislice_input_contract(
        _leaderboards(),
        prepared_h5ad_manifest=_prepared_manifest(),
        root=Path("."),
    ).to_dict()

    assert payload["schema_version"] == CCI_MULTISLICE_INPUT_CONTRACT_SCHEMA_VERSION
    assert payload["task_count"] == 1
    assert payload["status_counts"] == {"resolved": 1}
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False

    task = payload["tasks"][0]
    assert task["leaderboard_id"] == "cci_dlpfc_s36b"
    assert task["function"] == "cell_communication"
    assert task["dataset_scope"] == "DLPFC_S36B"
    assert task["input_status"] == "resolved"
    assert task["runner_adapter_status"] == "adapter_planned"
    assert task["recommended_runner_mode"] == "slicewise_prepared_h5ad_jobs"
    assert task["slice_ids"] == ["151507", "151508", "151509", "151510"]
    assert task["slice_count"] == 4
    assert all(slice_row["csv_status"] == "present" for slice_row in task["slices"])
    assert all(slice_row["h5ad_status"] == "present" for slice_row in task["slices"])
    assert task["slices"][1]["h5ad_path"].endswith("DLPFC_151508_exprsn_df.h5ad")
    assert task["scientific_guardrails"][0].startswith("Do not collapse")


def test_cci_multislice_input_contract_is_exported_from_agent_runtime_package():
    assert AgentRuntimeCciMultisliceInputContract.__name__ == "AgentRuntimeCciMultisliceInputContract"
    assert CciMultisliceTaskInput.__name__ == "CciMultisliceTaskInput"
    assert CciSliceInput.__name__ == "CciSliceInput"


def test_build_agent_runtime_cci_multislice_input_contract_script(tmp_path):
    out = tmp_path / "cci_multislice_input_contract.json"

    result = subprocess.run(
        [
            "/home/indulge/envs/spatial-explorer/bin/python",
            str(SCRIPT),
            "--manifest",
            str(MANIFEST),
            "--prepared-h5ad-manifest",
            str(PREPARED),
            "--out",
            str(out),
        ],
        check=True,
        text=True,
        capture_output=True,
    )

    payload = json.loads(out.read_text(encoding="utf-8"))
    assert "tasks=1" in result.stdout
    assert payload["schema_version"] == "agent_runtime_cci_multislice_input_contract.v1"
    assert payload["task_count"] == 1
    assert payload["status_counts"] == {"resolved": 1}
