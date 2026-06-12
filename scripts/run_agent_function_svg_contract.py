#!/usr/bin/env python3
"""Run a single-function Agent direct-template SVG contract."""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import traceback
from pathlib import Path

import anndata as ad
import pandas as pd

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agent_runtime.runner_audit import record_executed_code


SCHEMA_VERSION = "agent_function_result_contract.v1"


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
    expected = out_dir / "csv" / "svg_adapter_bridge" / tool / f"{tool}_svg_result.v1.json"
    if expected.exists():
        return expected
    matches = sorted((out_dir / "csv" / "svg_adapter_bridge").glob(f"*/{tool}_svg_result.v1.json"))
    if not matches:
        raise FileNotFoundError(f"missing SVG adapter result JSON for {tool!r} under {out_dir}")
    return matches[0]


def run_contract(
    *,
    tool: str,
    h5ad_path: Path,
    out_dir: Path,
    max_obs: int,
    max_vars: int,
    max_genes: int,
    n_perms: int,
    seed: int,
) -> Path:
    tool = tool.strip().lower().replace("-", "_")
    if tool == "spark_x":
        tool = "sparkx"
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir = out_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    adata_path = data_dir / "adata_cache.h5ad"

    adata = ad.read_h5ad(h5ad_path)
    if max_obs > 0:
        adata = adata[:max_obs, :].copy()
    if max_vars > 0:
        adata = adata[:, :max_vars].copy()
    adata.write_h5ad(adata_path)

    os.environ["SPATIAL_EXPLORER_SVG_TOOL"] = tool
    os.environ["SPATIAL_EXPLORER_SVG_MAX_GENES"] = str(max_genes)
    os.environ["SPATIAL_EXPLORER_SVG_N_PERMS"] = str(n_perms)
    os.environ["SPATIAL_EXPLORER_SVG_SEED"] = str(seed)

    code = AnalystAgent._direct_svg_template([tool])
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
            exec(compile(code, f"<agent_function_svg_{tool}>", "exec"), ns)
            ns["adata"].write_h5ad(adata_path)
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

    (out_dir / "agent_function_stdout.txt").write_text(stdout.getvalue(), encoding="utf-8")

    payload: dict = {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "function": "spatial_variable_genes",
        "tool": tool,
        "evidence_type": "agent_direct_template",
        "h5ad_path": h5ad_path.as_posix(),
        **code_audit,
        "subset_shape": [int(ns["adata"].n_obs), int(ns["adata"].n_vars)] if "adata" in ns else None,
        "warnings": [
            "single-function Agent direct template evidence; not a full Core8 chained contract"
        ],
    }
    if error:
        payload["error"] = error
    if status == "passed":
        result_json = _find_result_json(out_dir, tool)
        result_payload = json.loads(result_json.read_text(encoding="utf-8"))
        result_csv = Path(result_payload["output_csv"])
        ranked_gene_csv = out_dir / "csv" / "spatial_variable_genes.csv"
        if not ranked_gene_csv.exists():
            table = pd.read_csv(result_csv)
            if "rank" not in table.columns:
                table = table.sort_values("score", ascending=False).reset_index(drop=True)
                table.insert(0, "rank", range(1, len(table) + 1))
            ranked_gene_csv.parent.mkdir(parents=True, exist_ok=True)
            table.to_csv(ranked_gene_csv, index=False)
        payload.update(
            {
                "result_json": _relative_to_output(result_json, out_dir),
                "result_csv": _relative_to_output(result_csv, out_dir),
                "ranked_gene_csv": _relative_to_output(ranked_gene_csv, out_dir),
                "metrics": {
                    "n_genes_ranked": result_payload.get("n_genes_ranked"),
                    "top_genes": result_payload.get("top_genes", [])[:10],
                },
            }
        )
    contract_path = out_dir / "agent_function_result_contract.v1.json"
    _write_json(contract_path, payload)
    return contract_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=["moran_i", "nnsvg", "scgco", "spanve", "spark", "sparkx", "spatialde", "somde"], required=True)
    parser.add_argument("--h5ad-path", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--max-obs", type=int, default=0)
    parser.add_argument("--max-vars", type=int, default=0)
    parser.add_argument("--max-genes", type=int, default=500)
    parser.add_argument("--n-perms", type=int, default=20)
    parser.add_argument("--seed", type=int, default=13)
    args = parser.parse_args()

    contract_path = run_contract(
        tool=args.tool,
        h5ad_path=args.h5ad_path,
        out_dir=args.out_dir,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        max_genes=args.max_genes,
        n_perms=args.n_perms,
        seed=args.seed,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')}")


if __name__ == "__main__":
    main()
