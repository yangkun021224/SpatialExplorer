#!/usr/bin/env python3
"""Run a single-function Agent direct-template QC contract."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import traceback
from pathlib import Path

import anndata as ad

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agent_runtime.runner_audit import record_executed_code


SCHEMA_VERSION = "agent_function_result_contract.v1"
TOOL_CHOICES = ["scrublet", "soupx", "cellbender", "dropletutils", "scdblfinder", "singlecelltk"]


def _write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _relative_to_output(path: Path, out_dir: Path) -> str:
    try:
        return path.resolve().relative_to(out_dir.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _canonical_tool(tool: str) -> str:
    key = tool.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "soup_x": "soupx",
        "soup": "soupx",
        "scrublet_doublet": "scrublet",
        "cell_bender": "cellbender",
        "single_cell_tk": "singlecelltk",
        "singlecell_toolkit": "singlecelltk",
    }
    return aliases.get(key, key)


def _slice_vars_with_prefixes(adata: ad.AnnData, max_vars: int, prefixes: tuple[str, ...]) -> ad.AnnData:
    if max_vars <= 0 or adata.n_vars <= max_vars:
        return adata.copy()
    selected = set(range(max_vars))
    for idx, name in enumerate(adata.var_names.astype(str)):
        upper = name.upper()
        if any(upper.startswith(prefix.upper()) for prefix in prefixes):
            selected.add(idx)
    return adata[:, sorted(selected)].copy()


def _find_result_json(out_dir: Path, tool: str) -> Path:
    base = out_dir / "csv" / "qc_adapter_bridge" / tool
    expected = {
        "scrublet": base / "qc_scrublet_doublets.v1.json",
        "soupx": base / "qc_soupx_adjusted_counts.v1.json",
        "cellbender": base / "qc_cellbender_result.v1.json",
        "dropletutils": base / "qc_dropletutils_emptydrops.v1.json",
        "scdblfinder": base / "qc_scdblfinder_doublets.v1.json",
        "singlecelltk": base / "qc_singlecelltk_per_cell_qc.v1.json",
    }.get(tool)
    if expected is not None and expected.exists():
        return expected
    matches = sorted((out_dir / "csv" / "qc_adapter_bridge").glob(f"{tool}/*.json"))
    if matches:
        return matches[0]
    raise FileNotFoundError(f"missing QC adapter result JSON for {tool!r} under {out_dir}")


def run_contract(
    *,
    tool: str,
    h5ad_path: Path,
    out_dir: Path,
    max_obs: int,
    max_vars: int,
    contamination_fraction: float,
    seed: int,
    cellbender_raw_h5: Path | None = None,
) -> Path:
    tool = _canonical_tool(tool)
    if tool not in TOOL_CHOICES:
        raise ValueError(f"unsupported QC tool {tool!r}; expected one of {TOOL_CHOICES}")
    if tool == "cellbender" and cellbender_raw_h5 is None:
        raise ValueError("cellbender_raw_h5 is required for QC tool 'cellbender'")
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir = out_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    adata_path = data_dir / "adata_cache.h5ad"

    adata = ad.read_h5ad(h5ad_path)
    if max_obs > 0:
        adata = adata[:max_obs, :].copy()
    if max_vars > 0:
        if tool == "singlecelltk":
            adata = _slice_vars_with_prefixes(adata, max_vars, ("MT-",))
        else:
            adata = adata[:, :max_vars].copy()
    adata.write_h5ad(adata_path)

    os.environ["SPATIAL_EXPLORER_QC_TOOL"] = tool
    os.environ["SPATIAL_EXPLORER_QC_MAX_CELLS"] = str(max_obs if max_obs > 0 else adata.n_obs)
    os.environ["SPATIAL_EXPLORER_QC_MAX_GENES"] = str(max_vars if max_vars > 0 else adata.n_vars)
    os.environ["SPATIAL_EXPLORER_QC_SOUPX_CONTAMINATION"] = str(contamination_fraction)
    os.environ["SPATIAL_EXPLORER_QC_DROPLETUTILS_FDR"] = "0.01"
    os.environ["SPATIAL_EXPLORER_QC_DROPLETUTILS_LOWER_UMI"] = os.getenv(
        "SPATIAL_EXPLORER_QC_DROPLETUTILS_LOWER_UMI", "10"
    )
    os.environ["SPATIAL_EXPLORER_QC_SEED"] = str(seed)
    if cellbender_raw_h5 is not None:
        os.environ["SPATIAL_EXPLORER_CELLBENDER_RAW_H5"] = Path(cellbender_raw_h5).as_posix()

    code = AnalystAgent._direct_qc_template()
    code_audit = record_executed_code(out_dir=out_dir, code=code)
    stdout = io.StringIO()
    status = "passed"
    error = None
    ns = {
        "adata": adata,
        "ADATA_PATH": str(adata_path),
        "output_h5ad_path": str(adata_path),
    }
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stdout):
        try:
            exec(compile(code, f"<agent_function_qc_{tool}>", "exec"), ns)
            ns["adata"].write_h5ad(adata_path)
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

    (out_dir / "agent_function_stdout.txt").write_text(stdout.getvalue(), encoding="utf-8")

    payload: dict = {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "function": "quality_control",
        "tool": tool,
        "evidence_type": "agent_direct_template",
        "h5ad_path": h5ad_path.as_posix(),
        **code_audit,
        "subset_shape": [int(ns["adata"].n_obs), int(ns["adata"].n_vars)] if "adata" in ns else None,
        "benchmark_claim_ready": False,
        "leaderboard_claim_ready": False,
        "warnings": [
            "single-function Agent direct template evidence; not a full Core8 chained contract",
            "QC metrics are bounded route/schema evidence unless an audit explicitly marks them claim-ready",
        ],
    }
    if error:
        payload["error"] = error
    if status == "passed":
        try:
            result_json = _find_result_json(out_dir, tool)
            result_payload = json.loads(result_json.read_text(encoding="utf-8"))
            result_csv_value = result_payload.get("output_csv") or result_payload.get("metrics_csv")
            payload.update(
                {
                    "result_json": _relative_to_output(result_json, out_dir),
                    "metrics": result_payload.get("metrics", {}),
                }
            )
            if result_csv_value:
                payload["result_csv"] = _relative_to_output(Path(result_csv_value), out_dir)
            if "output_h5ad" in result_payload:
                payload["result_h5ad"] = _relative_to_output(Path(result_payload["output_h5ad"]), out_dir)
            if "output_h5" in result_payload:
                payload["result_h5"] = _relative_to_output(Path(result_payload["output_h5"]), out_dir)
            if "filtered_h5" in result_payload:
                payload["result_filtered_h5"] = _relative_to_output(Path(result_payload["filtered_h5"]), out_dir)
            payload["warnings"].extend(result_payload.get("warnings", []))
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            payload["status"] = status
            payload["error"] = f"{type(exc).__name__}: {exc}"
    contract_path = out_dir / "agent_function_result_contract.v1.json"
    _write_json(contract_path, payload)
    return contract_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=TOOL_CHOICES, required=True)
    parser.add_argument("--h5ad-path", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--max-obs", type=int, default=0)
    parser.add_argument("--max-vars", type=int, default=0)
    parser.add_argument("--contamination-fraction", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--cellbender-raw-h5", type=Path)
    args = parser.parse_args()

    contract_path = run_contract(
        tool=args.tool,
        h5ad_path=args.h5ad_path,
        out_dir=args.out_dir,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        contamination_fraction=args.contamination_fraction,
        seed=args.seed,
        cellbender_raw_h5=args.cellbender_raw_h5,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')}")


if __name__ == "__main__":
    main()
