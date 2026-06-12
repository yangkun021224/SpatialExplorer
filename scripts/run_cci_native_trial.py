#!/usr/bin/env python3
"""Run a bounded native CCI pathway-F1 trial."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spatial_explorer.core5.cci_adapters import (
    run_cellchat_cci_adapter,
    run_cellphonedb_statistical_cci_adapter,
    run_commot_native_cci_adapter,
    run_spacci_cci_adapter,
    run_spatialdm_cci_adapter,
)
from spatial_explorer.core5.cci_metrics import (
    build_native_pathway_predictions_from_lr,
    score_pathway_f1,
    score_native_lr_topk_stability,
)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", choices=["commot", "spatialdm", "cellphonedb", "cellchat", "spacci"], default="commot")
    parser.add_argument("--expression-csv", type=Path)
    parser.add_argument("--lr-csv", type=Path)
    parser.add_argument("--truth-json", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--dataset-id", default=None)
    parser.add_argument(
        "--paper-aligned",
        action="store_true",
        help="Mark the trial as using paper-aligned method settings. Claim-ready scoring still also requires a generic pvalue/qvalue filter.",
    )
    parser.add_argument(
        "--method-config-json",
        type=Path,
        help="Optional JSON file describing paper-aligned method settings/resampling/significance parameters.",
    )
    parser.add_argument("--max-cells", type=int, default=160)
    parser.add_argument("--max-lr-pairs", type=int, default=24)
    parser.add_argument("--dis-thr", type=float, default=500.0)
    parser.add_argument("--database", default="CellChat")
    parser.add_argument("--species", default="human")
    parser.add_argument("--pvalue-threshold", type=float, default=0.05)
    parser.add_argument("--score-threshold", type=float)
    parser.add_argument("--top-k", type=int)
    parser.add_argument("--cellphonedb-iterations", type=int, default=50)
    parser.add_argument("--cellphonedb-threads", type=int, default=4)
    parser.add_argument("--spacci-database", default="CellPhoneDB")
    parser.add_argument("--spacci-percentage", type=float, default=10.0)
    parser.add_argument("--spacci-timeout-seconds", type=int, default=900)
    parser.add_argument("--cellchat-nboot", type=int, default=50)
    parser.add_argument(
        "--cellchat-database-subset",
        default="Secreted Signaling",
        help="CellChat database annotation subset, or 'all'/'none' to use all bundled interactions.",
    )
    parser.add_argument(
        "--stability-top-k-grid",
        default=None,
        help="Optional comma-separated top-k grid for bounded native LR score-rank stability, e.g. 4,8,16,24.",
    )
    parser.add_argument(
        "--stability-min-presence-fraction",
        type=float,
        default=0.75,
        help="Minimum fraction of top-k cutoffs needed to call a pathway stable in the bounded stability audit.",
    )
    args = parser.parse_args()

    if not args.truth_json.exists():
        parser.error(f"truth JSON does not exist: {args.truth_json}")
    method_config = {}
    if args.method_config_json is not None:
        if not args.method_config_json.exists():
            parser.error(f"method config JSON does not exist: {args.method_config_json}")
        method_config = json.loads(args.method_config_json.read_text(encoding="utf-8"))
    args.out_dir.mkdir(parents=True, exist_ok=True)

    adapter_json = None
    adapter_payload = None
    lr_csv = args.lr_csv
    if lr_csv is None:
        if args.expression_csv is None:
            parser.error("either --lr-csv or --expression-csv is required")
        if not args.expression_csv.exists():
            parser.error(f"expression CSV does not exist: {args.expression_csv}")
        adapter_dir = args.out_dir / "adapter"
        if args.tool == "cellchat":
            adapter_json = run_cellchat_cci_adapter(
                expression_csv=args.expression_csv,
                out_dir=adapter_dir,
                max_cells=args.max_cells,
                max_interactions=args.max_lr_pairs,
                species=args.species,
                database_subset=args.cellchat_database_subset,
                pvalue=args.pvalue_threshold,
                nboot=args.cellchat_nboot,
            )
        elif args.tool == "cellphonedb":
            cpdb_settings = _cellphonedb_settings_from_config(method_config) if args.paper_aligned else {}
            adapter_json = run_cellphonedb_statistical_cci_adapter(
                expression_csv=args.expression_csv,
                out_dir=adapter_dir,
                max_cells=args.max_cells,
                max_interactions=args.max_lr_pairs,
                iterations=int(cpdb_settings.get("iterations", args.cellphonedb_iterations)),
                threshold=float(cpdb_settings.get("threshold", 0.1)),
                threads=int(cpdb_settings.get("threads", args.cellphonedb_threads)),
                pvalue=float(cpdb_settings.get("pvalue", args.pvalue_threshold)),
                seed=int(cpdb_settings.get("debug_seed", cpdb_settings.get("seed", 13))),
                separator=str(cpdb_settings.get("separator", "|")),
                score_interactions=bool(cpdb_settings.get("score_interactions", True)),
                metadata_columns=_cellphonedb_metadata_columns_from_config(method_config),
                expose_generic_pvalue=bool(args.paper_aligned),
            )
        elif args.tool == "spatialdm":
            adapter_json = run_spatialdm_cci_adapter(
                expression_csv=args.expression_csv,
                out_dir=adapter_dir,
                max_cells=args.max_cells,
                max_lr_pairs=args.max_lr_pairs,
                species=args.species,
            )
        elif args.tool == "spacci":
            spacci_settings = _spacci_settings_from_config(method_config) if args.paper_aligned else {}
            adapter_json = run_spacci_cci_adapter(
                expression_csv=args.expression_csv,
                out_dir=adapter_dir,
                max_cells=args.max_cells,
                max_interactions=args.max_lr_pairs,
                species=str(spacci_settings.get("species", args.species)),
                database=str(spacci_settings.get("database", args.spacci_database)),
                percentage=float(spacci_settings.get("percentage", args.spacci_percentage)),
                pvalue=float(spacci_settings.get("pvalue", args.pvalue_threshold)),
                expose_generic_pvalue=bool(args.paper_aligned),
                timeout_seconds=int(spacci_settings.get("timeout_seconds", args.spacci_timeout_seconds)),
            )
        else:
            adapter_json = run_commot_native_cci_adapter(
                expression_csv=args.expression_csv,
                out_dir=adapter_dir,
                max_cells=args.max_cells,
                max_lr_pairs=args.max_lr_pairs,
                dis_thr=args.dis_thr,
                database=args.database,
                species=args.species,
            )
        adapter_payload = json.loads(adapter_json.read_text(encoding="utf-8"))
        lr_csv = Path(adapter_payload["output_csv"])
    elif not lr_csv.exists():
        parser.error(f"LR CSV does not exist: {lr_csv}")

    paper_aligned_execution_gate = _paper_aligned_execution_gate(
        requested_paper_aligned=bool(args.paper_aligned),
        lr_csv_provided=args.lr_csv is not None,
        max_cells=args.max_cells,
        max_lr_pairs=args.max_lr_pairs,
        adapter_payload=adapter_payload,
        method_config=method_config,
    )
    effective_paper_aligned = bool(paper_aligned_execution_gate["passed"])

    prediction_csv = args.out_dir / "native_pathway_predictions.csv"
    prediction_json = args.out_dir / "native_pathway_predictions.v1.json"
    prediction_payload = build_native_pathway_predictions_from_lr(
        lr_csv=lr_csv,
        pathway_truth_json=args.truth_json,
        out_csv=prediction_csv,
        out_json=prediction_json,
        pvalue_threshold=args.pvalue_threshold,
        score_threshold=args.score_threshold,
        top_k=args.top_k,
        paper_aligned=effective_paper_aligned,
        dataset_id=args.dataset_id,
        method_config=method_config,
    )

    metrics_json = args.out_dir / "native_pathway_f1.v1.json"
    metrics_payload = score_pathway_f1(
        prediction_csv=prediction_csv,
        pathway_truth_json=args.truth_json,
        out_json=metrics_json,
    )
    stability_payload = None
    stability_json = None
    stability_csv = None
    if args.stability_top_k_grid:
        top_k_grid = _parse_top_k_grid(args.stability_top_k_grid)
        stability_csv = args.out_dir / "native_topk_stability.csv"
        stability_json = args.out_dir / "native_topk_stability.v1.json"
        stability_payload = score_native_lr_topk_stability(
            lr_csv=lr_csv,
            pathway_truth_json=args.truth_json,
            out_csv=stability_csv,
            out_json=stability_json,
            top_k_values=top_k_grid,
            min_presence_fraction=args.stability_min_presence_fraction,
        )
    method_identity = _summary_method_identity(
        cli_database=args.database,
        cli_species=args.species,
        adapter_payload=adapter_payload,
    )
    summary = {
        "schema_version": "cci_native_trial_summary.v1",
        "tool": args.tool,
        "dataset_id": args.dataset_id,
        "database": method_identity["database"],
        "species": method_identity["species"],
        "paper_aligned": effective_paper_aligned,
        "requested_paper_aligned": bool(args.paper_aligned),
        "paper_aligned_execution_gate": paper_aligned_execution_gate,
        "method_config_json": args.method_config_json.as_posix() if args.method_config_json else None,
        "claim_gate": metrics_payload.get("claim_gate"),
        "adapter_json": adapter_json.as_posix() if adapter_json else None,
        "lr_csv": lr_csv.as_posix(),
        "prediction_json": prediction_json.as_posix(),
        "prediction_csv": prediction_csv.as_posix(),
        "metrics_json": metrics_json.as_posix(),
        "prediction_evidence_level": prediction_payload["evidence_level"],
        "benchmark_claim_ready": metrics_payload["benchmark_claim_ready"],
        "f1": metrics_payload["f1"],
        "precision": metrics_payload["precision"],
        "recall": metrics_payload["recall"],
        "n_predicted_positive": prediction_payload["n_predicted_positive"],
        "n_selected_lr_rows": prediction_payload["n_selected_lr_rows"],
        "topk_stability_json": stability_json.as_posix() if stability_json else None,
        "topk_stability_csv": stability_csv.as_posix() if stability_csv else None,
        "topk_stability_benchmark_claim_ready": (
            stability_payload["benchmark_claim_ready"] if stability_payload else None
        ),
        "topk_stability_n_stable_positive": (
            stability_payload["n_stable_positive"] if stability_payload else None
        ),
        "topk_stability_stable_positive_truth_recall": (
            stability_payload["stable_positive_truth_recall"] if stability_payload else None
        ),
        "topk_stability_n_stable_positive_unique_pathways": (
            stability_payload["n_stable_positive_unique_pathways"] if stability_payload else None
        ),
        "topk_stability_stable_positive_unique_truth_recall": (
            stability_payload["stable_positive_unique_truth_recall"] if stability_payload else None
        ),
    }
    summary_path = args.out_dir / "cci_native_trial_summary.v1.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(
        "wrote {summary} f1={f1:.6f} precision={precision:.6f} recall={recall:.6f} "
        "claim_ready={claim_ready}".format(
            summary=summary_path,
            f1=summary["f1"],
            precision=summary["precision"],
            recall=summary["recall"],
            claim_ready=summary["benchmark_claim_ready"],
        )
    )


def _parse_top_k_grid(value: str) -> tuple[int, ...]:
    parsed = tuple(sorted({int(part.strip()) for part in value.split(",") if part.strip()}))
    if not parsed or any(item <= 0 for item in parsed):
        raise ValueError("--stability-top-k-grid must contain positive integers")
    return parsed


def _summary_method_identity(
    *,
    cli_database: str,
    cli_species: str,
    adapter_payload: dict[str, object] | None,
) -> dict[str, str]:
    """Return method identity fields for the run summary.

    Adapter runs can use tool-specific database flags that differ from the
    generic COMMOT ``--database`` option, so prefer audited adapter payload
    values when available.
    """
    database = cli_database
    species = cli_species
    if adapter_payload:
        payload_database = adapter_payload.get("database")
        payload_species = adapter_payload.get("species")
        if payload_database is not None and str(payload_database).strip():
            database = str(payload_database)
        if payload_species is not None and str(payload_species).strip():
            species = str(payload_species)
    return {"database": database, "species": species}


def _cellphonedb_metadata_columns_from_config(method_config: dict[str, object]) -> list[str]:
    """Extract CellPhoneDB input metadata/drop columns from a method config."""
    if not isinstance(method_config, dict):
        return []

    columns: list[str] = []

    def add(value: object) -> None:
        if value is None:
            return
        if isinstance(value, str):
            values = [part.strip() for part in value.split(",")]
        elif isinstance(value, (list, tuple, set)):
            values = [str(part).strip() for part in value]
        else:
            return
        columns.extend(part for part in values if part)

    for key in ("metadata_columns", "drop_columns", "excluded_metadata_columns"):
        add(method_config.get(key))

    for section_name in ("input_preprocessing", "protocol", "protocol_evidence", "cellphonedb"):
        section = method_config.get(section_name)
        if not isinstance(section, dict):
            continue
        for key in ("metadata_columns", "drop_columns", "excluded_metadata_columns"):
            add(section.get(key))

    seen: set[str] = set()
    unique: list[str] = []
    for column in columns:
        if column in seen:
            continue
        seen.add(column)
        unique.append(column)
    return unique


def _cellphonedb_settings_from_config(method_config: dict[str, object]) -> dict[str, object]:
    if not isinstance(method_config, dict):
        return {}
    section = method_config.get("cellphonedb")
    if not isinstance(section, dict):
        return {}
    allowed = {
        "iterations",
        "threshold",
        "threads",
        "pvalue",
        "debug_seed",
        "seed",
        "separator",
        "score_interactions",
    }
    return {key: value for key, value in section.items() if key in allowed and value is not None}


def _spacci_settings_from_config(method_config: dict[str, object]) -> dict[str, object]:
    if not isinstance(method_config, dict):
        return {}
    section = method_config.get("spacci")
    if not isinstance(section, dict):
        return {}
    allowed = {
        "species",
        "database",
        "percentage",
        "pvalue",
        "timeout_seconds",
    }
    return {key: value for key, value in section.items() if key in allowed and value is not None}


def _paper_aligned_execution_gate(
    *,
    requested_paper_aligned: bool,
    lr_csv_provided: bool,
    max_cells: int,
    max_lr_pairs: int,
    adapter_payload: dict[str, object] | None,
    method_config: dict[str, object],
) -> dict[str, object]:
    reasons: list[str] = []
    if not requested_paper_aligned:
        reasons.append("paper_aligned_not_requested")
    if not method_config and requested_paper_aligned:
        reasons.append("missing_method_config")

    # For externally supplied LR CSVs, execution scale must be asserted by the
    # supplied method config and downstream scorer; this runner cannot inspect
    # the original method invocation.
    if lr_csv_provided:
        return {
            "passed": bool(requested_paper_aligned),
            "scope": "external_lr_csv",
            "reasons": reasons,
        }

    if adapter_payload is None:
        reasons.append("missing_adapter_payload")
    else:
        tool = str(adapter_payload.get("tool") or "")
        if int(max_cells) > 0:
            reasons.append("max_cells_limits_observations")
        if int(max_lr_pairs) > 0:
            reasons.append("max_lr_pairs_limits_interactions")
        if tool == "cellphonedb_statistical":
            iterations = int(adapter_payload.get("iterations") or 0)
            if iterations < 1000:
                reasons.append("cellphonedb_iterations_below_1000")
            if not bool(adapter_payload.get("generic_pvalue_exposed")):
                reasons.append("cellphonedb_generic_pvalue_not_exposed")
        if tool == "spacci_global_pvalue":
            if not bool(adapter_payload.get("generic_pvalue_exposed")):
                reasons.append("spacci_generic_pvalue_not_exposed")

    return {
        "passed": bool(requested_paper_aligned and not reasons),
        "scope": "adapter_run",
        "reasons": reasons,
    }


if __name__ == "__main__":
    main()
