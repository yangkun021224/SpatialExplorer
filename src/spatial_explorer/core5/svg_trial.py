"""SVG single-function contract trial helpers."""

from __future__ import annotations

import json
import signal
from pathlib import Path
from typing import Any

import pandas as pd
from sklearn.metrics import average_precision_score

from spatial_explorer.core5.svg_adapters import run_svg_adapter
from spatial_explorer.core5.svg_metrics import (
    SCORE_COLUMNS,
    compute_svg_aupr,
    compute_svg_kendall,
    compute_svg_kendall_from_scores,
)


SVG_TRIAL_SCHEMA_VERSION = "svg_trial_result.v1"


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _best_method(metrics: pd.DataFrame, column: str) -> str | None:
    if metrics.empty or column not in metrics.columns:
        return None
    means = metrics.groupby("method", sort=True)[column].mean().dropna()
    if means.empty:
        return None
    return str(means.sort_values(ascending=False).index[0])


class _AdapterTimeout:
    def __init__(self, seconds: int | None):
        self.seconds = seconds
        self.previous_handler: Any = None

    def __enter__(self) -> None:
        if self.seconds is None or self.seconds <= 0:
            return
        self.previous_handler = signal.getsignal(signal.SIGALRM)

        def raise_timeout(signum: int, frame: Any) -> None:
            raise TimeoutError(f"adapter timed out after {self.seconds} seconds")

        signal.signal(signal.SIGALRM, raise_timeout)
        signal.alarm(self.seconds)

    def __exit__(self, exc_type: Any, exc: Any, tb: Any) -> None:
        if self.seconds is None or self.seconds <= 0:
            return
        signal.alarm(0)
        signal.signal(signal.SIGALRM, self.previous_handler)


def score_svg_replay_files(
    *,
    input_root: Path,
    out_dir: Path,
    datasets: list[str],
    methods: list[str],
    trial_id: str = "svg_simulation_aupr_kendall",
) -> Path:
    """Score existing SVG benchmark output CSVs without executing tools."""
    out_dir.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, Any]] = []
    warnings: list[str] = []

    for method in methods:
        if method not in SCORE_COLUMNS:
            warnings.append(f"unsupported SVG method skipped: {method}")
            continue
        for dataset in datasets:
            csv_path = input_root / method / f"{dataset}.csv"
            if not csv_path.exists():
                warnings.append(f"missing replay CSV for method={method} dataset={dataset}")
                continue
            df = pd.read_csv(csv_path)
            rows.append(
                {
                    "method": method,
                    "dataset": dataset,
                    "aupr": compute_svg_aupr(df, method),
                    "kendall": compute_svg_kendall(df, method),
                    "n_rows": int(len(df)),
                    "score_column": SCORE_COLUMNS[method][0],
                    "source_csv": csv_path.as_posix(),
                }
            )

    metrics = pd.DataFrame(rows)
    csv_path = out_dir / "svg_trial_metrics.csv"
    if metrics.empty:
        metrics = pd.DataFrame(
            columns=["method", "dataset", "aupr", "kendall", "n_rows", "score_column", "source_csv"]
        )
    metrics.to_csv(csv_path, index=False)

    payload = {
        "schema_version": SVG_TRIAL_SCHEMA_VERSION,
        "mode": "replay_benchmark_outputs",
        "trial_id": trial_id,
        "datasets": datasets,
        "methods": methods,
        "method_results": rows,
        "summary": {
            "best_by_mean_aupr": _best_method(metrics, "aupr"),
            "best_by_mean_kendall": _best_method(metrics, "kendall"),
            "n_methods_requested": len(methods),
            "n_datasets_requested": len(datasets),
            "n_scored_results": int(len(rows)),
        },
        "output_csv": csv_path.as_posix(),
        "warnings": warnings,
    }
    return _write_json(out_dir / "svg_trial_result.v1.json", payload)


def score_svg_adapter_against_truth(
    *,
    adapter_csv: Path,
    truth_csv: Path,
    score_column: str = "score",
) -> dict[str, Any]:
    """Score one normalized adapter CSV against one SVG truth/output CSV."""
    adapter = pd.read_csv(adapter_csv)
    truth = pd.read_csv(truth_csv)
    if score_column not in adapter.columns:
        raise ValueError(f"adapter CSV missing score column: {score_column}")
    if "spatial_var" not in truth.columns:
        raise ValueError("truth CSV missing spatial_var")

    if "feature_name" in adapter.columns and "feature_name" in truth.columns:
        adapter_key = truth_key = "feature_name"
        join_key = "feature_name"
    elif "feature_name" in adapter.columns and "gene_id" in truth.columns:
        adapter_key = "feature_name"
        truth_key = "gene_id"
        join_key = "feature_name:gene_id"
    elif "feature_name" in adapter.columns and "Row.names" in truth.columns:
        adapter_key = "feature_name"
        truth_key = "Row.names"
        join_key = "feature_name:Row.names"
    elif "gene" in adapter.columns and "gene" in truth.columns:
        adapter_key = truth_key = "gene"
        join_key = "gene"
    else:
        raise ValueError("adapter and truth CSVs need feature_name/gene_id or gene join keys")

    merged = adapter[[adapter_key, score_column]].merge(
        truth[[truth_key, "spatial_var"]],
        left_on=adapter_key,
        right_on=truth_key,
        how="inner",
        validate="one_to_one",
    )
    if merged.empty:
        raise ValueError(f"adapter and truth CSVs had no overlapping {join_key} values")

    labels = pd.to_numeric(merged["spatial_var"], errors="coerce").fillna(0) > 0
    scores = pd.to_numeric(merged[score_column], errors="coerce").fillna(0)
    return {
        "join_key": join_key,
        "n_joined_rows": int(len(merged)),
        "aupr": float(average_precision_score(labels, scores)),
        "kendall": compute_svg_kendall_from_scores(merged, scores),
    }


def run_svg_adapter_batch(
    *,
    asset_root: Path,
    out_dir: Path,
    datasets: list[str],
    tools: list[str],
    truth_methods: list[str] | None = None,
    max_genes: int = 300,
    n_perms: int = 20,
    seed: int = 13,
    per_run_timeout_seconds: int | None = None,
    trial_id: str = "svg_adapter_batch",
) -> Path:
    """Execute available SVG adapters over selected datasets and score when truth exists."""
    out_dir.mkdir(parents=True, exist_ok=True)
    truth_by_tool = dict(zip(tools, truth_methods or tools, strict=False))
    rows: list[dict[str, Any]] = []
    warnings: list[str] = []

    for tool in tools:
        truth_method = truth_by_tool.get(tool, tool)
        for dataset in datasets:
            h5ad_path = asset_root / "simulation_data" / f"{dataset}.h5ad"
            if not h5ad_path.exists():
                warnings.append(f"missing h5ad for dataset={dataset}: {h5ad_path.as_posix()}")
                continue
            run_dir = out_dir / tool / dataset
            row = {
                "method": tool,
                "dataset": dataset,
                "status": "failed",
                "result_json": None,
                "adapter_csv": None,
                "n_genes_ranked": 0,
                "error": None,
            }
            try:
                with _AdapterTimeout(per_run_timeout_seconds):
                    result_path = run_svg_adapter(
                        tool_id=tool,
                        h5ad_path=h5ad_path,
                        out_dir=run_dir,
                        max_genes=max_genes,
                        n_perms=n_perms,
                        seed=seed,
                    )
                result_payload = json.loads(result_path.read_text(encoding="utf-8"))
                row.update(
                    {
                        "status": "completed",
                        "result_json": result_path.as_posix(),
                        "adapter_csv": result_payload["output_csv"],
                        "n_genes_ranked": int(result_payload["n_genes_ranked"]),
                    }
                )
            except Exception as exc:
                error = str(exc)
                row.update(
                    {
                        "join_key": None,
                        "n_joined_rows": 0,
                        "aupr": None,
                        "kendall": None,
                        "truth_csv": None,
                        "error": error,
                    }
                )
                warnings.append(f"adapter failed for tool={tool} dataset={dataset}: {error}")
                rows.append(row)
                continue
            truth_csv = asset_root / "benchmark_outputs" / truth_method / f"{dataset}.csv"
            if truth_csv.exists():
                metrics = score_svg_adapter_against_truth(
                    adapter_csv=Path(result_payload["output_csv"]),
                    truth_csv=truth_csv,
                )
                row.update(metrics)
                row["truth_csv"] = truth_csv.as_posix()
                row["error"] = None
            else:
                warnings.append(
                    f"missing truth CSV for tool={tool} truth_method={truth_method} dataset={dataset}"
                )
                row.update({"join_key": None, "n_joined_rows": 0, "aupr": None, "kendall": None})
                row["truth_csv"] = None
                row["error"] = None
            rows.append(row)

    metrics = pd.DataFrame(rows)
    csv_path = out_dir / "svg_trial_metrics.csv"
    if metrics.empty:
        metrics = pd.DataFrame(
            columns=[
                "method",
                "dataset",
                "status",
                "aupr",
                "kendall",
                "n_joined_rows",
                "n_genes_ranked",
                "result_json",
                "adapter_csv",
                "truth_csv",
                "error",
            ]
        )
    metrics.to_csv(csv_path, index=False)

    payload = {
        "schema_version": SVG_TRIAL_SCHEMA_VERSION,
        "mode": "execute_adapters",
        "trial_id": trial_id,
        "datasets": datasets,
        "methods": tools,
        "method_results": rows,
        "summary": {
            "best_by_mean_aupr": _best_method(metrics, "aupr"),
            "best_by_mean_kendall": _best_method(metrics, "kendall"),
            "n_methods_requested": len(tools),
            "n_datasets_requested": len(datasets),
            "n_scored_results": int(metrics["aupr"].notna().sum()) if "aupr" in metrics else 0,
            "n_failed_results": int((metrics["status"] == "failed").sum()) if "status" in metrics else 0,
        },
        "output_csv": csv_path.as_posix(),
        "warnings": warnings,
    }
    return _write_json(out_dir / "svg_trial_result.v1.json", payload)
