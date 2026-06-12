#!/usr/bin/env python3
"""Run an Agent-style SDD multi-slice adapter contract."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from scripts.run_agent_function_sdd_contract import run_contract as run_single_sdd_contract


SCHEMA_VERSION = "agent_function_result_contract.v1"
SUPPORTED_SUBJOB_STRATEGIES = {
    "slicewise_original_h5ad_jobs",
    "sample_group_combined_h5ad_jobs",
}


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _load_input_task(input_contract_path: Path, leaderboard_id: str) -> dict[str, Any]:
    payload = json.loads(input_contract_path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != "agent_runtime_sdd_multislice_input_contract.v1":
        raise ValueError("expected agent_runtime_sdd_multislice_input_contract.v1")
    for task in payload.get("tasks") or []:
        if task.get("leaderboard_id") == leaderboard_id:
            return dict(task)
    raise KeyError(f"leaderboard_id {leaderboard_id!r} not found in input contract")


def _slicewise_subjobs(task: dict[str, Any]) -> list[dict[str, Any]]:
    subjobs: list[dict[str, Any]] = []
    for group in task.get("sample_groups") or []:
        sample_id = str(group.get("sample_id") or "")
        for slice_row in group.get("original_slices") or []:
            subjobs.append(
                {
                    "subjob_id": f"{sample_id}::{slice_row.get('slice_id')}",
                    "sample_id": sample_id,
                    "slice_id": str(slice_row.get("slice_id") or ""),
                    "h5ad_path": str(slice_row.get("path") or ""),
                }
            )
    return subjobs


def _sample_group_subjobs(task: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "subjob_id": str(group.get("sample_id") or ""),
            "sample_id": str(group.get("sample_id") or ""),
            "slice_ids": list(group.get("slice_ids") or []),
            "h5ad_path": str(group.get("combined_h5ad") or ""),
        }
        for group in task.get("sample_groups") or []
    ]


def _subjobs(task: dict[str, Any], subjob_strategy: str) -> list[dict[str, Any]]:
    if subjob_strategy == "slicewise_original_h5ad_jobs":
        return _slicewise_subjobs(task)
    if subjob_strategy == "sample_group_combined_h5ad_jobs":
        return _sample_group_subjobs(task)
    raise ValueError(f"unsupported SDD subjob strategy: {subjob_strategy!r}")


def _status_counts(subjob_payloads: list[dict[str, Any]]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for payload in subjob_payloads:
        status = str(payload.get("status") or "unknown")
        counts[status] = counts.get(status, 0) + 1
    return dict(sorted(counts.items()))


def _overall_status(subjob_payloads: list[dict[str, Any]]) -> str:
    counts = _status_counts(subjob_payloads)
    if not subjob_payloads:
        return "failed"
    if any(status in counts for status in ("failed", "blocked")):
        return "failed"
    if set(counts) == {"passed"}:
        return "passed"
    return "failed"


def _resolve_subjob_file(subjob_out_dir: Path, value: Any) -> Path | None:
    text = str(value or "").strip()
    if not text:
        return None
    path = Path(text)
    if not path.is_absolute():
        path = subjob_out_dir / path
    return path if path.exists() else None


def _completed_subjob_contract(subjob_out_dir: Path) -> tuple[Path, dict[str, Any]] | None:
    contract_path = subjob_out_dir / "agent_function_result_contract.v1.json"
    if not contract_path.exists():
        return None
    try:
        payload = json.loads(contract_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    if payload.get("schema_version") != SCHEMA_VERSION:
        return None
    if payload.get("status") != "passed":
        return None
    if _resolve_subjob_file(subjob_out_dir, payload.get("result_domains_csv")) is None:
        return None
    return contract_path, payload


def _write_aggregate_domains_csv(
    *,
    tool: str,
    out_dir: Path,
    subjob_payloads: list[dict[str, Any]],
) -> str:
    rows: list[pd.DataFrame] = []
    for payload in subjob_payloads:
        if payload.get("status") != "passed":
            continue
        contract_path = Path(str(payload.get("contract_path") or ""))
        subjob_out_dir = contract_path.parent
        domains_csv = _resolve_subjob_file(
            subjob_out_dir,
            payload.get("result_domains_csv"),
        )
        if domains_csv is None:
            continue
        table = pd.read_csv(domains_csv)
        if {"spot_id", "domain"} <= set(table.columns):
            keep_columns = ["spot_id", "domain"]
            if "slice_id" in table.columns:
                keep_columns.insert(1, "slice_id")
            table = table[keep_columns].copy()
            raw_spot_id = table["spot_id"].astype(str)
            subjob_id = str(payload.get("subjob_id") or "")
            fallback_slice_id = str(payload.get("slice_id") or "")
            if "slice_id" in table.columns:
                slice_id = table["slice_id"].astype(str)
            else:
                slice_id = pd.Series([fallback_slice_id] * len(table), index=table.index)
            prefix = subjob_id
            if fallback_slice_id and not subjob_id.endswith(f"::{fallback_slice_id}"):
                prefix = f"{subjob_id}::{fallback_slice_id}"
            if not fallback_slice_id:
                table["spot_id"] = prefix + "::" + slice_id + "::" + raw_spot_id
            else:
                table["spot_id"] = prefix + "::" + raw_spot_id
            table.insert(0, "subjob_id", subjob_id)
            table.insert(1, "sample_id", str(payload.get("sample_id") or ""))
            if "slice_id" in table.columns:
                table["slice_id"] = slice_id
            else:
                table.insert(2, "slice_id", slice_id)
            table.insert(4, "raw_spot_id", raw_spot_id)
            table = table[["subjob_id", "sample_id", "slice_id", "spot_id", "raw_spot_id", "domain"]]
            rows.append(table)
    if not rows:
        return ""
    out_csv = out_dir / "csv" / f"{tool}_domains.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(rows, ignore_index=True).to_csv(out_csv, index=False)
    return out_csv.relative_to(out_dir).as_posix()


def run_multislice_contract(
    *,
    tool: str,
    leaderboard_id: str,
    input_contract_path: Path,
    subjob_strategy: str,
    out_dir: Path,
    seed: int,
    max_obs: int = 120,
    max_vars: int = 240,
    bass_burnin: int = 20,
    bass_nsample: int = 40,
    bass_n_pcs: int = 8,
    bass_min_cells: int = 2,
    bass_c_celltypes: int = 8,
    bass_timeout_sec: int = 900,
) -> Path:
    if subjob_strategy not in SUPPORTED_SUBJOB_STRATEGIES:
        raise ValueError(f"unsupported SDD subjob strategy: {subjob_strategy!r}")
    out_dir.mkdir(parents=True, exist_ok=True)
    task = _load_input_task(input_contract_path, leaderboard_id)
    subjobs = _subjobs(task, subjob_strategy)
    subjob_payloads: list[dict[str, Any]] = []

    for index, subjob in enumerate(subjobs, start=1):
        subjob_out_dir = out_dir / "subjobs" / f"{index:03d}_{subjob['subjob_id'].replace(':', '_')}"
        reused_existing_result = False
        completed = _completed_subjob_contract(subjob_out_dir)
        if completed is not None:
            contract_path, subjob_payload = completed
            reused_existing_result = True
        else:
            contract_path = run_single_sdd_contract(
                tool=tool,
                h5ad_path=Path(str(subjob["h5ad_path"])),
                out_dir=subjob_out_dir,
                dataset_name=f"{leaderboard_id}_{subjob['subjob_id']}",
                seed=seed,
                max_obs=max_obs,
                max_vars=max_vars,
                bass_burnin=bass_burnin,
                bass_nsample=bass_nsample,
                bass_n_pcs=bass_n_pcs,
                bass_min_cells=bass_min_cells,
                bass_c_celltypes=bass_c_celltypes,
                bass_timeout_sec=bass_timeout_sec,
            )
            subjob_payload = json.loads(contract_path.read_text(encoding="utf-8"))
        subjob_payloads.append(
            {
                **subjob,
                "status": subjob_payload.get("status"),
                "contract_path": contract_path.as_posix(),
                "result_domains_csv": subjob_payload.get("result_domains_csv"),
                "metrics": subjob_payload.get("metrics") or {},
                "error": subjob_payload.get("error"),
                "reused_existing_result": reused_existing_result,
            }
        )

    status_counts = _status_counts(subjob_payloads)
    aggregate_domains_csv = _write_aggregate_domains_csv(
        tool=tool,
        out_dir=out_dir,
        subjob_payloads=subjob_payloads,
    )
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "status": _overall_status(subjob_payloads),
        "function": "spatial_domain_detection",
        "tool": tool,
        "leaderboard_id": leaderboard_id,
        "evidence_type": "agent_sdd_multislice_adapter",
        "input_contract_path": input_contract_path.as_posix(),
        "subjob_strategy": subjob_strategy,
        "subjob_count": len(subjob_payloads),
        "subjob_status_counts": status_counts,
        "result_domains_csv": aggregate_domains_csv,
        "subjobs": subjob_payloads,
        "warnings": [
            "multi-slice adapter contract; each subjob delegates to the single-h5ad SDD contract runner",
            "paper-aligned aggregate metrics still require a separate scorer/arbitration step",
        ],
    }
    return _write_json(out_dir / "agent_function_result_contract.v1.json", payload)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", required=True)
    parser.add_argument("--leaderboard-id", required=True)
    parser.add_argument("--input-contract", type=Path, required=True)
    parser.add_argument("--subjob-strategy", choices=sorted(SUPPORTED_SUBJOB_STRATEGIES), required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--max-obs", type=int, default=120)
    parser.add_argument("--max-vars", type=int, default=240)
    parser.add_argument("--bass-burnin", type=int, default=20)
    parser.add_argument("--bass-nsample", type=int, default=40)
    parser.add_argument("--bass-n-pcs", type=int, default=8)
    parser.add_argument("--bass-min-cells", type=int, default=2)
    parser.add_argument("--bass-c-celltypes", type=int, default=8)
    parser.add_argument("--bass-timeout-sec", type=int, default=900)
    args = parser.parse_args()

    contract_path = run_multislice_contract(
        tool=args.tool,
        leaderboard_id=args.leaderboard_id,
        input_contract_path=args.input_contract,
        subjob_strategy=args.subjob_strategy,
        out_dir=args.out_dir,
        seed=args.seed,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        bass_burnin=args.bass_burnin,
        bass_nsample=args.bass_nsample,
        bass_n_pcs=args.bass_n_pcs,
        bass_min_cells=args.bass_min_cells,
        bass_c_celltypes=args.bass_c_celltypes,
        bass_timeout_sec=args.bass_timeout_sec,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')} subjobs={payload.get('subjob_count')}")


if __name__ == "__main__":
    main()
