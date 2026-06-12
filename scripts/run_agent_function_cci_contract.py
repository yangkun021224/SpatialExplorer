#!/usr/bin/env python3
"""Run a single-function Agent direct-template CCI contract."""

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
from spatial_explorer.core5.cci_metrics import (
    build_native_pathway_predictions_from_lr,
    score_pathway_f1,
)


SCHEMA_VERSION = "agent_function_result_contract.v1"
TOOL_CHOICES = [
    "cellchat",
    "cellnest",
    "cellphonedb",
    "commot",
    "commot_lr_coexpression",
    "commot_native_spatial_communication",
    "spacci",
    "spatialdm",
]


def _configure_headless_runtime_env() -> None:
    """Keep GUI-capable libraries from loading display backends in batch runs."""
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("MPLBACKEND", "Agg")
    os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "0")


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
    tool = tool.strip().lower().replace("-", "_").replace(" ", "_")
    aliases = {
        "commot": "commot_lr_coexpression",
        "commot_lr": "commot_lr_coexpression",
        "lr_coexpression": "commot_lr_coexpression",
        "commot_native": "commot_native_spatial_communication",
        "native_commot": "commot_native_spatial_communication",
        "cellphonedb_statistical": "cellphonedb",
        "cpdb": "cellphonedb",
        "spacci_global_pvalue": "spacci",
        "spatialdm_global": "spatialdm",
        "spatialdm_global_zscore": "spatialdm",
        "cellnest_bounded_attention": "cellnest",
    }
    return aliases.get(tool, tool)


def _tool_config(method_config: dict, tool: str) -> dict:
    config = method_config.get(tool)
    if isinstance(config, dict):
        return dict(config)
    return {}


def _set_env_if_present(name: str, config: dict, key: str) -> None:
    if key not in config or config[key] is None:
        return
    value = config[key]
    if isinstance(value, bool):
        os.environ[name] = "1" if value else "0"
    else:
        os.environ[name] = str(value)


def _configure_cci_method_env(tool: str, method_config: dict) -> None:
    """Apply paper-aligned method config to the direct-template adapter env."""
    if not method_config:
        return
    if tool == "spacci":
        config = _tool_config(method_config, "spacci")
        mapping = {
            "species": "SPATIAL_EXPLORER_CCI_SPACCI_SPECIES",
            "database": "SPATIAL_EXPLORER_CCI_SPACCI_DATABASE",
            "percentage": "SPATIAL_EXPLORER_CCI_SPACCI_PERCENTAGE",
            "pvalue": "SPATIAL_EXPLORER_CCI_SPACCI_PVALUE",
            "timeout_seconds": "SPATIAL_EXPLORER_CCI_SPACCI_TIMEOUT_SECONDS",
        }
        for key, env_name in mapping.items():
            _set_env_if_present(env_name, config, key)
    elif tool == "cellphonedb":
        config = _tool_config(method_config, "cellphonedb")
        mapping = {
            "iterations": "SPATIAL_EXPLORER_CCI_CELLPHONEDB_ITERATIONS",
            "threads": "SPATIAL_EXPLORER_CCI_CELLPHONEDB_THREADS",
            "threshold": "SPATIAL_EXPLORER_CCI_CELLPHONEDB_THRESHOLD",
            "pvalue": "SPATIAL_EXPLORER_CCI_CELLPHONEDB_PVALUE",
            "separator": "SPATIAL_EXPLORER_CCI_CELLPHONEDB_SEPARATOR",
            "expose_generic_pvalue": "SPATIAL_EXPLORER_CCI_CELLPHONEDB_EXPOSE_GENERIC_PVALUE",
        }
        for key, env_name in mapping.items():
            _set_env_if_present(env_name, config, key)
    elif tool == "spatialdm":
        config = _tool_config(method_config, "spatialdm")
        mapping = {
            "species": "SPATIAL_EXPLORER_CCI_SPATIALDM_SPECIES",
            "min_cell": "SPATIAL_EXPLORER_CCI_SPATIALDM_MIN_CELL",
            "n_perm": "SPATIAL_EXPLORER_CCI_SPATIALDM_N_PERM",
            "nproc": "SPATIAL_EXPLORER_CCI_SPATIALDM_NPROC",
            "expose_generic_pvalue": "SPATIAL_EXPLORER_CCI_SPATIALDM_EXPOSE_GENERIC_PVALUE",
        }
        for key, env_name in mapping.items():
            _set_env_if_present(env_name, config, key)
    elif tool == "commot_native_spatial_communication":
        config = _tool_config(method_config, "commot")
        mapping = {
            "database": "SPATIAL_EXPLORER_CCI_NATIVE_DATABASE",
            "species": "SPATIAL_EXPLORER_CCI_NATIVE_SPECIES",
            "dis_thr": "SPATIAL_EXPLORER_CCI_NATIVE_DIS_THR",
            "max_lr_pairs": "SPATIAL_EXPLORER_CCI_NATIVE_MAX_LR_PAIRS",
        }
        for key, env_name in mapping.items():
            _set_env_if_present(env_name, config, key)


def _find_result_json(out_dir: Path, tool: str) -> Path:
    expected = out_dir / "csv" / "cell_communication_adapter_bridge" / tool / "cci_result.v1.json"
    if expected.exists():
        return expected
    matches = sorted((out_dir / "csv" / "cell_communication_adapter_bridge").glob("*/cci_result.v1.json"))
    for match in matches:
        payload = json.loads(match.read_text(encoding="utf-8"))
        payload_tool = _canonical_tool(str(payload.get("tool") or ""))
        if payload_tool == tool:
            return match
    raise FileNotFoundError(f"missing CCI adapter result JSON for {tool!r} under {out_dir}")


def _apply_spatial_proxy_fallback_payload(
    payload: dict,
    *,
    out_dir: Path,
    paper_aligned: bool = False,
) -> bool:
    proxy_csv = out_dir / "csv" / "inter_domain_spatial_contacts.csv"
    if not proxy_csv.exists():
        return False
    canonical_csv = out_dir / "csv" / "cell_communication.csv"
    if paper_aligned:
        canonical_result_csv = None
        status = "failed"
        metrics_claim = "paper_aligned_pathway_f1_unavailable"
        benchmark_claim_ready = False
        gate = {
            "passed": False,
            "blockers": ["paper_aligned_proxy_fallback_not_claimable"],
            "scope": "paper_aligned_pathway_f1",
        }
        warnings = [
            "Adapter did not produce a retained pathway-level CCI result JSON; spatial-contact proxy fallback was retained as diagnostic evidence only.",
            "Spatial-contact proxy output is not a paper-aligned pathway F1 input and must not be scored or claimed.",
        ]
        payload["error"] = "paper-aligned CCI adapter did not produce pathway-level predictions"
    else:
        canonical_csv.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(proxy_csv, canonical_csv)
        canonical_result_csv = _relative_to_output(canonical_csv, out_dir)
        status = "passed"
        metrics_claim = "route_schema_evidence_only"
        benchmark_claim_ready = False
        gate = {
            "passed": False,
            "blockers": ["route_schema_evidence_only_not_paper_claim"],
            "scope": "route_schema_evidence_only",
        }
        warnings = [
            "Adapter did not produce a retained CCI result JSON; spatial-contact proxy fallback was retained.",
            "Spatial-contact proxy output is not a CCI leaderboard or paper-aligned F1 claim.",
        ]
    payload.update(
        {
            "status": status,
            "result_json": None,
            "result_csv": _relative_to_output(proxy_csv, out_dir),
            "canonical_result_csv": canonical_result_csv,
            "metrics": {
                "mode": "spatial_contact_proxy_fallback",
                "metrics_claim": metrics_claim,
                "benchmark_claim_ready": benchmark_claim_ready,
                "metric_claim_gate": gate,
                "warnings": warnings,
            },
        }
    )
    payload["warnings"].extend(payload["metrics"]["warnings"])
    if not paper_aligned:
        payload.pop("error", None)
    return True


def run_contract(
    *,
    tool: str,
    h5ad_path: Path,
    out_dir: Path,
    expression_csv: Path | None,
    max_obs: int,
    max_vars: int,
    max_cells: int,
    max_genes: int,
    max_interactions: int,
    num_epoch: int,
    hidden: int,
    k: int,
    seed: int,
    timeout_seconds: int,
    truth_json: Path | None = None,
    paper_aligned: bool = False,
    paper_aligned_dataset_id: str = "",
    method_config_json: Path | None = None,
) -> Path:
    _configure_headless_runtime_env()
    tool = _canonical_tool(tool)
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

    os.environ["SPATIAL_EXPLORER_CCI_TOOL"] = tool
    os.environ["SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS"] = str(max_interactions)
    os.environ["SPATIAL_EXPLORER_CCI_NATIVE_MAX_CELLS"] = str(max_cells)
    if expression_csv is not None:
        os.environ["SPATIAL_EXPLORER_CCI_EXPRESSION_CSV"] = expression_csv.as_posix()
    else:
        os.environ.pop("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", None)
        os.environ["SPATIAL_EXPLORER_CCI_DERIVE_MAX_CELLS"] = str(max_cells)
        os.environ["SPATIAL_EXPLORER_CCI_DERIVE_MAX_GENES"] = str(max_genes)
    if tool == "cellnest":
        os.environ["SPATIAL_EXPLORER_CCI_CELLNEST_MAX_CELLS"] = str(max_cells)
        os.environ["SPATIAL_EXPLORER_CCI_CELLNEST_MAX_GENES"] = str(max_genes)
        os.environ["SPATIAL_EXPLORER_CCI_CELLNEST_MAX_INTERACTIONS"] = str(max_interactions)
        os.environ["SPATIAL_EXPLORER_CCI_CELLNEST_NUM_EPOCH"] = str(num_epoch)
        os.environ["SPATIAL_EXPLORER_CCI_CELLNEST_HIDDEN"] = str(hidden)
        os.environ["SPATIAL_EXPLORER_CCI_CELLNEST_K"] = str(k)
        os.environ["SPATIAL_EXPLORER_CCI_CELLNEST_SEED"] = str(seed)
        os.environ["SPATIAL_EXPLORER_CCI_CELLNEST_TIMEOUT_SECONDS"] = str(timeout_seconds)
    method_config = (
        json.loads(method_config_json.read_text(encoding="utf-8"))
        if method_config_json is not None
        else {}
    )
    _configure_cci_method_env(tool, method_config)

    code = AnalystAgent._direct_cell_communication_template(selected_tools=[tool])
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
            exec(compile(code, f"<agent_function_cci_{tool}>", "exec"), ns)
            ns["adata"].write_h5ad(adata_path)
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            error = f"{type(exc).__name__}: {exc}"
            traceback.print_exc()

    (out_dir / "agent_function_stdout.txt").write_text(stdout.getvalue(), encoding="utf-8")

    payload: dict = {
        "schema_version": SCHEMA_VERSION,
        "status": status,
        "function": "cell_communication",
        "tool": tool,
        "evidence_type": "agent_direct_template",
        "h5ad_path": h5ad_path.as_posix(),
        "expression_csv": expression_csv.as_posix() if expression_csv is not None else None,
        **code_audit,
        "subset_shape": [int(ns["adata"].n_obs), int(ns["adata"].n_vars)] if "adata" in ns else None,
        "warnings": [
            "single-function Agent direct template evidence; not a full Core8 chained contract",
            "CCI single-function route evidence is not a CCI leaderboard or paper-aligned claim",
        ],
    }
    if error:
        payload["error"] = error
    if status == "passed":
        try:
            result_json = _find_result_json(out_dir, tool)
            result_payload = json.loads(result_json.read_text(encoding="utf-8"))
            result_csv = Path(result_payload["output_csv"])
            canonical_csv = out_dir / "csv" / "cell_communication.csv"
            canonical_csv.parent.mkdir(parents=True, exist_ok=True)
            pathway_metrics_payload = None
            if paper_aligned and truth_json is not None:
                pathway_json = out_dir / "csv" / "cell_communication_pathway_predictions.v1.json"
                build_native_pathway_predictions_from_lr(
                    lr_csv=result_csv,
                    pathway_truth_json=truth_json,
                    out_csv=canonical_csv,
                    out_json=pathway_json,
                    paper_aligned=True,
                    dataset_id=paper_aligned_dataset_id,
                    method_config=method_config,
                )
                metrics_json = out_dir / "metrics" / "cci_metrics.v1.json"
                pathway_metrics_payload = score_pathway_f1(
                    prediction_csv=canonical_csv,
                    pathway_truth_json=truth_json,
                    out_json=metrics_json,
                )
            elif result_csv.resolve() != canonical_csv.resolve():
                shutil.copyfile(result_csv, canonical_csv)
            payload.update(
                {
                    "result_json": _relative_to_output(result_json, out_dir),
                    "result_csv": _relative_to_output(result_csv, out_dir),
                    "canonical_result_csv": _relative_to_output(canonical_csv, out_dir),
                    "metrics": {
                        "mode": result_payload.get("mode"),
                        "n_cells": result_payload.get("n_cells"),
                        "n_genes": result_payload.get("n_genes"),
                        "n_candidate_interactions": result_payload.get("n_candidate_interactions"),
                        "metrics_claim": (
                            "paper_aligned_pathway_f1"
                            if pathway_metrics_payload is not None
                            else "route_schema_evidence_only"
                        ),
                        "benchmark_claim_ready": (
                            pathway_metrics_payload.get("benchmark_claim_ready")
                            if pathway_metrics_payload is not None
                            else False
                        ),
                        "F1": (
                            pathway_metrics_payload.get("f1")
                            if pathway_metrics_payload is not None
                            else None
                        ),
                        "Precision": (
                            pathway_metrics_payload.get("precision")
                            if pathway_metrics_payload is not None
                            else None
                        ),
                        "Recall": (
                            pathway_metrics_payload.get("recall")
                            if pathway_metrics_payload is not None
                            else None
                        ),
                        "warnings": result_payload.get("warnings", []),
                    },
                }
            )
            payload["warnings"].extend(result_payload.get("warnings", []))
        except Exception as exc:  # noqa: BLE001
            if not _apply_spatial_proxy_fallback_payload(
                payload,
                out_dir=out_dir,
                paper_aligned=paper_aligned,
            ):
                status = "failed"
                payload["status"] = status
                payload["error"] = f"{type(exc).__name__}: {exc}"
                payload["warnings"].append(
                    "Agent template completed without a retained CCI adapter result JSON; likely adapter fallback was used."
                )
    contract_path = out_dir / "agent_function_result_contract.v1.json"
    _write_json(contract_path, payload)
    return contract_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=TOOL_CHOICES, required=True)
    parser.add_argument("--h5ad-path", type=Path, required=True)
    parser.add_argument("--expression-csv", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--max-obs", type=int, default=0)
    parser.add_argument("--max-vars", type=int, default=0)
    parser.add_argument("--max-cells", type=int, default=48)
    parser.add_argument("--max-genes", type=int, default=256)
    parser.add_argument("--max-interactions", type=int, default=40)
    parser.add_argument("--num-epoch", type=int, default=1)
    parser.add_argument("--hidden", type=int, default=32)
    parser.add_argument("--k", type=int, default=4)
    parser.add_argument("--seed", type=int, default=13)
    parser.add_argument("--timeout-seconds", type=int, default=900)
    parser.add_argument("--truth-json", type=Path)
    parser.add_argument("--paper-aligned", action="store_true")
    parser.add_argument("--paper-aligned-dataset-id", default="")
    parser.add_argument("--method-config-json", type=Path)
    args = parser.parse_args()
    if args.expression_csv is not None and not args.expression_csv.exists():
        parser.error(f"--expression-csv does not exist: {args.expression_csv}")
    if args.truth_json is not None and not args.truth_json.exists():
        parser.error(f"--truth-json does not exist: {args.truth_json}")
    if args.method_config_json is not None and not args.method_config_json.exists():
        parser.error(f"--method-config-json does not exist: {args.method_config_json}")

    contract_path = run_contract(
        tool=args.tool,
        h5ad_path=args.h5ad_path,
        out_dir=args.out_dir,
        expression_csv=args.expression_csv,
        max_obs=args.max_obs,
        max_vars=args.max_vars,
        max_cells=args.max_cells,
        max_genes=args.max_genes,
        max_interactions=args.max_interactions,
        num_epoch=args.num_epoch,
        hidden=args.hidden,
        k=args.k,
        seed=args.seed,
        timeout_seconds=args.timeout_seconds,
        truth_json=args.truth_json,
        paper_aligned=args.paper_aligned,
        paper_aligned_dataset_id=args.paper_aligned_dataset_id,
        method_config_json=args.method_config_json,
    )
    payload = json.loads(contract_path.read_text(encoding="utf-8"))
    print(contract_path)
    print(f"status={payload.get('status')} tool={payload.get('tool')}")


if __name__ == "__main__":
    main()
