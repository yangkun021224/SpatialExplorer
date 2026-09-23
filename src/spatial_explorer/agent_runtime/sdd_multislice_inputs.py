"""No-execution multi-slice input contract for selected SDD leaderboards."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.taxonomy import canonical_function


SDD_MULTISLICE_INPUT_CONTRACT_SCHEMA_VERSION = (
    "agent_runtime_sdd_multislice_input_contract.v1"
)

ISTBENCH_DLPFC_ROOT = Path("data/benchmarks/istbench/data/iSTBench_dataset/Data")
SDD_MULTISLICE_CONTRACT_PATH = (
    "docs/leaderboard10_20260609/"
    "agent_runtime_sdd_multislice_input_contract.v1.json"
)

DLPFC_SAMPLE_SLICES = {
    "DLPFC_sample1": ["151507", "151508", "151509", "151510"],
    "DLPFC_sample2": ["151669", "151670", "151671", "151672"],
    "DLPFC_sample3": ["151673", "151674", "151675", "151676"],
}


@dataclass(frozen=True)
class SddSliceInput:
    slice_id: str
    path: str
    path_status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SddSampleGroupInput:
    sample_id: str
    sample_root: str
    sample_root_status: str
    original_slices: list[SddSliceInput]
    sample_data_slices: list[SddSliceInput]
    combined_h5ad: str
    combined_h5ad_status: str

    @property
    def slice_ids(self) -> list[str]:
        return [item.slice_id for item in self.original_slices]

    @property
    def original_slice_count(self) -> int:
        return len(self.original_slices)

    @property
    def sample_data_slice_count(self) -> int:
        return len(self.sample_data_slices)

    def to_dict(self) -> dict[str, Any]:
        return {
            "sample_id": self.sample_id,
            "sample_root": self.sample_root,
            "sample_root_status": self.sample_root_status,
            "slice_ids": self.slice_ids,
            "original_slice_count": self.original_slice_count,
            "original_slices": [item.to_dict() for item in self.original_slices],
            "sample_data_slice_count": self.sample_data_slice_count,
            "sample_data_slices": [item.to_dict() for item in self.sample_data_slices],
            "combined_h5ad": self.combined_h5ad,
            "combined_h5ad_status": self.combined_h5ad_status,
        }


@dataclass(frozen=True)
class SddMultisliceTaskInput:
    leaderboard_id: str
    function: str
    dataset_scope: str
    input_status: str
    runner_adapter_status: str
    recommended_runner_mode: str
    sample_groups: list[SddSampleGroupInput]
    scientific_guardrails: list[str] = field(default_factory=list)
    executes_tools: bool = False
    would_execute: bool = False

    @property
    def sample_group_count(self) -> int:
        return len(self.sample_groups)

    @property
    def slice_count(self) -> int:
        return sum(group.original_slice_count for group in self.sample_groups)

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "dataset_scope": self.dataset_scope,
            "input_status": self.input_status,
            "runner_adapter_status": self.runner_adapter_status,
            "recommended_runner_mode": self.recommended_runner_mode,
            "sample_group_count": self.sample_group_count,
            "slice_count": self.slice_count,
            "sample_groups": [group.to_dict() for group in self.sample_groups],
            "scientific_guardrails": list(self.scientific_guardrails),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
        }


@dataclass(frozen=True)
class AgentRuntimeSddMultisliceInputContract:
    tasks: list[SddMultisliceTaskInput]
    root: str = "."
    executes_tools: bool = False
    would_execute: bool = False

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.input_status] = counts.get(task.input_status, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SDD_MULTISLICE_INPUT_CONTRACT_SCHEMA_VERSION,
            "root": self.root,
            "task_count": len(self.tasks),
            "status_counts": self.status_counts(),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _path_status(path: Path, root: Path) -> str:
    candidate = path if path.is_absolute() else root / path
    return "present" if candidate.exists() else "missing"


def _slice_input(slice_id: str, path: Path, root: Path) -> SddSliceInput:
    return SddSliceInput(
        slice_id=slice_id,
        path=path.as_posix(),
        path_status=_path_status(path, root),
    )


def _sample_group(sample_id: str, root: Path) -> SddSampleGroupInput:
    sample_root = ISTBENCH_DLPFC_ROOT / sample_id
    original_slices = [
        _slice_input(slice_id, sample_root / "original_data" / f"{slice_id}.h5ad", root)
        for slice_id in DLPFC_SAMPLE_SLICES[sample_id]
    ]
    sample_data_slices = [
        _slice_input(f"slices{index}", sample_root / "sample_data" / f"slices{index}.h5ad", root)
        for index in range(1, len(DLPFC_SAMPLE_SLICES[sample_id]) + 1)
    ]
    combined_h5ad = sample_root / "sample_all_data" / "Slices_combind_data.h5ad"
    return SddSampleGroupInput(
        sample_id=sample_id,
        sample_root=sample_root.as_posix(),
        sample_root_status=_path_status(sample_root, root),
        original_slices=original_slices,
        sample_data_slices=sample_data_slices,
        combined_h5ad=combined_h5ad.as_posix(),
        combined_h5ad_status=_path_status(combined_h5ad, root),
    )


def _task_status(sample_groups: list[SddSampleGroupInput]) -> str:
    missing = [
        item
        for group in sample_groups
        for item in group.original_slices
        if item.path_status != "present"
    ]
    return "missing_inputs" if missing else "resolved"


def _is_selected_sdd_multislice(item: dict[str, Any]) -> bool:
    if canonical_function(str(item.get("function") or "")) != "spatial_domain_detection":
        return False
    leaderboard_id = str(item.get("leaderboard_id") or "")
    return leaderboard_id in {
        "sdd_dlpfc_12_slices_crossbenchmark",
        "sdd_istbench_dlpfc_block_f",
    }


def _task_from_manifest_item(
    item: dict[str, Any],
    *,
    root: Path,
) -> SddMultisliceTaskInput:
    sample_groups = [_sample_group(sample_id, root) for sample_id in DLPFC_SAMPLE_SLICES]
    return SddMultisliceTaskInput(
        leaderboard_id=str(item.get("leaderboard_id") or ""),
        function="spatial_domain_detection",
        dataset_scope=str((item.get("target_filter") or {}).get("dataset_scope") or ""),
        input_status=_task_status(sample_groups),
        runner_adapter_status="adapter_planned",
        recommended_runner_mode="multi_slice_original_h5ad",
        sample_groups=sample_groups,
        scientific_guardrails=[
            "Do not collapse the selected multi-slice paper scope into one representative h5ad.",
            "Keep sample groups and original slice IDs explicit for future paper-aligned scoring.",
            "This contract is input preparation only; it does not run SDD tools or score metrics.",
        ],
    )


def build_sdd_multislice_input_contract(
    leaderboards: list[dict[str, Any]],
    *,
    root: Path | str = Path("."),
) -> AgentRuntimeSddMultisliceInputContract:
    """Resolve selected SDD multi-slice inputs without reading h5ad data."""

    root_path = Path(root)
    tasks = [
        _task_from_manifest_item(item, root=root_path)
        for item in leaderboards
        if _is_selected_sdd_multislice(item)
    ]
    return AgentRuntimeSddMultisliceInputContract(
        tasks=tasks,
        root=root_path.as_posix(),
    )
