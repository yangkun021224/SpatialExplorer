"""Cell type annotation contract-trial batch runner."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any


CELL_TYPE_BATCH_SCHEMA_VERSION = "cell_type_annotation_batch_trial.v1"
REPO_ROOT = Path(__file__).resolve().parents[3]
BUDGET_PRESETS = {"manual", "bounded_core6", "recommended_v1"}


def _load_manifest(manifest_path: Path) -> dict[str, Any]:
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def _selected_trials(manifest: dict[str, Any], trial_ids: list[str] | None) -> list[dict[str, Any]]:
    trials = list(manifest.get("trials", []))
    if not trial_ids:
        return trials
    wanted = set(trial_ids)
    return [trial for trial in trials if trial.get("trial_id") in wanted]


def _metrics_path(out_dir: Path, tool: str) -> Path:
    return out_dir / f"{tool}_cell_type_metrics.v1.json"


def _result_path(out_dir: Path, tool: str) -> Path:
    return out_dir / f"{tool}_cell_type_result.v1.json"


def _build_trial_command(
    *,
    python_bin: Path,
    trial: dict[str, Any],
    tool: str,
    out_dir: Path,
    max_genes: int,
    max_reference_cells: int,
) -> list[str]:
    return [
        python_bin.as_posix(),
        (REPO_ROOT / "scripts/run_cell_type_annotation_trial.py").as_posix(),
        "--tool",
        tool,
        "--reference-h5ad",
        trial["reference_h5ad"],
        "--spatial-h5ad",
        trial["spatial_h5ad"],
        "--truth-csv",
        (REPO_ROOT / "data/derived/_audits/cell_type_annotation_trials/truth" / f"{trial['dataset']}_{Path(trial['spatial_h5ad']).stem}_truth.csv").as_posix(),
        "--out-dir",
        out_dir.as_posix(),
        "--label-column",
        trial.get("truth_column", "celltype"),
        "--max-genes",
        str(max_genes),
        "--max-reference-cells",
        str(max_reference_cells),
    ]


def _tool_budget(
    *,
    tool: str,
    budget_preset: str,
    max_genes: int,
    max_reference_cells: int,
) -> dict[str, Any]:
    if budget_preset not in BUDGET_PRESETS:
        known = ", ".join(sorted(BUDGET_PRESETS))
        raise ValueError(f"unknown Cell Type budget preset {budget_preset!r}; known presets: {known}")
    budget: dict[str, Any] = {
        "max_genes": max_genes,
        "max_reference_cells": max_reference_cells,
        "env": {},
    }
    if budget_preset == "manual":
        return budget
    if tool == "rctd":
        budget["max_genes"] = max(max_genes, 2000)
        budget["max_reference_cells"] = max(max_reference_cells, 5000)
        budget["env"].update(
            {
                "SPATIAL_EXPLORER_RCTD_MAX_SPATIAL_CELLS": "200",
                "SPATIAL_EXPLORER_RCTD_MAX_CORES": "8",
                "SPATIAL_EXPLORER_RCTD_TIMEOUT_SECONDS": "2400",
            }
        )
    elif tool == "stamapper":
        if budget_preset == "recommended_v1":
            budget["max_genes"] = min(max_genes, 150)
            budget["max_reference_cells"] = min(max_reference_cells, 1000)
            epochs = "5"
            n_pass = "2"
            max_spatial = "1000"
        else:
            budget["max_genes"] = min(max_genes, 80)
            budget["max_reference_cells"] = min(max_reference_cells, 500)
            epochs = "2"
            n_pass = "1"
            max_spatial = "500"
        budget["env"].update(
            {
                "SPATIAL_EXPLORER_STAMAPPER_EPOCHS": epochs,
                "SPATIAL_EXPLORER_STAMAPPER_N_PASS": n_pass,
                "SPATIAL_EXPLORER_STAMAPPER_MAX_SPATIAL_CELLS": max_spatial,
                "SPATIAL_EXPLORER_STAMAPPER_TIMEOUT_SECONDS": "1800",
            }
        )
    elif tool == "scanvi":
        if budget_preset == "recommended_v1":
            budget["max_genes"] = min(max_genes, 300)
            budget["max_reference_cells"] = min(max_reference_cells, 3000)
            scvi_epochs = "10"
            scanvi_epochs = "10"
            max_spatial = "2000"
        else:
            budget["max_genes"] = min(max_genes, 80)
            budget["max_reference_cells"] = min(max_reference_cells, 500)
            scvi_epochs = "1"
            scanvi_epochs = "1"
            max_spatial = "500"
        budget["env"].update(
            {
                "SPATIAL_EXPLORER_SCVI_EPOCHS": scvi_epochs,
                "SPATIAL_EXPLORER_SCANVI_EPOCHS": scanvi_epochs,
                "SPATIAL_EXPLORER_SCANVI_MAX_SPATIAL_CELLS": max_spatial,
                "SPATIAL_EXPLORER_SCANVI_ACCELERATOR": os.environ.get(
                    "SPATIAL_EXPLORER_SCANVI_ACCELERATOR", "cpu"
                ),
                "SPATIAL_EXPLORER_SCANVI_DEVICES": os.environ.get("SPATIAL_EXPLORER_SCANVI_DEVICES", "1"),
            }
        )
    elif tool == "tangram":
        if budget_preset == "recommended_v1":
            budget["max_genes"] = min(max_genes, 150)
            budget["max_reference_cells"] = min(max_reference_cells, 1000)
            epochs = "50"
            max_spatial = "1000"
        else:
            budget["max_genes"] = min(max_genes, 80)
            budget["max_reference_cells"] = min(max_reference_cells, 500)
            epochs = "10"
            max_spatial = "500"
        budget["env"].update(
            {
                "SPATIAL_EXPLORER_TANGRAM_EPOCHS": epochs,
                "SPATIAL_EXPLORER_TANGRAM_MAX_SPATIAL_CELLS": max_spatial,
                "SPATIAL_EXPLORER_TANGRAM_DEVICE": "cpu",
            }
        )
    elif tool == "celltypist":
        budget["max_genes"] = min(max_genes, 300)
        budget["max_reference_cells"] = min(max_reference_cells, 3000)
    elif tool == "singler":
        budget["max_genes"] = min(max_genes, 300)
        budget["max_reference_cells"] = min(max_reference_cells, 3000)
    return budget


def run_cell_type_annotation_batch(
    *,
    manifest_path: Path,
    out_dir: Path,
    tools: list[str],
    trial_ids: list[str] | None = None,
    max_genes: int = 500,
    max_reference_cells: int = 5000,
    per_run_timeout_seconds: int | None = None,
    python_bin: Path | None = None,
    budget_preset: str = "manual",
    dry_run: bool = False,
) -> Path:
    """Run tool x trial Cell Type Annotation contract jobs and record every outcome."""
    manifest = _load_manifest(manifest_path)
    selected = _selected_trials(manifest, trial_ids)
    python_bin = python_bin or Path(sys.executable)
    out_dir.mkdir(parents=True, exist_ok=True)

    runs: list[dict[str, Any]] = []
    started_at = time.time()
    for trial in selected:
        available = set(trial.get("available_now_tools", []))
        for tool in tools:
            run_out_dir = out_dir / trial["trial_id"] / tool
            budget = _tool_budget(
                tool=tool,
                budget_preset=budget_preset,
                max_genes=max_genes,
                max_reference_cells=max_reference_cells,
            )
            command = _build_trial_command(
                python_bin=python_bin,
                trial=trial,
                tool=tool,
                out_dir=run_out_dir,
                max_genes=int(budget["max_genes"]),
                max_reference_cells=int(budget["max_reference_cells"]),
            )
            run_record: dict[str, Any] = {
                "trial_id": trial["trial_id"],
                "dataset": trial["dataset"],
                "tool": tool,
                "available_now": tool in available,
                "out_dir": run_out_dir.as_posix(),
                "command": command,
                "budget": budget,
                "status": "planned" if dry_run else "pending",
            }
            if not run_record["available_now"]:
                run_record["status"] = "skipped_unavailable"
                runs.append(run_record)
                continue
            if dry_run:
                runs.append(run_record)
                continue

            run_out_dir.mkdir(parents=True, exist_ok=True)
            run_started_at = time.time()
            env = os.environ.copy()
            env.update({str(key): str(value) for key, value in budget.get("env", {}).items()})
            completed: subprocess.CompletedProcess[str] | None = None
            try:
                completed = subprocess.run(
                    command,
                    cwd=REPO_ROOT.as_posix(),
                    env=env,
                    text=True,
                    capture_output=True,
                    timeout=per_run_timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                run_record.update(
                    {
                        "status": "timeout",
                        "elapsed_seconds": round(time.time() - run_started_at, 3),
                        "timeout_seconds": per_run_timeout_seconds,
                        "stdout_tail": (exc.stdout or "")[-4000:] if isinstance(exc.stdout, str) else "",
                        "stderr_tail": (exc.stderr or "")[-4000:] if isinstance(exc.stderr, str) else "",
                    }
                )
                runs.append(run_record)
                continue

            (run_out_dir / "batch_stdout.txt").write_text(completed.stdout, encoding="utf-8")
            (run_out_dir / "batch_stderr.txt").write_text(completed.stderr, encoding="utf-8")
            run_record.update(
                {
                    "returncode": completed.returncode,
                    "elapsed_seconds": round(time.time() - run_started_at, 3),
                    "stdout_tail": completed.stdout[-4000:],
                    "stderr_tail": completed.stderr[-4000:],
                }
            )
            metrics_path = _metrics_path(run_out_dir, tool)
            result_path = _result_path(run_out_dir, tool)
            if completed.returncode != 0:
                run_record["status"] = "failed"
            elif not metrics_path.exists():
                run_record["status"] = "missing_metrics"
            else:
                run_record["status"] = "completed"
                run_record["result_json"] = result_path.as_posix() if result_path.exists() else None
                run_record["metrics_json"] = metrics_path.as_posix()
                metrics = json.loads(metrics_path.read_text(encoding="utf-8"))
                run_record["metrics"] = {
                    "accuracy": metrics.get("accuracy"),
                    "macro_f1": metrics.get("macro_f1"),
                    "weighted_f1": metrics.get("weighted_f1"),
                    "n_joined_cells": metrics.get("n_joined_cells"),
                }
            runs.append(run_record)

    completed_runs = [run for run in runs if run["status"] == "completed"]
    payload = {
        "schema_version": CELL_TYPE_BATCH_SCHEMA_VERSION,
        "manifest_path": manifest_path.as_posix(),
        "tools": tools,
        "trial_ids": [trial["trial_id"] for trial in selected],
        "max_genes": max_genes,
        "max_reference_cells": max_reference_cells,
        "budget_preset": budget_preset,
        "per_run_timeout_seconds": per_run_timeout_seconds,
        "dry_run": dry_run,
        "run_count": len(runs),
        "completed_count": len(completed_runs),
        "failed_count": len([run for run in runs if run["status"] == "failed"]),
        "timeout_count": len([run for run in runs if run["status"] == "timeout"]),
        "skipped_count": len([run for run in runs if run["status"].startswith("skipped")]),
        "elapsed_seconds": round(time.time() - started_at, 3),
        "runs": runs,
    }
    summary_path = out_dir / "cell_type_annotation_batch_trial.v1.json"
    summary_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary_path
