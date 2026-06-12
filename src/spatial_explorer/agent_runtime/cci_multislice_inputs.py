"""No-execution multi-slice input contract for CCI DLPFC S36B."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from spatial_explorer.agent_runtime.taxonomy import canonical_function


CCI_MULTISLICE_INPUT_CONTRACT_SCHEMA_VERSION = (
    "agent_runtime_cci_multislice_input_contract.v1"
)

CCI_MULTISLICE_CONTRACT_PATH = (
    "docs/leaderboard10_20260609/"
    "agent_runtime_cci_multislice_input_contract.v1.json"
)

DLPFC_S36B_SLICE_IDS = ["151507", "151508", "151509", "151510"]
CCI_DATA_DIR = Path("data/datasets/Cell_Communication/data")
CCI_PREPARED_ROOT = Path("data/derived/agent_runtime_prepared_inputs/cci")


@dataclass(frozen=True)
class CciSliceInput:
    slice_id: str
    csv_path: str
    csv_status: str
    h5ad_path: str
    h5ad_status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class CciMultisliceTaskInput:
    leaderboard_id: str
    function: str
    dataset_scope: str
    input_status: str
    runner_adapter_status: str
    recommended_runner_mode: str
    slices: list[CciSliceInput]
    scientific_guardrails: list[str] = field(default_factory=list)
    executes_tools: bool = False
    would_execute: bool = False

    @property
    def slice_ids(self) -> list[str]:
        return [item.slice_id for item in self.slices]

    @property
    def slice_count(self) -> int:
        return len(self.slices)

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "function": self.function,
            "dataset_scope": self.dataset_scope,
            "input_status": self.input_status,
            "runner_adapter_status": self.runner_adapter_status,
            "recommended_runner_mode": self.recommended_runner_mode,
            "slice_ids": self.slice_ids,
            "slice_count": self.slice_count,
            "slices": [item.to_dict() for item in self.slices],
            "scientific_guardrails": list(self.scientific_guardrails),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
        }


@dataclass(frozen=True)
class AgentRuntimeCciMultisliceInputContract:
    tasks: list[CciMultisliceTaskInput]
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
            "schema_version": CCI_MULTISLICE_INPUT_CONTRACT_SCHEMA_VERSION,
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


def _prepared_h5ad_by_slice(prepared_h5ad_manifest: dict[str, Any]) -> dict[str, str]:
    if (
        prepared_h5ad_manifest.get("schema_version")
        != "agent_runtime_cci_prepared_h5ad_manifest.v1"
    ):
        raise ValueError("expected agent_runtime_cci_prepared_h5ad_manifest.v1")
    by_slice: dict[str, str] = {}
    for item in prepared_h5ad_manifest.get("prepared_inputs") or []:
        csv_path = str(item.get("csv_path") or "")
        out_h5ad = str(item.get("out_h5ad") or "")
        for slice_id in DLPFC_S36B_SLICE_IDS:
            if slice_id in csv_path or slice_id in out_h5ad:
                by_slice[slice_id] = out_h5ad
    return by_slice


def _slice_input(slice_id: str, *, prepared_by_slice: dict[str, str], root: Path) -> CciSliceInput:
    csv_path = CCI_DATA_DIR / f"DLPFC_{slice_id}_exprsn_df.csv"
    h5ad_path = Path(
        prepared_by_slice.get(slice_id)
        or (CCI_PREPARED_ROOT / f"DLPFC_{slice_id}_exprsn_df.h5ad").as_posix()
    )
    return CciSliceInput(
        slice_id=slice_id,
        csv_path=csv_path.as_posix(),
        csv_status=_path_status(csv_path, root),
        h5ad_path=h5ad_path.as_posix(),
        h5ad_status=_path_status(h5ad_path, root),
    )


def _task_status(slices: list[CciSliceInput]) -> str:
    if any(item.csv_status != "present" or item.h5ad_status != "present" for item in slices):
        return "missing_inputs"
    return "resolved"


def _is_selected_cci_multislice(item: dict[str, Any]) -> bool:
    if canonical_function(str(item.get("function") or "")) != "cell_communication":
        return False
    return str(item.get("leaderboard_id") or "") == "cci_dlpfc_s36b"


def _task_from_manifest_item(
    item: dict[str, Any],
    *,
    prepared_by_slice: dict[str, str],
    root: Path,
) -> CciMultisliceTaskInput:
    slices = [
        _slice_input(slice_id, prepared_by_slice=prepared_by_slice, root=root)
        for slice_id in DLPFC_S36B_SLICE_IDS
    ]
    return CciMultisliceTaskInput(
        leaderboard_id=str(item.get("leaderboard_id") or ""),
        function="cell_communication",
        dataset_scope=str((item.get("target_filter") or {}).get("dataset_scope") or ""),
        input_status=_task_status(slices),
        runner_adapter_status="adapter_planned",
        recommended_runner_mode="slicewise_prepared_h5ad_jobs",
        slices=slices,
        scientific_guardrails=[
            "Do not collapse DLPFC S36B into one representative slice.",
            "Keep slice IDs explicit so slice-level F1 and Avg_F1 claims remain auditable.",
            "This contract is input preparation only; it does not run CCI tools or score metrics.",
        ],
    )


def build_cci_multislice_input_contract(
    leaderboards: list[dict[str, Any]],
    *,
    prepared_h5ad_manifest: dict[str, Any],
    root: Path | str = Path("."),
) -> AgentRuntimeCciMultisliceInputContract:
    """Resolve CCI DLPFC S36B multi-slice inputs without reading h5ad data."""

    root_path = Path(root)
    prepared_by_slice = _prepared_h5ad_by_slice(prepared_h5ad_manifest)
    tasks = [
        _task_from_manifest_item(
            item,
            prepared_by_slice=prepared_by_slice,
            root=root_path,
        )
        for item in leaderboards
        if _is_selected_cci_multislice(item)
    ]
    return AgentRuntimeCciMultisliceInputContract(
        tasks=tasks,
        root=root_path.as_posix(),
    )
