#!/usr/bin/env python3
"""Run a single-function Agent direct-template Cell Type contract."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import shutil
import traceback
from pathlib import Path

import anndata as ad

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agent_runtime.runner_audit import record_executed_code
from spatial_explorer.core5.cell_type_metrics import score_cell_type_predictions


SCHEMA_VERSION = "agent_function_result_contract.v1"
METRICS_CLAIM = "bounded_cell_type_route_metric_evidence"
CLAIM_BOUNDARY_WARNING = (
    "Cell Type accuracy/F1 metrics are bounded truth-label route metrics only; "
    "not a paper-aligned leaderboard claim."
)


def _write_json(path: Path, payload: dict) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    return path


def _relative_to_output(path: Path, out_dir: Path) -> str:
    try:
        return path.resolve().relative_to(out_dir.resolve()).as_posix()
    except ValueError:
        return path.as_posix()


def _find_result_json(out_dir: Path, tool: str) -> Path:
    expected = out_dir / "csv" / "cell_type_adapter_bridge" / tool / f"{tool}_cell_type_result.v1.json"
    if expected.exists():
        return expected
    matches = sorted((out_dir / "csv" / "cell_type_adapter_bridge").glob(f"*/{tool}_cell_type_result.v1.json"))
    if not matches:
        raise FileNotFoundError(f"missing Cell Type adapter result JSON for {tool!r} under {out_dir}")
    return matches[0]


def run_contract(
    *,
    tool: str,
    spatial_h5ad: Path,
    reference_h5ad: Path,
    out_dir: Path,
    label_column: str,
    truth_column: str | None,
    truth_csv: Path | None,
    max_obs: int,
    max_vars: int,
    max_genes: int,
    max_reference_cells: int,
) -> Path:
    tool = tool.strip().lower().replace("-", "_")
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir = out_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    adata_path = data_dir / "adata_cache.h5ad"

    adata = ad.read_h5ad(spatial_h5ad)
    if max_obs > 0:
        adata = adata[:max_obs, :].copy()
    if max_vars > 0:
        adata = adata[:, :max_vars].copy()
    adata.write_h5ad(adata_path)

    os.environ["SPATIAL_EXPLORER_CELLTYPE_TOOL"] = tool
    os.environ["SPATIAL_EXPLORER_CELLTYPE_REFERENCE_H5AD"] = reference_h5ad.as_posix()
    os.environ["SPATIAL_EXPLORER_CELLTYPE_LABEL_COLUMN"] = label_column
    os.environ["SPATIAL_EXPLORER_CELLTYPE_MAX_GENES"] = str(max_genes)
    os.environ["SPATIAL_EXPLORER_CELLTYPE_MAX_REFERENCE_CELLS"] = str(max_reference_cells)

    code = AnalystAgent._direct_cell_type_template(selected_tools=[tool])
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
            exec(compile(code, f"<agent_function_cell_type_{tool}>", "exec"), ns)
            ns["adata"].write_h5ad(adata_path)
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

    (out_dir / "agent_function_stdout.txt").write_text(stdout.getvalue(), encoding="utf-8")

    payload: dict = {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "function": "cell_type_annotation",
        "tool": tool,
        "evidence_type": "agent_direct_template",
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "reference_h5ad": reference_h5ad.as_posix(),
        "label_column": label_column,
        **code_audit,
        "subset_shape": [int(ns["adata"].n_obs), int(ns["adata"].n_vars)] if "adata" in ns else None,
        "metrics_claim": METRICS_CLAIM,
        "benchmark_claim_ready": False,
        "leaderboard_claim_ready": False,
        "warnings": [
            "single-function Agent direct template evidence; not a full Core8 chained contract",
            CLAIM_BOUNDARY_WARNING,
        ],
    }
    if error:
        payload["error"] = error
    if tool == "celltrek":
        payload["metrics_claim"] = "bounded_celltrek_coordinate_mapping_evidence"
        payload["warnings"].append(
            "CellTrek evidence is bounded scRNA-to-ST coordinate mapping; ordinary ST spot Accuracy/Macro F1 is not computed."
        )
    if status == "passed":
        try:
            result_json = _find_result_json(out_dir, tool)
        except FileNotFoundError as exc:
            status = "failed"
            payload["status"] = status
            payload["error"] = f"{type(exc).__name__}: {exc}"
            payload["warnings"].append(
                "Agent template completed without a retained adapter result JSON; likely adapter fallback was used."
            )
        else:
            result_payload = json.loads(result_json.read_text(encoding="utf-8"))
            result_csv = Path(result_payload["output_csv"])
            canonical_csv = out_dir / "csv" / "cell_type_predictions.csv"
            canonical_csv.parent.mkdir(parents=True, exist_ok=True)
            if result_csv.resolve() != canonical_csv.resolve():
                shutil.copyfile(result_csv, canonical_csv)
            payload.update(
                {
                    "result_json": _relative_to_output(result_json, out_dir),
                    "result_csv": _relative_to_output(result_csv, out_dir),
                    "canonical_prediction_csv": _relative_to_output(canonical_csv, out_dir),
                    "metrics": {
                        "mode": result_payload.get("mode"),
                        "n_cells_predicted": result_payload.get("n_cells_predicted"),
                        "n_reference_cells": result_payload.get("n_reference_cells"),
                        "n_spatial_locations": result_payload.get("n_spatial_locations"),
                        "n_genes_used": result_payload.get("n_genes_used"),
                        "label_column": result_payload.get("label_column"),
                        "mapped_coordinates_csv": _relative_to_output(Path(result_payload["mapped_coordinates_csv"]), out_dir)
                        if result_payload.get("mapped_coordinates_csv")
                        else None,
                        "metrics_claim": METRICS_CLAIM,
                        "benchmark_claim_ready": False,
                        "leaderboard_claim_ready": False,
                        "warnings": result_payload.get("warnings", []),
                    },
                }
            )
            payload["warnings"].extend(result_payload.get("warnings", []))
            if tool == "celltrek":
                payload["metrics"]["metrics_claim"] = "bounded_celltrek_coordinate_mapping_evidence"
                payload["warnings"].append(
                    "CellTrek maps reference scRNA cells to spatial coordinates; ST spot truth-label accuracy is not computed for this coordinate-mapping contract."
                )
            elif truth_csv is not None:
                metrics = score_cell_type_predictions(
                    prediction_csv=result_csv,
                    truth_csv=truth_csv,
                    truth_column=truth_column or label_column,
                )
                payload["metrics"].update(metrics)
                _write_json(
                    out_dir / f"{tool}_cell_type_metrics.v1.json",
                    {
                        "schema_version": "cell_type_annotation_metrics.v1",
                        "tool": tool,
                        "result_json": payload["result_json"],
                        "prediction_csv": payload["result_csv"],
                        "truth_csv": truth_csv.as_posix(),
                        "truth_column": truth_column or label_column,
                        **metrics,
                    },
                )
    contract_path = out_dir / "agent_function_result_contract.v1.json"
    _write_json(contract_path, payload)
    return contract_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=["celldex", "celltypist", "celltrek", "rctd", "scanpy", "scanvi", "sctype", "seurat", "singler", "spatialanno", "stamapper", "tangram"], required=True)
    parser.add_argument("--spatial-h5ad", type=Path, required=True)
    parser.add_argument("--reference-h5ad", type=Path, required=True)
    parser.add_argument("--truth-csv", type=Path)
    parser.add_argument("--truth-column")
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--label-column", default="celltype")
    parser.add_argument("--max-obs", type=int, default=0)
    parser.add_argument("--max-vars", type=int, default=0)
    parser.add_argument("--max-genes", type=int, default=500)
    parser.add_argument("--max-reference-cells", type=int, default=5000)
    args = parser.parse_args()

    contract_path = run_contract(
        tool=args.tool,
        spatial_h5ad=args.spatial_h5ad,
        reference_h5ad=args.reference_h5ad,
        out_dir=args.out_dir,
        label_column=args.label_column,
        truth_column=args.truth_column,
        truth_csv=args.truth_csv,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        max_genes=args.max_genes,
        max_reference_cells=args.max_reference_cells,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')}")


if __name__ == "__main__":
    main()
