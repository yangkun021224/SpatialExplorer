import json
from pathlib import Path

from spatial_explorer.agent_runtime.sdd_multislice_inputs import (
    build_sdd_multislice_input_contract,
)


MANIFEST = Path("docs/leaderboard10_20260609/leaderboard10_manifest.v1.json")


def _leaderboards() -> list[dict]:
    return json.loads(MANIFEST.read_text(encoding="utf-8"))["leaderboards"]


def test_sdd_multislice_contract_resolves_dlpfc_12_original_slices_without_execution():
    payload = build_sdd_multislice_input_contract(
        _leaderboards(),
        root=Path("."),
    ).to_dict()
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    task = by_id["sdd_dlpfc_12_slices_crossbenchmark"]

    assert payload["schema_version"] == "agent_runtime_sdd_multislice_input_contract.v1"
    assert payload["executes_tools"] is False
    assert payload["would_execute"] is False
    assert task["input_status"] == "resolved"
    assert task["runner_adapter_status"] == "adapter_planned"
    assert task["slice_count"] == 12
    assert task["sample_group_count"] == 3
    assert task["recommended_runner_mode"] == "multi_slice_original_h5ad"
    assert [sample["sample_id"] for sample in task["sample_groups"]] == [
        "DLPFC_sample1",
        "DLPFC_sample2",
        "DLPFC_sample3",
    ]
    assert task["sample_groups"][0]["slice_ids"] == ["151507", "151508", "151509", "151510"]
    assert task["sample_groups"][1]["slice_ids"] == ["151669", "151670", "151671", "151672"]
    assert task["sample_groups"][2]["slice_ids"] == ["151673", "151674", "151675", "151676"]
    assert all(
        slice_row["path_status"] == "present"
        for sample in task["sample_groups"]
        for slice_row in sample["original_slices"]
    )


def test_sdd_multislice_contract_preserves_istbench_sample_group_inputs():
    payload = build_sdd_multislice_input_contract(
        _leaderboards(),
        root=Path("."),
    ).to_dict()
    by_id = {task["leaderboard_id"]: task for task in payload["tasks"]}

    task = by_id["sdd_istbench_dlpfc_block_f"]

    assert task["input_status"] == "resolved"
    assert task["dataset_scope"] == "iSTBench DLPFC_sample1/2/3"
    assert task["sample_group_count"] == 3
    assert task["slice_count"] == 12
    assert all(sample["combined_h5ad_status"] == "present" for sample in task["sample_groups"])
    assert all(sample["sample_data_slice_count"] == 4 for sample in task["sample_groups"])
    assert "Do not collapse" in task["scientific_guardrails"][0]


def test_sdd_multislice_contract_only_covers_selected_sdd_leaderboards():
    payload = build_sdd_multislice_input_contract(
        _leaderboards(),
        root=Path("."),
    ).to_dict()

    assert payload["task_count"] == 2
    assert payload["status_counts"] == {"resolved": 2}
    assert {task["function"] for task in payload["tasks"]} == {
        "spatial_domain_detection"
    }
