"""Export SDD scorer truth CSVs from retained multi-slice h5ad inputs."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import anndata as ad
import pandas as pd


SDD_TRUTH_EXPORT_SCHEMA_VERSION = "agent_runtime_sdd_truth_export.v1"
TRUTH_COLUMN = "original_domain"


@dataclass(frozen=True)
class SddTruthExportSubjob:
    subjob_id: str
    sample_id: str
    slice_id: str
    h5ad_path: str
    row_count: int
    missing_truth_count: int
    unique_truth_count: int
    status: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class SddTruthExportTask:
    leaderboard_id: str
    subjob_strategy: str
    truth_csv: str
    export_status: str
    row_count: int
    subjob_count: int
    duplicate_spot_id_count: int
    truth_column: str
    subjobs: list[SddTruthExportSubjob] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "leaderboard_id": self.leaderboard_id,
            "subjob_strategy": self.subjob_strategy,
            "truth_csv": self.truth_csv,
            "export_status": self.export_status,
            "row_count": self.row_count,
            "subjob_count": self.subjob_count,
            "duplicate_spot_id_count": self.duplicate_spot_id_count,
            "truth_column": self.truth_column,
            "warnings": list(self.warnings),
            "subjobs": [subjob.to_dict() for subjob in self.subjobs],
        }


@dataclass(frozen=True)
class AgentRuntimeSddTruthExportReport:
    tasks: list[SddTruthExportTask]
    input_contract_path: str
    out_dir: str
    executes_tools: bool = False
    would_execute: bool = False
    would_score: bool = False
    would_update_selection: bool = False

    def __post_init__(self) -> None:
        if (
            self.executes_tools
            or self.would_execute
            or self.would_score
            or self.would_update_selection
        ):
            raise ValueError("SDD truth export report must remain non-executable")

    @property
    def report_status(self) -> str:
        if any(task.export_status == "failed" for task in self.tasks):
            return "failed"
        if any(task.export_status == "warning" for task in self.tasks):
            return "warning"
        return "passed"

    def status_counts(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for task in self.tasks:
            counts[task.export_status] = counts.get(task.export_status, 0) + 1
        return dict(sorted(counts.items()))

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": SDD_TRUTH_EXPORT_SCHEMA_VERSION,
            "report_status": self.report_status,
            "input_contract_path": self.input_contract_path,
            "out_dir": self.out_dir,
            "task_count": len(self.tasks),
            "status_counts": self.status_counts(),
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_score": self.would_score,
            "would_update_selection": self.would_update_selection,
            "tasks": [task.to_dict() for task in self.tasks],
        }


def _resolve_path(value: str, *, repo_root: Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else repo_root / path


def _subjob_strategy(leaderboard_id: str) -> str:
    if leaderboard_id.endswith("_groups") or leaderboard_id == "sdd_istbench_dlpfc_block_f":
        return "sample_group_combined_h5ad_jobs"
    return "slicewise_original_h5ad_jobs"


def _task_subjobs(task: dict[str, Any], strategy: str) -> list[dict[str, str]]:
    subjobs: list[dict[str, str]] = []
    for group in task.get("sample_groups") or []:
        sample_id = str(group.get("sample_id") or "")
        if strategy == "slicewise_original_h5ad_jobs":
            for slice_row in group.get("original_slices") or []:
                slice_id = str(slice_row.get("slice_id") or "")
                subjobs.append(
                    {
                        "subjob_id": f"{sample_id}::{slice_id}",
                        "sample_id": sample_id,
                        "slice_id": slice_id,
                        "h5ad_path": str(slice_row.get("path") or ""),
                    }
                )
        elif strategy == "sample_group_combined_h5ad_jobs":
            subjobs.append(
                {
                    "subjob_id": sample_id,
                    "sample_id": sample_id,
                    "slice_id": "",
                    "h5ad_path": str(group.get("combined_h5ad") or ""),
                }
            )
        else:
            raise ValueError(f"unsupported SDD subjob strategy: {strategy!r}")
    return subjobs


def _export_subjob_truth(
    subjob: dict[str, str],
    *,
    repo_root: Path,
) -> tuple[pd.DataFrame, SddTruthExportSubjob]:
    h5ad_path = _resolve_path(str(subjob.get("h5ad_path") or ""), repo_root=repo_root)
    adata = ad.read_h5ad(h5ad_path, backed="r")
    try:
        if TRUTH_COLUMN not in adata.obs.columns:
            raise ValueError(f"{h5ad_path} missing obs column {TRUTH_COLUMN!r}")
        truth = adata.obs[TRUTH_COLUMN].astype(str)
        raw_spot_id = pd.Series(adata.obs_names.astype(str), index=adata.obs_names)
        subjob_id = str(subjob.get("subjob_id") or "")
        sample_id = str(subjob.get("sample_id") or "")
        slice_id = str(subjob.get("slice_id") or "")
        if not slice_id and "slices" in adata.obs.columns:
            slice_values = adata.obs["slices"].astype(str)
            slice_id_series = slice_values.to_numpy(dtype=str)
        else:
            slice_id_series = [slice_id] * int(adata.n_obs)
        if slice_id:
            spot_id = subjob_id + "::" + raw_spot_id.to_numpy(dtype=str)
        else:
            spot_id = [
                f"{subjob_id}::{row_slice_id}::{row_spot_id}"
                for row_slice_id, row_spot_id in zip(
                    slice_id_series,
                    raw_spot_id.to_numpy(dtype=str),
                    strict=True,
                )
            ]
        frame = pd.DataFrame(
            {
                "spot_id": spot_id,
                "ground_truth": truth.to_numpy(dtype=str),
                "raw_spot_id": raw_spot_id.to_numpy(dtype=str),
                "subjob_id": subjob_id,
                "sample_id": sample_id,
                "slice_id": slice_id_series,
            }
        )
        missing_truth_count = int(frame["ground_truth"].isin(["", "nan", "None"]).sum())
        status = "failed" if missing_truth_count == len(frame) else "passed"
        subjob_record = SddTruthExportSubjob(
            subjob_id=subjob_id,
            sample_id=sample_id,
            slice_id=slice_id,
            h5ad_path=str(subjob.get("h5ad_path") or ""),
            row_count=int(len(frame)),
            missing_truth_count=missing_truth_count,
            unique_truth_count=int(frame["ground_truth"].nunique(dropna=True)),
            status=status,
        )
        return frame, subjob_record
    finally:
        adata.file.close()


def _export_task(
    task: dict[str, Any],
    *,
    out_dir: Path,
    repo_root: Path,
) -> SddTruthExportTask:
    leaderboard_id = str(task.get("leaderboard_id") or "")
    strategy = _subjob_strategy(leaderboard_id)
    frames: list[pd.DataFrame] = []
    subjob_records: list[SddTruthExportSubjob] = []
    for subjob in _task_subjobs(task, strategy):
        frame, record = _export_subjob_truth(subjob, repo_root=repo_root)
        frames.append(frame)
        subjob_records.append(record)

    truth_csv = out_dir / f"{leaderboard_id}_truth.csv"
    truth_csv.parent.mkdir(parents=True, exist_ok=True)
    merged = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    if not merged.empty:
        merged.to_csv(truth_csv, index=False)
    else:
        truth_csv.write_text("spot_id,ground_truth,raw_spot_id,subjob_id,sample_id,slice_id\n", encoding="utf-8")

    duplicate_count = int(merged["spot_id"].duplicated().sum()) if "spot_id" in merged else 0
    warnings: list[str] = []
    if duplicate_count:
        warnings.append(
            "truth CSV contains duplicate global spot_id values; scorer one-to-one merge requires matching prediction IDs to be unique"
        )
    if any(record.status == "failed" for record in subjob_records):
        status = "failed"
    elif warnings:
        status = "warning"
    else:
        status = "passed"
    return SddTruthExportTask(
        leaderboard_id=leaderboard_id,
        subjob_strategy=strategy,
        truth_csv=truth_csv.as_posix(),
        export_status=status,
        row_count=int(len(merged)),
        subjob_count=len(subjob_records),
        duplicate_spot_id_count=duplicate_count,
        truth_column=TRUTH_COLUMN,
        subjobs=subjob_records,
        warnings=warnings,
    )


def build_sdd_truth_export_report(
    *,
    input_contract_path: str | Path,
    out_dir: str | Path,
    repo_root: str | Path = ".",
    leaderboard_ids: list[str] | None = None,
) -> AgentRuntimeSddTruthExportReport:
    """Export scorer truth CSVs from input h5ad obs without running SDD tools."""

    contract_path = Path(input_contract_path)
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != "agent_runtime_sdd_multislice_input_contract.v1":
        raise ValueError("expected agent_runtime_sdd_multislice_input_contract.v1")
    selected = set(leaderboard_ids or [])
    tasks = [
        _export_task(dict(task), out_dir=Path(out_dir), repo_root=Path(repo_root))
        for task in payload.get("tasks") or []
        if not selected or str(task.get("leaderboard_id") or "") in selected
    ]
    return AgentRuntimeSddTruthExportReport(
        tasks=tasks,
        input_contract_path=contract_path.as_posix(),
        out_dir=Path(out_dir).as_posix(),
    )
