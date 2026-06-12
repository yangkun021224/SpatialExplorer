#!/usr/bin/env python
"""Build a no-execution Core8 Agent pipeline blueprint artifact."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
    Core8PipelineResources,
    build_core8_pipeline_blueprint,
)
from spatial_explorer.data_scout.data_profile import DataProfile


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUT = ROOT / "docs/agent_runtime_core8_pipeline_blueprint.v1.json"


def _synthetic_profile(*, spatial: bool = True, reference: bool = False) -> DataProfile:
    return DataProfile(
        n_obs=1500,
        n_vars=6000,
        zero_ratio=0.9,
        median_umi=2800.0,
        spatial_bbox_width=1200.0 if spatial else 0.0,
        spatial_bbox_height=900.0 if spatial else 0.0,
        spot_density=0.001 if spatial else 0.0,
        platform_guess="visium" if spatial else "unknown",
        platform_confidence="high" if spatial else "low",
        morans_I_top20_mean=0.25 if spatial else 0.0,
        morans_I_top20_max=0.55 if spatial else 0.0,
        morans_I_top20_min=0.07 if spatial else 0.0,
        morans_I_top5_genes={"G1": 0.55} if spatial else {},
        morans_computation_status="ok" if spatial else "failed_unknown",
        has_reference_scrna=reference,
        species_guess="human",
        species_confidence="medium",
        scale_bin="medium",
        sparsity_bin="medium",
        dataset_name="core8_synthetic_planning_profile",
    )


def _profile_from_json(path: Path) -> DataProfile:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if "profile" in payload and isinstance(payload["profile"], dict):
        payload = payload["profile"]
    allowed = set(DataProfile.__dataclass_fields__)
    filtered = {key: value for key, value in payload.items() if key in allowed}
    return DataProfile(**filtered)


def _placeholder(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text("no-execution planning placeholder\n", encoding="utf-8")
    return path


def _resource_path(
    *,
    explicit: Path | None,
    enabled: bool,
    placeholder_dir: Path,
    filename: str,
) -> Path | None:
    if explicit is not None:
        return explicit
    if enabled:
        return _placeholder(placeholder_dir / filename)
    return None


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    parser.add_argument("--top-n", type=int, default=4)
    parser.add_argument("--profile-json", type=Path)
    parser.add_argument("--no-spatial", action="store_true")
    parser.add_argument("--with-reference", action="store_true")
    parser.add_argument("--with-lr-resource", action="store_true")
    parser.add_argument("--with-pathway-gmt", action="store_true")
    parser.add_argument("--with-tf-list", action="store_true")
    parser.add_argument("--reference-h5ad", type=Path)
    parser.add_argument("--ligand-receptor-resource", type=Path)
    parser.add_argument("--pathway-gmt", type=Path)
    parser.add_argument("--tf-list", type=Path)
    args = parser.parse_args()

    out = args.out if args.out.is_absolute() else ROOT / args.out
    placeholder_dir = out.parent / "_core8_blueprint_placeholders"
    resources = Core8PipelineResources(
        reference_h5ad=_resource_path(
            explicit=args.reference_h5ad,
            enabled=args.with_reference,
            placeholder_dir=placeholder_dir,
            filename="reference.h5ad",
        ),
        ligand_receptor_resource=_resource_path(
            explicit=args.ligand_receptor_resource,
            enabled=args.with_lr_resource,
            placeholder_dir=placeholder_dir,
            filename="ligand_receptor.tsv",
        ),
        pathway_gmt=_resource_path(
            explicit=args.pathway_gmt,
            enabled=args.with_pathway_gmt,
            placeholder_dir=placeholder_dir,
            filename="genesets.gmt",
        ),
        tf_list=_resource_path(
            explicit=args.tf_list,
            enabled=args.with_tf_list,
            placeholder_dir=placeholder_dir,
            filename="tfs.txt",
        ),
    )
    profile = (
        _profile_from_json(args.profile_json)
        if args.profile_json
        else _synthetic_profile(
            spatial=not args.no_spatial,
            reference=bool(resources.reference_h5ad),
        )
    )
    blueprint = build_core8_pipeline_blueprint(
        profile,
        resources,
        top_n=args.top_n,
    )
    payload = blueprint.to_dict()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    print(f"wrote {out}")
    print(
        "functions={functions} status_counts={status_counts} "
        "executes_tools={executes} would_execute={would_execute}".format(
            functions=payload["function_count"],
            status_counts=json.dumps(payload["status_counts"], sort_keys=True),
            executes=payload["executes_tools"],
            would_execute=payload["would_execute"],
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
