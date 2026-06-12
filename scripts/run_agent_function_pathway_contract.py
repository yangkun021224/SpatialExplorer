#!/usr/bin/env python3
"""Run a single-function Agent direct-template Pathway contract."""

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
from spatial_explorer.core5.pathway_adapters import DEFAULT_GMT


SCHEMA_VERSION = "agent_function_result_contract.v1"
TOOL_CHOICES = [
    "gseapy_dual",
    "fgsea",
    "clusterprofiler_gsea",
    "decoupler_ora",
    "decoupler_activity",
    "aucell",
    "gsva",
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


def _canonical_tool(tool: str) -> str:
    key = tool.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "gseapy": "gseapy_dual",
        "gseapy_ora": "gseapy_dual",
        "gseapy_prerank": "gseapy_dual",
        "fgsea_prerank": "fgsea",
        "clusterprofiler": "clusterprofiler_gsea",
        "cluster_profiler": "clusterprofiler_gsea",
        "clusterprofiler_prerank": "clusterprofiler_gsea",
        "decoupler": "decoupler_ora",
        "decoupler_ora_enrichment": "decoupler_ora",
        "decoupler_ulm": "decoupler_activity",
        "decoupler_mlm": "decoupler_activity",
        "decoupler_zscore": "decoupler_activity",
        "aucell_activity": "aucell",
        "gsva_ssgsea": "gsva",
        "ssgsea": "gsva",
    }
    return aliases.get(key, key)


def _expected_result_json(out_dir: Path, tool: str) -> Path:
    base = out_dir / "csv" / "pathway_adapter_bridge" / tool
    return {
        "gseapy_dual": base / "pathway_dual_result.v1.json",
        "fgsea": base / "pathway_fgsea_result.v1.json",
        "clusterprofiler_gsea": base / "pathway_clusterprofiler_gsea_result.v1.json",
        "decoupler_ora": base / "pathway_decoupler_ora_result.v1.json",
        "decoupler_activity": base / "pathway_decoupler_activity_result.v1.json",
        "aucell": base / "pathway_aucell_result.v1.json",
        "gsva": base / "pathway_gsva_result.v1.json",
    }[tool]


def _find_result_json(out_dir: Path, tool: str) -> Path:
    expected = _expected_result_json(out_dir, tool)
    if expected.exists():
        return expected
    matches = sorted((out_dir / "csv" / "pathway_adapter_bridge").glob("*/pathway_*result.v1.json"))
    for match in matches:
        payload = json.loads(match.read_text(encoding="utf-8"))
        payload_tool = _canonical_tool(str(payload.get("tool") or ""))
        if payload_tool == tool:
            return match
    raise FileNotFoundError(
        f"missing Pathway adapter result JSON for {tool!r} under {out_dir}"
    )


def _primary_result_csv(payload: dict) -> str:
    for key in ("prerank_csv", "ora_csv", "activity_csv"):
        value = payload.get(key)
        if value:
            return str(value)
    return ""


def _metrics(payload: dict) -> dict:
    return {
        "n_ranked_genes": payload.get("n_ranked_genes"),
        "n_prerank_pathways": payload.get("n_prerank_pathways", 0),
        "n_ora_pathways": payload.get("n_ora_pathways", 0),
        "n_activity_pathways": payload.get("n_activity_pathways", 0),
        "top20_overlap_count": len(payload.get("top20_overlap") or []),
        "metrics_claim": "bounded_pathway_route_schema_evidence_only",
    }


def run_contract(
    *,
    tool: str,
    h5ad_path: Path,
    out_dir: Path,
    svg_csv: Path | None,
    gmt_path: Path,
    max_obs: int,
    max_vars: int,
    top_n: int,
    permutations: int,
    activity_method: str,
    auc_max_rank: int | None,
    gsva_method: str,
) -> Path:
    tool = _canonical_tool(tool)
    if tool not in TOOL_CHOICES:
        raise ValueError(f"unsupported Pathway tool {tool!r}; expected one of {TOOL_CHOICES}")
    out_dir.mkdir(parents=True, exist_ok=True)
    data_dir = out_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    csv_dir = out_dir / "csv"
    csv_dir.mkdir(parents=True, exist_ok=True)
    adata_path = data_dir / "adata_cache.h5ad"

    adata = ad.read_h5ad(h5ad_path)
    if max_obs > 0:
        adata = adata[:max_obs, :].copy()
    if max_vars > 0:
        adata = adata[:, :max_vars].copy()
    adata.write_h5ad(adata_path)

    if svg_csv is not None:
        canonical_svg = csv_dir / "spatial_variable_genes.csv"
        shutil.copyfile(svg_csv, canonical_svg)

    os.environ["SPATIAL_EXPLORER_PATHWAY_TOOL"] = tool
    os.environ["SPATIAL_EXPLORER_PATHWAY_GMT"] = Path(gmt_path).as_posix()
    os.environ["SPATIAL_EXPLORER_PATHWAY_TOP_N"] = str(top_n)
    os.environ["SPATIAL_EXPLORER_PATHWAY_PERMUTATIONS"] = str(permutations)
    os.environ["SPATIAL_EXPLORER_PATHWAY_ACTIVITY_METHOD"] = activity_method
    os.environ["SPATIAL_EXPLORER_PATHWAY_GSVA_METHOD"] = gsva_method
    if auc_max_rank is None:
        os.environ.pop("SPATIAL_EXPLORER_PATHWAY_AUC_MAX_RANK", None)
    else:
        os.environ["SPATIAL_EXPLORER_PATHWAY_AUC_MAX_RANK"] = str(auc_max_rank)

    code = AnalystAgent._direct_pathway_template(selected_tools=[tool])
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
            exec(compile(code, f"<agent_function_pathway_{tool}>", "exec"), ns)
            ns["adata"].write_h5ad(adata_path)
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

    (out_dir / "agent_function_stdout.txt").write_text(stdout.getvalue(), encoding="utf-8")

    payload: dict = {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "function": "pathway_enrichment",
        "tool": tool,
        "evidence_type": "agent_direct_template",
        "h5ad_path": h5ad_path.as_posix(),
        "svg_csv": svg_csv.as_posix() if svg_csv is not None else "",
        "gmt_path": gmt_path.as_posix(),
        **code_audit,
        "subset_shape": [int(ns["adata"].n_obs), int(ns["adata"].n_vars)] if "adata" in ns else None,
        "benchmark_claim_ready": False,
        "leaderboard_claim_ready": False,
        "warnings": [
            "single-function Agent direct template evidence; not a full Core8 chained contract",
            "Pathway evidence is bounded route/schema evidence unless a dataset-specific biological target audit marks it claim-ready",
        ],
    }
    if error:
        payload["error"] = error
    if status == "passed":
        try:
            result_json = _find_result_json(out_dir, tool)
            result_payload = json.loads(result_json.read_text(encoding="utf-8"))
            result_csv = _primary_result_csv(result_payload)
            payload.update(
                {
                    "result_json": _relative_to_output(result_json, out_dir),
                    "metrics": _metrics(result_payload),
                }
            )
            if result_csv:
                payload["result_csv"] = _relative_to_output(Path(result_csv), out_dir)
            payload["warnings"].extend(result_payload.get("warnings", []))
        except Exception as exc:  # noqa: BLE001
            payload["status"] = "failed"
            payload["error"] = f"{type(exc).__name__}: {exc}"
    contract_path = out_dir / "agent_function_result_contract.v1.json"
    _write_json(contract_path, payload)
    return contract_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=TOOL_CHOICES, required=True)
    parser.add_argument("--h5ad-path", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--svg-csv", type=Path)
    parser.add_argument("--gmt", type=Path, default=DEFAULT_GMT)
    parser.add_argument("--max-obs", type=int, default=0)
    parser.add_argument("--max-vars", type=int, default=0)
    parser.add_argument("--top-n", type=int, default=100)
    parser.add_argument("--permutations", type=int, default=20)
    parser.add_argument("--activity-method", default="ulm", choices=["ulm", "mlm", "zscore", "waggr"])
    parser.add_argument("--auc-max-rank", type=int, default=None)
    parser.add_argument("--gsva-method", default="ssgsea", choices=["ssgsea"])
    args = parser.parse_args()

    contract_path = run_contract(
        tool=args.tool,
        h5ad_path=args.h5ad_path,
        out_dir=args.out_dir,
        svg_csv=args.svg_csv,
        gmt_path=args.gmt,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        top_n=args.top_n,
        permutations=args.permutations,
        activity_method=args.activity_method,
        auc_max_rank=args.auc_max_rank,
        gsva_method=args.gsva_method,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')}")


if __name__ == "__main__":
    main()
