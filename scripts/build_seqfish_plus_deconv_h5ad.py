#!/usr/bin/env python3
"""Build the seqFISH+ (10000-gene) deconvolution SPATIAL query h5ad for core8.

Legitimate dataset prep (mirrors scripts/build_seqfish_deconv_h5ad.py). This wraps
the Benchmarking-deconv "补充数据集/seqFISH+" tangram spatial export so it loads
cleanly through ``run_agent.py --dataset seqfish_plus_deconv`` like the other 16:
adds ``obsm['spatial']`` from the obs ``x,y`` columns (the raw export has the coords
in obs but no obsm, so the SDD/SVG graph steps would otherwise find no coords).

Why the tangram variant (NOT data4DestVI/ST_10000.h5ad):
  - data4tangram/st.h5ad  -> real mouse gene var_names (X1700022a21rik, ...),
                             9950 EXACT-name overlap with the scRNA reference
                             data4tangram/sc.h5ad (obs['celltype'], 6 types).
  - data4DestVI/ST_10000.h5ad -> integer var_names '0'..'9999' (0 name-overlap
                             with any reference); only DestVI's index-based
                             workflow can use it. The generic core8 deconv adapter
                             intersects genes BY NAME, so it needs the tangram pair.

Deconvolution reference (pass at runtime, no rebuild needed):
  --reference-h5ad data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4tangram/sc.h5ad
  --reference-label-column celltype

GT proportions for offline JSD/RMSE scoring (71 spots x 6 cell types):
  data/derived/_audits/deconvolution_trials/seqfish10000_spatialdwls_gt_truth_rectindex_order.v1.csv
"""
from __future__ import annotations

from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC_ST = ROOT / "data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4tangram/st.h5ad"
OUT_H5AD = ROOT / "data/functions/deconv/raw/seqfish_prepared/seqfish_plus_spatial.h5ad"


def main() -> int:
    if not SRC_ST.exists():
        raise FileNotFoundError(f"source spatial h5ad not found: {SRC_ST}")
    adata = ad.read_h5ad(SRC_ST)
    adata.var_names_make_unique()

    # Build obsm['spatial'] from physical x,y coords in obs (raw export has no obsm).
    if "x" in adata.obs and "y" in adata.obs:
        coords = adata.obs[["x", "y"]].to_numpy(dtype=np.float32)
        adata.obsm["spatial"] = coords
    elif "location" in adata.obsm:  # defensive fallback
        adata.obsm["spatial"] = np.asarray(adata.obsm["location"], dtype=np.float32)
    else:
        raise ValueError("source has neither obs x/y nor obsm['location'] coords")

    adata.uns["source_h5ad"] = SRC_ST.relative_to(ROOT).as_posix()
    adata.uns["deconvolution_benchmark"] = "seqFISH+_10000genes_spatialDWLS"

    OUT_H5AD.parent.mkdir(parents=True, exist_ok=True)
    adata.write_h5ad(OUT_H5AD)

    print(f"wrote {OUT_H5AD.relative_to(ROOT)}")
    print(f"  shape = ({adata.n_obs}, {adata.n_vars})")
    print(f"  obsm['spatial'] = {adata.obsm['spatial'].shape}  "
          f"(x range {adata.obsm['spatial'][:,0].min():.0f}..{adata.obsm['spatial'][:,0].max():.0f})")
    print(f"  var_names sample: {list(adata.var_names[:4])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
