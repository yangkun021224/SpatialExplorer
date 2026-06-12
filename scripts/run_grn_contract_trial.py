#!/usr/bin/env python3
"""Run GRN single-function contract trials."""

from __future__ import annotations

import argparse
from pathlib import Path

from spatial_explorer.core5.grn_adapters import (
    DEFAULT_CELLORACLE_BASE_GRN,
    DEFAULT_HUMAN_TF_LIST,
    run_arboreto_grnboost2_adapter,
    run_celloracle_adapter,
    run_genie3_adapter,
    run_pyscenic_grnboost2_adapter,
)


def _normalize_tool_name(value: str) -> str:
    key = value.strip().lower().replace("-", "_")
    aliases = {
        "arboreto": "arboreto_grnboost2",
        "grnboost2": "arboreto_grnboost2",
        "pyscenic": "pyscenic_grnboost2",
        "pyscenic_grn": "pyscenic_grnboost2",
        "pyscenic_grnboost2": "pyscenic_grnboost2",
        "genie": "genie3",
        "genie_3": "genie3",
        "cell_oracle": "celloracle",
    }
    return aliases.get(key, key)


def _tool_choices() -> list[str]:
    return ["arboreto_grnboost2", "genie3", "pyscenic_grnboost2", "celloracle"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tool", required=True)
    parser.add_argument("--h5ad-path", type=Path, required=True)
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--max-cells", type=int, default=400)
    parser.add_argument("--max-genes", type=int, default=300)
    parser.add_argument("--max-tfs", type=int, default=50)
    parser.add_argument("--max-edges", type=int, default=5000)
    parser.add_argument("--n-trees", type=int, default=100)
    parser.add_argument("--threads-per-worker", type=int, default=4)
    parser.add_argument("--tf-list-path", type=Path, default=DEFAULT_HUMAN_TF_LIST)
    parser.add_argument("--base-grn-path", type=Path, default=DEFAULT_CELLORACLE_BASE_GRN)
    parser.add_argument("--count-layer", default=None)
    parser.add_argument("--no-use-raw", action="store_true")
    parser.add_argument("--cluster-column", default=None)
    parser.add_argument("--embedding-key", default=None)
    parser.add_argument("--max-clusters", type=int, default=2)
    parser.add_argument("--min-cells-per-cluster", type=int, default=20)
    parser.add_argument("--bagging-number", type=int, default=5)
    parser.add_argument("--alpha", type=float, default=10)
    parser.add_argument("--p-value", type=float, default=0.05)
    parser.add_argument("--threshold-number", type=int, default=2000)
    parser.add_argument("--n-pca-dims", type=int, default=30)
    parser.add_argument("--knn-k", type=int, default=15)
    parser.add_argument("--model-method", default="bagging_ridge")
    parser.add_argument("--n-jobs", type=int, default=1)
    parser.add_argument("--seed", type=int, default=13)
    args = parser.parse_args()

    tool = _normalize_tool_name(args.tool)
    valid_tools = set(_tool_choices())
    if tool not in valid_tools:
        parser.error(f"unsupported --tool {args.tool!r}; expected one of {sorted(valid_tools)}")

    if tool == "arboreto_grnboost2":
        result = run_arboreto_grnboost2_adapter(
            h5ad_path=args.h5ad_path,
            out_dir=args.out_dir,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
            max_tfs=args.max_tfs,
            tf_list_path=args.tf_list_path,
            seed=args.seed,
        )
        print(f"Wrote {result}")
    elif tool == "genie3":
        result = run_genie3_adapter(
            h5ad_path=args.h5ad_path,
            out_dir=args.out_dir,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
            max_tfs=args.max_tfs,
            max_edges=args.max_edges,
            n_trees=args.n_trees,
            tf_list_path=args.tf_list_path,
            seed=args.seed,
        )
        print(f"Wrote {result}")
    elif tool == "pyscenic_grnboost2":
        result = run_pyscenic_grnboost2_adapter(
            h5ad_path=args.h5ad_path,
            out_dir=args.out_dir,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
            max_tfs=args.max_tfs,
            max_edges=args.max_edges,
            tf_list_path=args.tf_list_path,
            seed=args.seed,
            threads_per_worker=args.threads_per_worker,
        )
        print(f"Wrote {result}")
    elif tool == "celloracle":
        result = run_celloracle_adapter(
            h5ad_path=args.h5ad_path,
            out_dir=args.out_dir,
            base_grn_path=args.base_grn_path,
            count_layer=args.count_layer,
            use_raw=not args.no_use_raw,
            cluster_column=args.cluster_column,
            embedding_key=args.embedding_key,
            max_cells=args.max_cells,
            max_genes=args.max_genes,
            max_clusters=args.max_clusters,
            min_cells_per_cluster=args.min_cells_per_cluster,
            max_edges=args.max_edges,
            alpha=args.alpha,
            bagging_number=args.bagging_number,
            p_value=args.p_value,
            threshold_number=args.threshold_number,
            n_pca_dims=args.n_pca_dims,
            knn_k=args.knn_k,
            model_method=args.model_method,
            n_jobs=args.n_jobs,
            seed=args.seed,
        )
        print(f"Wrote {result}")


if __name__ == "__main__":
    main()
