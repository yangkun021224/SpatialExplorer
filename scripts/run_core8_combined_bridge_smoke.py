#!/usr/bin/env python3
"""Run a bounded same-run Core8 bridge smoke from an h5ad input."""

from __future__ import annotations

import argparse
import json
import os
import sys
import traceback
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace

import anndata as ad

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
    Core8PipelineResources,
    build_core8_pipeline_blueprint,
    build_core8_pipeline_steps,
)
from spatial_explorer.data_scout.dataset_intake import (
    DatasetIntakeResources,
    build_dataset_intake_contract,
)
from scripts.build_dataset_intake_contract import _profile_h5ad


def _set_env_if_path(name: str, path: Path | None) -> None:
    if path is not None:
        os.environ[name] = path.as_posix()


def _default_budget_env() -> None:
    defaults = {
        "SPATIAL_EXPLORER_QC_MAX_CELLS": "120",
        "SPATIAL_EXPLORER_QC_MAX_GENES": "300",
        "SPATIAL_EXPLORER_SVG_TOOL": "moran_i",
        "SPATIAL_EXPLORER_SVG_MAX_GENES": "80",
        "SPATIAL_EXPLORER_SVG_N_PERMS": "5",
        "SPATIAL_EXPLORER_CELLTYPE_TOOL": "celltypist",
        "SPATIAL_EXPLORER_CELLTYPE_MAX_REFERENCE_CELLS": "120",
        "SPATIAL_EXPLORER_CELLTYPE_MAX_GENES": "100",
        "SPATIAL_EXPLORER_DECONV_TOOL": "tangram",
        "SPATIAL_EXPLORER_DECONV_MAX_SPOTS": "40",
        "SPATIAL_EXPLORER_DECONV_MAX_REFERENCE_CELLS": "80",
        "SPATIAL_EXPLORER_DECONV_MAX_GENES": "80",
        "SPATIAL_EXPLORER_DECONV_TANGRAM_EPOCHS": "3",
        "SPATIAL_EXPLORER_CCI_TOOL": "commot_lr_coexpression",
        "SPATIAL_EXPLORER_CCI_MAX_INTERACTIONS": "20",
        "SPATIAL_EXPLORER_GRN_TOOL": "arboreto_grnboost2",
        "SPATIAL_EXPLORER_GRN_MAX_CELLS": "80",
        "SPATIAL_EXPLORER_GRN_MAX_GENES": "100",
        "SPATIAL_EXPLORER_GRN_MAX_TFS": "20",
    }
    for key, value in defaults.items():
        os.environ.setdefault(key, value)


def _execution_steps_from_blueprint(profile, args) -> list:
    resources = Core8PipelineResources(
        reference_h5ad=args.reference_h5ad,
        ligand_receptor_resource=args.cci_expression_csv,
        pathway_gmt=args.pathway_gmt,
        tf_list=args.tf_list,
    )
    blueprint = build_core8_pipeline_blueprint(profile, resources, top_n=4)
    steps = build_core8_pipeline_steps(blueprint)
    for step in steps:
        step.prompt_context = step.prompt_context.replace(
            "core8_pipeline_preview_only=true; ",
            "core8_pipeline_execution_smoke=true; ",
        )
    return steps


def _summary_payload(
    *,
    source_h5ad: Path,
    adata,
    records: list[dict],
    status: str,
) -> dict:
    return {
        "schema_version": "core8_combined_bridge_smoke.v1",
        "status": status,
        "source_h5ad": source_h5ad.as_posix(),
        "subset_shape": [int(adata.n_obs), int(adata.n_vars)] if adata is not None else None,
        "steps": records,
        "obs_columns": [] if adata is None else [
            c
            for c in adata.obs.columns
            if any(token in c.lower() for token in ["domains", "scrublet", "celltype", "total_counts", "n_genes"])
        ],
        "uns_keys": [] if adata is None else [
            k
            for k in adata.uns.keys()
            if k in {
                "qc_doublet_adapter",
                "qc_preprocessing",
                "spatial_variable_genes",
                "spatial_variable_genes_adapter",
                "cell_type_annotation_adapter",
                "deconvolution_adapter",
                "deconvolution",
                "pathway_enrichment_adapter",
                "pathway_enrichment",
                "cell_communication_adapter",
                "cell_communication",
                "gene_regulatory_network_adapter",
                "gene_regulatory_network",
            }
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--h5ad", type=Path, required=True)
    parser.add_argument("--dataset-name", default="core8_combined_bridge_smoke")
    parser.add_argument("--reference-h5ad", type=Path)
    parser.add_argument("--reference-label-column")
    parser.add_argument("--cci-expression-csv", type=Path)
    parser.add_argument("--pathway-gmt", type=Path)
    parser.add_argument("--tf-list", type=Path)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--max-obs", type=int, default=240)
    parser.add_argument("--max-vars", type=int, default=800)
    parser.add_argument("--dry-run-plan", action="store_true")
    parser.add_argument("--skip-moran", action="store_true")
    args = parser.parse_args()

    args.out_dir.mkdir(parents=True, exist_ok=True)
    profile = _profile_h5ad(args.h5ad, args.dataset_name, skip_moran=args.skip_moran)
    resources = DatasetIntakeResources(
        reference_h5ad=args.reference_h5ad,
        cci_expression_csv=args.cci_expression_csv,
        pathway_gmt=args.pathway_gmt,
        tf_list=args.tf_list,
    )
    contract = build_dataset_intake_contract(profile, resources)
    steps = _execution_steps_from_blueprint(profile, args)
    (args.out_dir / "dataset_intake_contract.v1.json").write_text(
        json.dumps(contract.to_dict(), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    (args.out_dir / "core8_plan_steps.v1.json").write_text(
        json.dumps([asdict(step) for step in steps], indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    if args.dry_run_plan:
        records = [{"step": step.skill_category, "status": "planned"} for step in steps]
        payload = _summary_payload(source_h5ad=args.h5ad, adata=None, records=records, status="dry_run_plan")
        (args.out_dir / "core8_combined_bridge_summary.v1.json").write_text(
            json.dumps(payload, indent=2, ensure_ascii=False),
            encoding="utf-8",
        )
        print(f"dry-run plan wrote {len(records)} steps to {args.out_dir}")
        return

    _default_budget_env()
    _set_env_if_path("SPATIAL_EXPLORER_CELLTYPE_REFERENCE_H5AD", args.reference_h5ad)
    _set_env_if_path("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", args.reference_h5ad)
    if args.reference_label_column:
        os.environ["SPATIAL_EXPLORER_CELLTYPE_LABEL_COLUMN"] = args.reference_label_column
        os.environ["SPATIAL_EXPLORER_DECONV_LABEL_COLUMN"] = args.reference_label_column
    _set_env_if_path("SPATIAL_EXPLORER_CCI_EXPRESSION_CSV", args.cci_expression_csv)
    _set_env_if_path("SPATIAL_EXPLORER_PATHWAY_GMT", args.pathway_gmt)
    _set_env_if_path("SPATIAL_EXPLORER_GRN_TF_LIST", args.tf_list)

    data_dir = args.out_dir / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    adata_path = data_dir / "adata_cache.h5ad"
    adata = ad.read_h5ad(args.h5ad)[: args.max_obs, : args.max_vars].copy()
    adata.write_h5ad(adata_path)
    platform_context = SimpleNamespace(
        platform=str(contract.platform_guess),
        n_vars=int(adata.n_vars),
    )

    records = []
    status = "passed"
    for idx, step in enumerate(steps, start=1):
        print(f"CORE8_STEP_START {idx}/{len(steps)} {step.skill_category}")
        try:
            code = AnalystAgent._verified_direct_code_override(step, platform_context=platform_context)
            if code is None:
                raise RuntimeError(f"no direct code for {step.skill_category}")
            ns = {
                "adata": adata,
                "ADATA_PATH": str(adata_path),
                "output_h5ad_path": str(adata_path),
            }
            exec(compile(code, f"<core8_{step.skill_category}>", "exec"), ns)
            adata = ns["adata"]
            adata.write_h5ad(adata_path)
            records.append({"step": step.skill_category, "status": "passed"})
            print(f"CORE8_STEP_DONE {step.skill_category}")
        except Exception as exc:  # noqa: BLE001
            status = "failed"
            records.append({"step": step.skill_category, "status": "failed", "error": f"{type(exc).__name__}: {exc}"})
            traceback.print_exc()
            break

    payload = _summary_payload(source_h5ad=args.h5ad, adata=adata, records=records, status=status)
    (args.out_dir / "core8_combined_bridge_summary.v1.json").write_text(
        json.dumps(payload, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    print(json.dumps(payload, indent=2, ensure_ascii=False)[:6000])


if __name__ == "__main__":
    main()
