#!/usr/bin/env python3
"""Run fresh bounded Agent GRN contracts for all eight GRN tools."""

from __future__ import annotations

import argparse
import concurrent.futures
import json
import os
import shlex
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


DEFAULT_PYTHON = Path("/home/indulge/envs/spatial-explorer/bin/python")
DEFAULT_OUT_ROOT = Path("outputs/grn_fresh_full8_20260609")
DEFAULT_PAUL_H5AD = Path(
    "data/derived/core5_tools/GRN/CellOracle-master/CellOracle-master/"
    "celloracle/data/anndata/Paul_etal_v202204.h5ad"
)
DEFAULT_SCING_H5AD = Path("data/derived/core5_tools/GRN/SCING-main/SCING-main/data/microglia.h5ad")
DEFAULT_DICTYS_H5AD = Path("data/datasets/SDD/SDMBench/new SDMBench dataset/osmfish_remove_excluded.h5ad")


@dataclass(frozen=True)
class GrnJob:
    tool: str
    h5ad_path: Path
    max_obs: int
    max_vars: int
    max_cells: int
    max_genes: int
    max_edges: int
    extra_args: tuple[str, ...] = ()
    timeout_seconds: int = 1800

    @property
    def out_name(self) -> str:
        return self.tool


def _default_jobs() -> list[GrnJob]:
    common = {
        "h5ad_path": DEFAULT_PAUL_H5AD,
        "max_obs": 300,
        "max_vars": 0,
        "max_cells": 120,
        "max_genes": 80,
        "max_edges": 500,
    }
    return [
        GrnJob("arboreto_grnboost2", **common),
        GrnJob("genie3", **common, timeout_seconds=2400),
        GrnJob("pyscenic_grnboost2", **common),
        GrnJob(
            "celloracle",
            h5ad_path=DEFAULT_PAUL_H5AD,
            max_obs=0,
            max_vars=0,
            max_cells=120,
            max_genes=1400,
            max_edges=500,
            extra_args=(
                "--count-layer",
                "raw_count",
                "--cluster-column",
                "louvain_annot",
                "--embedding-key",
                "X_pca",
                "--max-clusters",
                "2",
                "--min-cells-per-cluster",
                "20",
                "--bagging-number",
                "3",
                "--n-pca-dims",
                "20",
                "--knn-k",
                "10",
                "--threshold-number",
                "500",
            ),
            timeout_seconds=2400,
        ),
        GrnJob(
            "scing",
            h5ad_path=DEFAULT_SCING_H5AD,
            max_obs=80,
            max_vars=0,
            max_cells=80,
            max_genes=40,
            max_edges=500,
            extra_args=(
                "--scing-ngenes",
                "40",
                "--scing-nneighbors",
                "6",
                "--scing-npcs",
                "5",
                "--scing-subsample-perc",
                "1.0",
            ),
            timeout_seconds=1800,
        ),
        GrnJob(
            "dictys",
            h5ad_path=DEFAULT_DICTYS_H5AD,
            max_obs=80,
            max_vars=0,
            max_cells=80,
            max_genes=20,
            max_edges=500,
            timeout_seconds=1800,
        ),
        GrnJob(
            "scripro",
            h5ad_path=DEFAULT_PAUL_H5AD,
            max_obs=300,
            max_vars=0,
            max_cells=300,
            max_genes=60,
            max_edges=500,
            timeout_seconds=2400,
        ),
        GrnJob(
            "scenicplus",
            h5ad_path=DEFAULT_PAUL_H5AD,
            max_obs=120,
            max_vars=120,
            max_cells=120,
            max_genes=80,
            max_edges=500,
            timeout_seconds=1800,
        ),
    ]


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _command(job: GrnJob, out_dir: Path, python_path: Path) -> list[str]:
    return [
        python_path.as_posix(),
        "scripts/run_agent_function_grn_contract.py",
        "--tool",
        job.tool,
        "--h5ad-path",
        job.h5ad_path.as_posix(),
        "--out-dir",
        out_dir.as_posix(),
        "--max-obs",
        str(job.max_obs),
        "--max-vars",
        str(job.max_vars),
        "--max-cells",
        str(job.max_cells),
        "--max-genes",
        str(job.max_genes),
        "--max-edges",
        str(job.max_edges),
        "--n-jobs",
        "1",
        *job.extra_args,
    ]


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None


def _inspect_artifacts(out_dir: Path, tool: str) -> tuple[str, dict[str, Any]]:
    contract_path = out_dir / "agent_function_result_contract.v1.json"
    contract = _read_json(contract_path)
    if contract is None:
        return "failed", {"contract_path": contract_path.as_posix(), "error": "missing_or_unreadable_contract"}
    status = str(contract.get("status") or "missing_status")
    result_json = contract.get("result_json")
    result_payload: dict[str, Any] | None = None
    if isinstance(result_json, str) and result_json:
        result_path = out_dir / result_json
        result_payload = _read_json(result_path)
    else:
        result_path = out_dir / "csv" / "grn_adapter_bridge" / tool / "grn_result.v1.json"
        result_payload = _read_json(result_path)
    artifact = {
        "contract_path": contract_path.as_posix(),
        "contract_status": status,
        "result_json": result_path.as_posix(),
        "result_json_exists": result_path.exists(),
        "metrics": contract.get("metrics"),
        "warnings": contract.get("warnings", []),
    }
    if result_payload is not None:
        artifact["result_status"] = {
            "tool": result_payload.get("tool"),
            "n_edges": result_payload.get("n_edges"),
            "n_tfs_used": result_payload.get("n_tfs_used"),
            "n_genes_used": result_payload.get("n_genes_used"),
            "evidence_level": result_payload.get("evidence_level"),
            "benchmark_scope": result_payload.get("benchmark_scope"),
            "claim_level_egrn_ready": result_payload.get("claim_level_egrn_ready"),
            "retained_output_kind": result_payload.get("retained_output_kind"),
        }
    if status != "passed":
        return status, artifact
    metrics = contract.get("metrics") if isinstance(contract.get("metrics"), dict) else {}
    if not result_path.exists() or not isinstance(metrics, dict) or not metrics.get("n_edges"):
        return "failed", artifact
    return "passed", artifact


def _run_job(job: GrnJob, out_root: Path, python_path: Path) -> dict[str, Any]:
    out_dir = out_root / job.out_name
    out_dir.mkdir(parents=True, exist_ok=True)
    stdout_path = out_dir / "stdout.log"
    stderr_path = out_dir / "stderr.log"
    record_path = out_dir / "run_record.json"
    cmd = _command(job, out_dir, python_path)
    start = time.monotonic()
    record: dict[str, Any] = {
        "schema_version": "grn_fresh_full8_run_record.v1",
        "tool": job.tool,
        "h5ad_path": job.h5ad_path.as_posix(),
        "out_dir": out_dir.as_posix(),
        "command": " ".join(shlex.quote(part) for part in cmd),
        "started_at": _now(),
        "timeout_seconds": job.timeout_seconds,
    }
    try:
        proc = subprocess.run(
            cmd,
            cwd=Path.cwd(),
            capture_output=True,
            text=True,
            timeout=job.timeout_seconds,
            env={**os.environ, "PYTHONUNBUFFERED": "1"},
        )
        stdout_path.write_text(proc.stdout or "", encoding="utf-8")
        stderr_path.write_text(proc.stderr or "", encoding="utf-8")
        return_code: int | None = proc.returncode
        command_status = "passed" if proc.returncode == 0 else "failed"
        command_error = ""
    except subprocess.TimeoutExpired as exc:
        stdout_path.write_text(exc.stdout or "", encoding="utf-8")
        stderr_path.write_text(exc.stderr or "", encoding="utf-8")
        return_code = None
        command_status = "timeout"
        command_error = f"timed out after {job.timeout_seconds} seconds"
    artifact_status, artifact = _inspect_artifacts(out_dir, job.tool)
    status = command_status
    if command_status == "passed" and artifact_status != "passed":
        status = artifact_status
    record.update(
        {
            "status": status,
            "command_status": command_status,
            "artifact_status": artifact_status,
            "return_code": return_code,
            "error": command_error,
            "finished_at": _now(),
            "duration_seconds": round(time.monotonic() - start, 3),
            "stdout_log": stdout_path.as_posix(),
            "stderr_log": stderr_path.as_posix(),
            "artifact": artifact,
        }
    )
    record_path.write_text(json.dumps(record, indent=2, ensure_ascii=False), encoding="utf-8")
    return record


def _write_summary(out_root: Path, records: list[dict[str, Any]]) -> Path:
    merged_by_tool: dict[str, dict[str, Any]] = {}
    for record_path in sorted(out_root.glob("*/run_record.json")):
        existing = _read_json(record_path)
        if isinstance(existing, dict) and existing.get("tool"):
            merged_by_tool[str(existing["tool"])] = existing
    for record in records:
        merged_by_tool[str(record.get("tool"))] = record
    merged_records = list(merged_by_tool.values())
    status_counts: dict[str, int] = {}
    for record in merged_records:
        status = str(record.get("status") or "unknown")
        status_counts[status] = status_counts.get(status, 0) + 1
    summary = {
        "schema_version": "grn_fresh_full8_batch_summary.v1",
        "out_root": out_root.as_posix(),
        "started_count": len(merged_records),
        "completed_count": len(merged_records),
        "status_counts": status_counts,
        "records": sorted(merged_records, key=lambda row: str(row.get("tool"))),
    }
    path = out_root / "batch_summary.v1.json"
    path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-root", type=Path, default=DEFAULT_OUT_ROOT)
    parser.add_argument("--python", type=Path, default=DEFAULT_PYTHON)
    parser.add_argument("--max-workers", type=int, default=2)
    parser.add_argument("--only", action="append", default=[])
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    jobs = _default_jobs()
    if args.only:
        only = set(args.only)
        jobs = [job for job in jobs if job.tool in only]
    args.out_root.mkdir(parents=True, exist_ok=True)
    if args.dry_run:
        for job in jobs:
            print(" ".join(shlex.quote(part) for part in _command(job, args.out_root / job.out_name, args.python)))
        return

    records: list[dict[str, Any]] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max(1, int(args.max_workers))) as pool:
        future_to_job = {
            pool.submit(_run_job, job, args.out_root, args.python): job for job in jobs
        }
        for future in concurrent.futures.as_completed(future_to_job):
            record = future.result()
            records.append(record)
            summary_path = _write_summary(args.out_root, records)
            print(f"{record['tool']}: {record['status']} ({record['duration_seconds']}s)")
            print(f"updated {summary_path}")
    summary_path = _write_summary(args.out_root, records)
    print(summary_path)


if __name__ == "__main__":
    main()
