#!/usr/bin/env python3
"""Run a single-function Agent direct-template GRN contract."""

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
TOOL_CHOICES = [
    "arboreto_grnboost2",
    "genie3",
    "pyscenic_grnboost2",
    "celloracle",
    "scing",
    "scripro",
    "dictys",
    "scenicplus",
]
BLOCKABLE_TOOL_CHOICES: set[str] = set()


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
        "arboreto": "arboreto_grnboost2",
        "grnboost2": "arboreto_grnboost2",
        "pyscenic": "pyscenic_grnboost2",
        "pyscenic_grn": "pyscenic_grnboost2",
        "cell_oracle": "celloracle",
        "genie": "genie3",
        "genie_3": "genie3",
        "scing": "scing",
        "scripro": "scripro",
        "scri_pro": "scripro",
        "scenic_plus": "scenicplus",
    }
    return aliases.get(key, key)


def _find_result_json(out_dir: Path, tool: str) -> Path:
    base = out_dir / "csv" / "grn_adapter_bridge" / tool
    expected = base / "grn_result.v1.json"
    if expected.exists():
        return expected
    matches = sorted((out_dir / "csv" / "grn_adapter_bridge").glob("*/grn_result.v1.json"))
    for match in matches:
        payload = json.loads(match.read_text(encoding="utf-8"))
        if _canonical_tool(str(payload.get("tool") or "")) == tool:
            return match
    raise FileNotFoundError(f"missing GRN adapter result JSON for {tool!r} under {out_dir}")


def run_contract(
    *,
    tool: str,
    h5ad_path: Path,
    out_dir: Path,
    max_obs: int,
    max_vars: int,
    max_cells: int,
    max_genes: int,
    max_edges: int,
    count_layer: str | None,
    base_grn_path: Path | None,
    cluster_column: str | None,
    embedding_key: str | None,
    max_clusters: int,
    min_cells_per_cluster: int,
    bagging_number: int,
    alpha: float,
    n_pca_dims: int,
    knn_k: int,
    threshold_number: int,
    n_jobs: int,
    seed: int,
    scing_ngenes: int,
    scing_nneighbors: int,
    scing_npcs: int,
    scing_subsample_perc: float,
    scing_source_dir: Path | None,
) -> Path:
    tool = _canonical_tool(tool)
    if tool not in TOOL_CHOICES:
        raise ValueError(f"unsupported GRN tool {tool!r}; expected one of {TOOL_CHOICES}")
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

    os.environ["SPATIAL_EXPLORER_GRN_TOOL"] = tool
    os.environ["SPATIAL_EXPLORER_GRN_MAX_CELLS"] = str(max_cells)
    os.environ["SPATIAL_EXPLORER_GRN_MAX_GENES"] = str(max_genes)
    os.environ["SPATIAL_EXPLORER_GRN_MAX_EDGES"] = str(max_edges)
    os.environ["SPATIAL_EXPLORER_GRN_SEED"] = str(seed)
    os.environ["SPATIAL_EXPLORER_GRN_THREADS"] = str(n_jobs)
    if tool == "scing":
        os.environ["SPATIAL_EXPLORER_SCING_NGENES"] = str(scing_ngenes)
        os.environ["SPATIAL_EXPLORER_SCING_NNEIGHBORS"] = str(scing_nneighbors)
        os.environ["SPATIAL_EXPLORER_SCING_NPCS"] = str(scing_npcs)
        os.environ["SPATIAL_EXPLORER_SCING_SUBSAMPLE_PERC"] = str(scing_subsample_perc)
        if scing_source_dir is not None:
            os.environ["SPATIAL_EXPLORER_SCING_SOURCE_DIR"] = scing_source_dir.as_posix()
        else:
            os.environ.pop("SPATIAL_EXPLORER_SCING_SOURCE_DIR", None)
    if tool == "celloracle":
        if count_layer:
            os.environ["SPATIAL_EXPLORER_CELLORACLE_COUNT_LAYER"] = count_layer
        else:
            os.environ.pop("SPATIAL_EXPLORER_CELLORACLE_COUNT_LAYER", None)
        if base_grn_path is not None:
            os.environ["SPATIAL_EXPLORER_CELLORACLE_BASE_GRN"] = base_grn_path.as_posix()
        else:
            os.environ.pop("SPATIAL_EXPLORER_CELLORACLE_BASE_GRN", None)
        if cluster_column:
            os.environ["SPATIAL_EXPLORER_CELLORACLE_CLUSTER_COLUMN"] = cluster_column
        else:
            os.environ.pop("SPATIAL_EXPLORER_CELLORACLE_CLUSTER_COLUMN", None)
        if embedding_key:
            os.environ["SPATIAL_EXPLORER_CELLORACLE_EMBEDDING_KEY"] = embedding_key
        else:
            os.environ.pop("SPATIAL_EXPLORER_CELLORACLE_EMBEDDING_KEY", None)
        os.environ["SPATIAL_EXPLORER_CELLORACLE_MAX_CLUSTERS"] = str(max_clusters)
        os.environ["SPATIAL_EXPLORER_CELLORACLE_MIN_CELLS_PER_CLUSTER"] = str(min_cells_per_cluster)
        os.environ["SPATIAL_EXPLORER_CELLORACLE_BAGGING"] = str(bagging_number)
        os.environ["SPATIAL_EXPLORER_CELLORACLE_ALPHA"] = str(alpha)
        os.environ["SPATIAL_EXPLORER_CELLORACLE_N_PCA_DIMS"] = str(n_pca_dims)
        os.environ["SPATIAL_EXPLORER_CELLORACLE_KNN_K"] = str(knn_k)
        os.environ["SPATIAL_EXPLORER_CELLORACLE_THRESHOLD_NUMBER"] = str(threshold_number)

    code = AnalystAgent._direct_grn_template([tool])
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
            exec(compile(code, f"<agent_function_grn_{tool}>", "exec"), ns)
            ns["adata"].write_h5ad(adata_path)
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

    (out_dir / "agent_function_stdout.txt").write_text(stdout.getvalue(), encoding="utf-8")

    payload: dict = {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "function": "gene_regulatory_network",
        "tool": tool,
        "evidence_type": "agent_direct_template",
        "h5ad_path": h5ad_path.as_posix(),
        **code_audit,
        "subset_shape": [int(ns["adata"].n_obs), int(ns["adata"].n_vars)] if "adata" in ns else None,
        "benchmark_claim_ready": False,
        "leaderboard_claim_ready": False,
        "warnings": [
            "single-function Agent direct template evidence; not a full Core8 chained contract",
            "GRN evidence is route/schema/interpretation evidence unless a prior-network truth audit marks it claim-ready",
        ],
    }
    if error:
        payload["error"] = error
    if status == "passed":
        try:
            result_json = _find_result_json(out_dir, tool)
            result_payload = json.loads(result_json.read_text(encoding="utf-8"))
            if result_payload.get("blocked_by_resources"):
                payload.update(
                    {
                        "status": "blocked",
                        "result_json": _relative_to_output(result_json, out_dir),
                        "blocked_by_resources": True,
                        "blocked_by_runtime_dependencies": result_payload.get(
                            "blocked_by_runtime_dependencies", True
                        ),
                        "blocked_by_benchmark_test_resource": result_payload.get(
                            "blocked_by_benchmark_test_resource", False
                        ),
                        "required_to_execute_tool": result_payload.get("required_to_execute_tool", True),
                        "required_resources_are_benchmark_only": result_payload.get(
                            "required_resources_are_benchmark_only", False
                        ),
                        "blocker_category": result_payload.get("blocker_category"),
                        "blocker_reason": result_payload.get("blocker_reason"),
                        "blockers": result_payload.get("blockers", []),
                        "required_resources": result_payload.get("required_resources", []),
                        "resource_audit": result_payload.get("resource_audit", {}),
                        "metrics": {
                            "n_edges": 0,
                            "n_tfs_used": 0,
                            "n_genes_used": result_payload.get("n_genes_used"),
                            "metrics_claim": "agent_route_blocked_no_algorithm_output",
                        },
                    }
                )
                payload["warnings"].extend(result_payload.get("warnings", []))
            else:
                result_csv = Path(result_payload["output_csv"])
                payload.update(
                    {
                        "result_json": _relative_to_output(result_json, out_dir),
                        "result_csv": _relative_to_output(result_csv, out_dir),
                        "metrics": {
                            "n_edges": result_payload.get("n_edges"),
                            "n_tfs_used": result_payload.get("n_tfs_used"),
                            "n_genes_used": result_payload.get("n_genes_used"),
                            "n_clusters_used": result_payload.get("n_clusters_used"),
                            "metrics_claim": "route_schema_evidence_only",
                        },
                    }
                )
                payload["warnings"].extend(result_payload.get("warnings", []))
        except Exception as exc:  # noqa: BLE001
            payload["status"] = "failed"
            payload["error"] = f"{type(exc).__name__}: {exc}"
    if tool in BLOCKABLE_TOOL_CHOICES and payload.get("status") == "passed":
        payload["status"] = "failed"
        payload["error"] = "blockable GRN tool unexpectedly passed without a blocked_by_resources contract"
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
    parser.add_argument("--max-cells", type=int, default=120)
    parser.add_argument("--max-genes", type=int, default=1400)
    parser.add_argument("--max-edges", type=int, default=2000)
    parser.add_argument("--count-layer")
    parser.add_argument("--base-grn-path", type=Path)
    parser.add_argument("--cluster-column")
    parser.add_argument("--embedding-key")
    parser.add_argument("--max-clusters", type=int, default=2)
    parser.add_argument("--min-cells-per-cluster", type=int, default=20)
    parser.add_argument("--bagging-number", type=int, default=3)
    parser.add_argument("--alpha", type=float, default=10)
    parser.add_argument("--n-pca-dims", type=int, default=20)
    parser.add_argument("--knn-k", type=int, default=10)
    parser.add_argument("--threshold-number", type=int, default=1000)
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--scing-ngenes", type=int, default=80)
    parser.add_argument("--scing-nneighbors", type=int, default=8)
    parser.add_argument("--scing-npcs", type=int, default=5)
    parser.add_argument("--scing-subsample-perc", type=float, default=1.0)
    parser.add_argument("--scing-source-dir", type=Path)
    args = parser.parse_args()

    contract_path = run_contract(
        tool=args.tool,
        h5ad_path=args.h5ad_path,
        out_dir=args.out_dir,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        max_cells=args.max_cells,
        max_genes=args.max_genes,
        max_edges=args.max_edges,
        count_layer=args.count_layer,
        base_grn_path=args.base_grn_path,
        cluster_column=args.cluster_column,
        embedding_key=args.embedding_key,
        max_clusters=args.max_clusters,
        min_cells_per_cluster=args.min_cells_per_cluster,
        bagging_number=args.bagging_number,
        alpha=args.alpha,
        n_pca_dims=args.n_pca_dims,
        knn_k=args.knn_k,
        threshold_number=args.threshold_number,
        n_jobs=args.n_jobs,
        seed=args.seed,
        scing_ngenes=args.scing_ngenes,
        scing_nneighbors=args.scing_nneighbors,
        scing_npcs=args.scing_npcs,
        scing_subsample_perc=args.scing_subsample_perc,
        scing_source_dir=args.scing_source_dir,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')}")


if __name__ == "__main__":
    main()
