"""No-execution CCI CSV input preparation probes."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

import anndata as ad
import numpy as np
import pandas as pd


CCI_INPUT_PREPARATION_SCHEMA_VERSION = "agent_runtime_cci_input_preparation_report.v1"
DEFAULT_RECOMMENDED_ROOT = Path("data/derived/agent_runtime_prepared_inputs/cci")
METADATA_COLUMNS = {"unnamed: 0", "x", "y", "cell", "cell_type"}


@dataclass(frozen=True)
class CciCsvProbe:
    csv_path: str
    exists: bool
    size_bytes: int
    column_count: int
    sample_row_count: int
    x_column: str
    y_column: str
    cell_id_column: str
    cell_type_column: str
    expression_column_count: int
    convertible_to_h5ad: bool
    recommended_h5ad_path: str
    blockers: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class AgentRuntimeCciInputPreparationReport:
    csv_files: list[CciCsvProbe]
    sample_rows: int
    executes_tools: bool = False
    would_execute: bool = False
    would_convert: bool = False

    def convertible_count(self) -> int:
        return sum(1 for item in self.csv_files if item.convertible_to_h5ad)

    def to_dict(self) -> dict[str, Any]:
        return {
            "schema_version": CCI_INPUT_PREPARATION_SCHEMA_VERSION,
            "csv_count": len(self.csv_files),
            "convertible_count": self.convertible_count(),
            "sample_rows": self.sample_rows,
            "executes_tools": self.executes_tools,
            "would_execute": self.would_execute,
            "would_convert": self.would_convert,
            "csv_files": [item.to_dict() for item in self.csv_files],
        }


@dataclass(frozen=True)
class PreparedCciH5ad:
    csv_path: str
    out_h5ad: str
    status: str
    n_obs: int
    n_vars: int
    x_column: str = "x"
    y_column: str = "y"
    cell_id_column: str = "cell"
    cell_type_column: str = "cell_type"
    executes_tools: bool = False
    would_execute: bool = False

    def to_dict(self) -> dict[str, Any]:
        payload = asdict(self)
        payload["schema_version"] = "agent_runtime_cci_prepared_h5ad.v1"
        return {
            "schema_version": payload.pop("schema_version"),
            **payload,
        }


def _expression_columns(columns: list[str]) -> list[str]:
    return [
        column
        for column in columns
        if column.strip().lower() not in METADATA_COLUMNS
    ]


def _recommended_h5ad_path(csv_path: Path, recommended_root: Path) -> str:
    return (recommended_root / f"{csv_path.stem}.h5ad").as_posix()


def _probe_csv(
    csv_path: Path,
    *,
    sample_rows: int,
    recommended_root: Path,
) -> CciCsvProbe:
    if not csv_path.exists():
        return CciCsvProbe(
            csv_path=csv_path.as_posix(),
            exists=False,
            size_bytes=0,
            column_count=0,
            sample_row_count=0,
            x_column="",
            y_column="",
            cell_id_column="",
            cell_type_column="",
            expression_column_count=0,
            convertible_to_h5ad=False,
            recommended_h5ad_path=_recommended_h5ad_path(csv_path, recommended_root),
            blockers=["csv_missing"],
        )
    frame = pd.read_csv(csv_path, nrows=sample_rows)
    columns = [str(column) for column in frame.columns]
    x_column = "x" if "x" in columns else ""
    y_column = "y" if "y" in columns else ""
    cell_id_column = "cell" if "cell" in columns else ""
    cell_type_column = "cell_type" if "cell_type" in columns else ""
    expression_columns = _expression_columns(columns)
    blockers: list[str] = []
    if not x_column or not y_column:
        blockers.append("missing_xy_columns")
    if not cell_id_column:
        blockers.append("missing_cell_id_column")
    if not expression_columns:
        blockers.append("missing_expression_columns")
    return CciCsvProbe(
        csv_path=csv_path.as_posix(),
        exists=True,
        size_bytes=csv_path.stat().st_size,
        column_count=len(columns),
        sample_row_count=int(len(frame)),
        x_column=x_column,
        y_column=y_column,
        cell_id_column=cell_id_column,
        cell_type_column=cell_type_column,
        expression_column_count=len(expression_columns),
        convertible_to_h5ad=not blockers,
        recommended_h5ad_path=_recommended_h5ad_path(csv_path, recommended_root),
        blockers=blockers,
    )


def build_cci_input_preparation_report(
    csv_paths: list[Path],
    *,
    sample_rows: int = 3,
    recommended_root: Path = DEFAULT_RECOMMENDED_ROOT,
) -> AgentRuntimeCciInputPreparationReport:
    """Probe CCI expression CSVs without converting or executing tools."""

    return AgentRuntimeCciInputPreparationReport(
        csv_files=[
            _probe_csv(
                Path(csv_path),
                sample_rows=sample_rows,
                recommended_root=recommended_root,
            )
            for csv_path in csv_paths
        ],
        sample_rows=sample_rows,
    )


def prepare_cci_csv_to_h5ad(csv_path: Path, out_h5ad: Path) -> PreparedCciH5ad:
    """Convert a CCI expression CSV into AnnData without running CCI tools."""

    csv_path = Path(csv_path)
    out_h5ad = Path(out_h5ad)
    frame = pd.read_csv(csv_path)
    columns = [str(column) for column in frame.columns]
    missing = [column for column in ("x", "y", "cell") if column not in columns]
    if missing:
        raise ValueError(f"CCI CSV missing required columns: {missing}")
    expression_columns = _expression_columns(columns)
    if not expression_columns:
        raise ValueError("CCI CSV has no expression columns")

    obs = pd.DataFrame(index=frame["cell"].astype(str))
    obs["x"] = pd.to_numeric(frame["x"], errors="coerce").to_numpy()
    obs["y"] = pd.to_numeric(frame["y"], errors="coerce").to_numpy()
    obs["cell"] = frame["cell"].astype(str).to_numpy()
    if "cell_type" in frame.columns:
        obs["cell_type"] = frame["cell_type"].astype(str).to_numpy()
    x = frame[expression_columns].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    adata = ad.AnnData(
        X=x.to_numpy(dtype=np.float32),
        obs=obs,
        var=pd.DataFrame(index=[str(column) for column in expression_columns]),
    )
    adata.obsm["spatial"] = obs[["x", "y"]].to_numpy(dtype=np.float32)
    out_h5ad.parent.mkdir(parents=True, exist_ok=True)
    adata.write_h5ad(out_h5ad)
    return PreparedCciH5ad(
        csv_path=csv_path.as_posix(),
        out_h5ad=out_h5ad.as_posix(),
        status="prepared",
        n_obs=int(adata.n_obs),
        n_vars=int(adata.n_vars),
        cell_type_column="cell_type" if "cell_type" in frame.columns else "",
    )
