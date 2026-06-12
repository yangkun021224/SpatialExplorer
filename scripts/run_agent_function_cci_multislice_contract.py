#!/usr/bin/env python3
"""Run an Agent-style CCI multi-slice adapter contract."""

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

from scripts.run_agent_function_cci_contract import run_contract as run_single_cci_contract


SCHEMA_VERSION = "agent_function_result_contract.v1"
SUPPORTED_SUBJOB_STRATEGIES = {"slicewise_prepared_h5ad_jobs"}


def _write_json(path: Path, payload: dict[str, Any]) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _load_input_task(input_contract_path: Path, leaderboard_id: str) -> dict[str, Any]:
    payload = json.loads(input_contract_path.read_text(encoding="utf-8"))
    if payload.get("schema_version") != "agent_runtime_cci_multislice_input_contract.v1":
        raise ValueError("expected agent_runtime_cci_multislice_input_contract.v1")
    for task in payload.get("tasks") or []:
        if task.get("leaderboard_id") == leaderboard_id:
            return dict(task)
    raise KeyError(f"leaderboard_id {leaderboard_id!r} not found in input contract")


def _subjobs(task: dict[str, Any], slice_ids: list[str] | None) -> list[dict[str, Any]]:
    requested = set(slice_ids or [])
    subjobs: list[dict[str, Any]] = []
    for row in task.get("slices") or []:
        slice_id = str(row.get("slice_id") or "")
        if requested and slice_id not in requested:
            continue
        subjobs.append(
            {
                "subjob_id": f"{task.get('leaderboard_id')}::{slice_id}",
                "slice_id": slice_id,
                "h5ad_path": str(row.get("h5ad_path") or ""),
                "expression_csv": str(row.get("csv_path") or ""),
            }
        )
    return subjobs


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


def _write_aggregate_cci_csv(
    *,
    out_dir: Path,
    subjob_payloads: list[dict[str, Any]],
) -> str:
    rows: list[pd.DataFrame] = []
    for payload in subjob_payloads:
        if payload.get("status") != "passed":
            continue
        contract_path = Path(str(payload.get("contract_path") or ""))
        subjob_out_dir = contract_path.parent
        cci_csv = _resolve_subjob_file(
            subjob_out_dir,
            payload.get("canonical_result_csv") or payload.get("result_csv"),
        )
        if cci_csv is None:
            continue
        table = pd.read_csv(cci_csv)
        table.insert(0, "subjob_id", str(payload.get("subjob_id") or ""))
        table.insert(1, "slice_id", str(payload.get("slice_id") or ""))
        rows.append(table)
    if not rows:
        return ""
    out_csv = out_dir / "csv" / "cell_communication.csv"
    out_csv.parent.mkdir(parents=True, exist_ok=True)
    pd.concat(rows, ignore_index=True).to_csv(out_csv, index=False)
    return out_csv.relative_to(out_dir).as_posix()


def run_multislice_contract(
    *,
    tool: str,
    leaderboard_id: str,
    input_contract_path: Path,
    subjob_strategy: str,
    slice_ids: list[str] | None,
    out_dir: Path,
    seed: int,
    max_obs: int = 0,
    max_vars: int = 0,
    max_cells: int = 48,
    max_genes: int = 256,
    max_interactions: int = 40,
    num_epoch: int = 1,
    hidden: int = 32,
    k: int = 4,
    timeout_seconds: int = 900,
) -> Path:
    if subjob_strategy not in SUPPORTED_SUBJOB_STRATEGIES:
        raise ValueError(f"unsupported CCI subjob strategy: {subjob_strategy!r}")
    out_dir.mkdir(parents=True, exist_ok=True)
    task = _load_input_task(input_contract_path, leaderboard_id)
    subjobs = _subjobs(task, slice_ids)
    subjob_payloads: list[dict[str, Any]] = []

    for index, subjob in enumerate(subjobs, start=1):
        subjob_out_dir = out_dir / "subjobs" / f"{index:03d}_{subjob['subjob_id'].replace(':', '_')}"
        contract_path = run_single_cci_contract(
            tool=tool,
            h5ad_path=Path(str(subjob["h5ad_path"])),
            out_dir=subjob_out_dir,
            expression_csv=Path(str(subjob["expression_csv"])),
            max_obs=max_obs,
            max_vars=max_vars,
            max_cells=max_cells,
            max_genes=max_genes,
            max_interactions=max_interactions,
            num_epoch=num_epoch,
            hidden=hidden,
            k=k,
            seed=seed,
            timeout_seconds=timeout_seconds,
        )
        subjob_payload = json.loads(contract_path.read_text(encoding="utf-8"))
        subjob_payloads.append(
            {
                **subjob,
                "status": subjob_payload.get("status"),
                "contract_path": contract_path.as_posix(),
                "canonical_result_csv": subjob_payload.get("canonical_result_csv"),
                "result_csv": subjob_payload.get("result_csv"),
                "metrics": subjob_payload.get("metrics") or {},
                "error": subjob_payload.get("error"),
            }
        )

    aggregate_csv = _write_aggregate_cci_csv(out_dir=out_dir, subjob_payloads=subjob_payloads)
    payload: dict[str, Any] = {
        "schema_version": SCHEMA_VERSION,
        "status": _overall_status(subjob_payloads),
        "function": "cell_communication",
        "tool": tool,
        "leaderboard_id": leaderboard_id,
        "evidence_type": "agent_cci_multislice_adapter",
        "input_contract_path": input_contract_path.as_posix(),
        "subjob_strategy": subjob_strategy,
        "subjob_count": len(subjob_payloads),
        "subjob_status_counts": _status_counts(subjob_payloads),
        "canonical_result_csv": aggregate_csv,
        "subjobs": subjob_payloads,
        "warnings": [
            "multi-slice adapter contract; each subjob delegates to the single-h5ad CCI contract runner",
            "paper-aligned CCI metrics still require the post-run scorer and claim gate",
        ],
    }
    return _write_json(out_dir / "agent_function_result_contract.v1.json", payload)


def _parse_slice_ids(value: str) -> list[str] | None:
    if not value:
        return None
    return [item.strip() for item in value.split(",") if item.strip()]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", required=True)
    parser.add_argument("--leaderboard-id", required=True)
    parser.add_argument("--input-contract", type=Path, required=True)
    parser.add_argument("--subjob-strategy", choices=sorted(SUPPORTED_SUBJOB_STRATEGIES), required=True)
    parser.add_argument("--slice-ids", default="")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--max-obs", type=int, default=0)
    parser.add_argument("--max-vars", type=int, default=0)
    parser.add_argument("--max-cells", type=int, default=48)
    parser.add_argument("--max-genes", type=int, default=256)
    parser.add_argument("--max-interactions", type=int, default=40)
    parser.add_argument("--num-epoch", type=int, default=1)
    parser.add_argument("--hidden", type=int, default=32)
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument("--timeout-seconds", type=int, default=900)
    args = parser.parse_args()

    contract_path = run_multislice_contract(
        tool=args.tool,
        leaderboard_id=args.leaderboard_id,
        input_contract_path=args.input_contract,
        subjob_strategy=args.subjob_strategy,
        slice_ids=_parse_slice_ids(args.slice_ids),
        out_dir=args.out_dir,
        seed=args.seed,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        max_cells=args.max_cells,
        max_genes=args.max_genes,
        max_interactions=args.max_interactions,
        num_epoch=args.num_epoch,
        hidden=args.hidden,
        k=args.k,
        timeout_seconds=args.timeout_seconds,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')} subjobs={payload.get('subjob_count')}")


if __name__ == "__main__":
    main()
