#!/usr/bin/env python3
"""Build first Cell Type Annotation contract-trial manifest."""

from __future__ import annotations

import argparse
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_ASSET_ROOT = ROOT / "data/derived/cell_type_annotation_trial_assets"
DEFAULT_OUT = ROOT / "data/derived/_audits/cell_type_annotation_trials/cell_type_annotation_trial_manifest.json"


@dataclass(frozen=True)
class CellTypeTrial:
    trial_id: str
    dataset: str
    reference_h5ad: str
    spatial_h5ad: str
    truth_column: str
    primary_metric: str
    secondary_metrics: list[str]
    paper_baseline: dict[str, Any]
    candidate_tools: list[str]
    available_now_tools: list[str]
    pending_tools: list[str]
    output_contract: str


def build_manifest(asset_root: Path = DEFAULT_ASSET_ROOT) -> dict[str, Any]:
    trials = [
        CellTypeTrial(
            trial_id="celltype_hypothalamic_slice1_accuracy",
            dataset="MERFISH_hypothalamic",
            reference_h5ad=(asset_root / "MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad").as_posix(),
            spatial_h5ad=(asset_root / "MERFISH_hypothalamic/spatial/MERFISH_hypothalamic_1.h5ad").as_posix(),
            truth_column="celltype",
            primary_metric="Accuracy",
            secondary_metrics=["Macro_F1", "Weighted_F1"],
            paper_baseline={
                "STAMapper_accuracy_figure4a": 0.863,
                "scANVI_accuracy_figure4a": 0.726,
                "RCTD_accuracy_figure4a": 0.673,
            },
            candidate_tools=["stamapper", "celltypist", "singler", "celldex", "scanpy", "seurat", "scanvi", "tangram", "rctd", "sctype", "spatialanno"],
            available_now_tools=["stamapper", "celltypist", "singler", "celldex", "scanpy", "seurat", "scanvi", "tangram", "rctd", "sctype", "spatialanno"],
            pending_tools=["azimuth", "celltrek", "caesar"],
            output_contract="cell_type_annotation_result.v1",
        ),
        CellTypeTrial(
            trial_id="celltype_retina_dv1_accuracy",
            dataset="MERFISH_retina",
            reference_h5ad=(asset_root / "MERFISH_retina/scRNA/mouse_LD_P60.h5ad").as_posix(),
            spatial_h5ad=(asset_root / "MERFISH_retina/spatial/DV1.h5ad").as_posix(),
            truth_column="celltype",
            primary_metric="Accuracy",
            secondary_metrics=["Macro_F1", "Weighted_F1"],
            paper_baseline={
                "STAMapper_accuracy_figure3a_median_approx": 0.90,
                "RCTD_accuracy_figure3a_median_approx": 0.85,
                "scANVI_accuracy_figure3a_median_approx": 0.73,
                "Tangram_accuracy_figure3a_median_approx": 0.52,
            },
            candidate_tools=["stamapper", "celltypist", "singler", "celldex", "scanpy", "seurat", "scanvi", "tangram", "rctd", "sctype", "spatialanno"],
            available_now_tools=["stamapper", "celltypist", "singler", "celldex", "scanpy", "seurat", "scanvi", "tangram", "rctd", "sctype", "spatialanno"],
            pending_tools=["azimuth", "celltrek", "caesar"],
            output_contract="cell_type_annotation_result.v1",
        ),
    ]
    return {
        "schema_version": "cell_type_annotation_trial_manifest.v1",
        "trial_count": len(trials),
        "trials": [validate_trial_paths(asdict(trial)) for trial in trials],
    }


def validate_trial_paths(trial: dict[str, Any]) -> dict[str, Any]:
    paths = [trial["reference_h5ad"], trial["spatial_h5ad"]]
    missing = [path for path in paths if not Path(path).exists()]
    return {
        **trial,
        "validation": {
            "paths_ok": not missing,
            "missing_paths": missing,
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--asset-root", type=Path, default=DEFAULT_ASSET_ROOT)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    manifest = build_manifest(args.asset_root)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Wrote {args.out}")


if __name__ == "__main__":
    main()
