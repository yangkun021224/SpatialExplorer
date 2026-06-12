#!/usr/bin/env python3
"""Run a single-function Agent direct-template deconvolution contract."""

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
REFERENCE_TOOLS = {
    "tangram",
    "rctd",
    "spotlight",
    "card",
    "spatialdwls",
    "spatialdecon",
    "destvi",
    "cell2location",
    "stdeconvolve",
    "stereoscope",
    "stride",
    "nmfreg",
    "spicemix",
    "dstg",
    "berglund",
    "sd2",
}
RETAINED_PREDICTION_TOOLS = {"spicemix", "stereoscope", "stride", "nmfreg", "dstg", "berglund", "sd2"}
TOOL_CHOICES = [
    "tangram",
    "rctd",
    "spotlight",
    "card",
    "spatialdwls",
    "spatialdecon",
    "destvi",
    "cell2location",
    "stdeconvolve",
    "spicemix",
    "stereoscope",
    "stride",
    "nmfreg",
    "dstg",
    "berglund",
    "sd2",
]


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
    expected = out_dir / "csv" / "deconvolution_adapter_bridge" / tool / "deconvolution_result.v1.json"
    if expected.exists():
        return expected
    matches = sorted((out_dir / "csv" / "deconvolution_adapter_bridge").glob("*/deconvolution_result.v1.json"))
    for match in matches:
        payload = json.loads(match.read_text(encoding="utf-8"))
        if str(payload.get("tool") or "").strip().lower() == tool:
            return match
    raise FileNotFoundError(f"missing deconvolution adapter result JSON for {tool!r} under {out_dir}")


def _canonical_tool(tool: str) -> str:
    tool = tool.strip().lower().replace("-", "_")
    if tool in {"spacexr", "spacexr_rctd"}:
        return "rctd"
    if tool == "spotlight_deconvolution":
        return "spotlight"
    if tool in {"cell2location_deconvolution", "cell2_location"}:
        return "cell2location"
    if tool == "scvi_destvi":
        return "destvi"
    if tool in {"spatial_dwls", "giotto_dwls"}:
        return "spatialdwls"
    if tool in {"spatial_decon", "spatialdecon_deconvolution"}:
        return "spatialdecon"
    if tool in {"st_deconvolve", "stdeconvolution"}:
        return "stdeconvolve"
    if tool == "spice_mix":
        return "spicemix"
    return tool


def run_contract(
    *,
    tool: str,
    spatial_h5ad: Path,
    reference_h5ad: Path | None,
    out_dir: Path,
    label_column: str,
    max_obs: int,
    max_vars: int,
    max_spots: int,
    max_genes: int,
    max_reference_cells: int,
    seed: int,
    retained_prediction_csv: Path | None = None,
    retained_dataset_label: str = "seqFISH_10000",
) -> Path:
    tool = _canonical_tool(tool)
    if tool in REFERENCE_TOOLS and reference_h5ad is None and retained_prediction_csv is None:
        raise ValueError(f"reference_h5ad is required for fresh original deconvolution tool {tool!r}")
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

    os.environ["SPATIAL_EXPLORER_DECONV_TOOL"] = tool
    os.environ["SPATIAL_EXPLORER_DECONV_LABEL_COLUMN"] = label_column
    os.environ["SPATIAL_EXPLORER_DECONV_MAX_SPOTS"] = str(max_spots)
    os.environ["SPATIAL_EXPLORER_DECONV_MAX_GENES"] = str(max_genes)
    os.environ["SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS"] = str(max_reference_cells)
    os.environ["SPATIAL_EXPLORER_DECONV_SEED"] = str(seed)
    if reference_h5ad is not None:
        os.environ["SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD"] = reference_h5ad.as_posix()
    else:
        os.environ.pop("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", None)
    if retained_prediction_csv is not None:
        os.environ["SPATIAL_EXPLORER_DECONV_RETAINED_PREDICTION_CSV"] = retained_prediction_csv.as_posix()
        os.environ["SPATIAL_EXPLORER_DECONV_RETAINED_DATASET_LABEL"] = retained_dataset_label
    else:
        os.environ.pop("SPATIAL_EXPLORER_DECONV_RETAINED_PREDICTION_CSV", None)
        os.environ.pop("SPATIAL_EXPLORER_DECONV_RETAINED_DATASET_LABEL", None)

    code = AnalystAgent._direct_deconvolution_template([tool])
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
            exec(compile(code, f"<agent_function_deconvolution_{tool}>", "exec"), ns)
            ns["adata"].write_h5ad(adata_path)
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

    (out_dir / "agent_function_stdout.txt").write_text(stdout.getvalue(), encoding="utf-8")

    payload: dict = {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "function": "deconvolution",
        "tool": tool,
        "evidence_type": "agent_direct_template",
        "spatial_h5ad": spatial_h5ad.as_posix(),
        "reference_h5ad": reference_h5ad.as_posix() if reference_h5ad is not None else None,
        "label_column": label_column,
        **code_audit,
        "subset_shape": [int(ns["adata"].n_obs), int(ns["adata"].n_vars)] if "adata" in ns else None,
        "warnings": [
            "single-function Agent direct template evidence; not a full Core8 chained contract",
            "JSD/RMSE scoring remains blocked until verified spot-level GT composition is available",
        ],
    }
    if error:
        payload["error"] = error
    if status == "passed":
        try:
            result_json = _find_result_json(out_dir, tool)
            result_payload = json.loads(result_json.read_text(encoding="utf-8"))
            result_csv = Path(result_payload["output_csv"])
            payload.update(
                {
                    "result_json": _relative_to_output(result_json, out_dir),
                    "result_csv": _relative_to_output(result_csv, out_dir),
                    "metrics": {
                        "mode": result_payload.get("mode"),
                        "matrix_orientation": result_payload.get("matrix_orientation"),
                        "n_spots": result_payload.get("n_spots"),
                        "n_cell_types": result_payload.get("n_cell_types"),
                        "n_genes": result_payload.get("n_genes"),
                        "metrics_claim": "blocked_without_verified_ground_truth_composition",
                        "warnings": result_payload.get("warnings", []),
                    },
                }
            )
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            payload["status"] = status
            payload["error"] = f"{type(exc).__name__}: {exc}"
    contract_path = out_dir / "agent_function_result_contract.v1.json"
    _write_json(contract_path, payload)
    return contract_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tool",
        choices=TOOL_CHOICES,
        required=True,
    )
    parser.add_argument("--spatial-h5ad", type=Path, required=True)
    parser.add_argument("--reference-h5ad", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--label-column", default="celltype_subset")
    parser.add_argument("--max-obs", type=int, default=0)
    parser.add_argument("--max-vars", type=int, default=0)
    parser.add_argument("--max-spots", type=int, default=120)
    parser.add_argument("--max-genes", type=int, default=300)
    parser.add_argument("--max-reference-cells", type=int, default=600)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--retained-prediction-csv", type=Path)
    parser.add_argument("--retained-dataset-label", default="seqFISH_10000")
    args = parser.parse_args()
    tool = _canonical_tool(args.tool)
    if tool in REFERENCE_TOOLS and args.reference_h5ad is None and args.retained_prediction_csv is None:
        parser.error(f"--reference-h5ad is required for fresh original tool {tool}")
    if tool in RETAINED_PREDICTION_TOOLS and tool not in REFERENCE_TOOLS and args.retained_prediction_csv is None:
        parser.error(f"--retained-prediction-csv is required for retained prediction tool {tool}")

    contract_path = run_contract(
        tool=tool,
        spatial_h5ad=args.spatial_h5ad,
        reference_h5ad=args.reference_h5ad,
        out_dir=args.out_dir,
        label_column=args.label_column,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        max_spots=args.max_spots,
        max_genes=args.max_genes,
        max_reference_cells=args.max_reference_cells,
        seed=args.seed,
        retained_prediction_csv=args.retained_prediction_csv,
        retained_dataset_label=args.retained_dataset_label,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')}")


if __name__ == "__main__":
    main()
