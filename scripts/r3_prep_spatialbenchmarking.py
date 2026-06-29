"""Prep one SpatialBenchmarking simulated dataset for the R3 deconv sweep.

Each SpatialBenchmarking SimualtedSpatalData/<dataset>/ has Spatial.h5ad (uns['density'] = per-spot
cell-type proportions = the gold-standard GT) + scRNA.h5ad (reference, obs cell-type column). This
writes <dir>/gt_proportions.csv (index = spatial spot ids) and prints the reference label column, so
r3_deconv_sweep.py can consume it. GT only scores; never selects.

Usage: PYTHONPATH=src python3 scripts/r3_prep_spatialbenchmarking.py <dataset_dir>
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import anndata as ad
import pandas as pd

LABEL_CANDIDATES = ("celltype_final", "celltype", "cell_type", "CellType", "cellType")


def main():
    d = Path(sys.argv[1])
    sp = ad.read_h5ad(d / "Spatial.h5ad")
    dens = sp.uns["density"]
    if not isinstance(dens, pd.DataFrame):
        dens = pd.DataFrame(dens)
    dens.index = sp.obs_names.astype(str)          # align GT rows to the spatial spot ids
    gt_csv = d / "gt_proportions.csv"
    dens.to_csv(gt_csv)
    rf = ad.read_h5ad(d / "scRNA.h5ad", backed="r")
    label = next((c for c in LABEL_CANDIDATES if c in rf.obs.columns), None)
    print(json.dumps({"dataset": d.name, "n_spots": int(sp.n_obs), "n_celltypes": int(dens.shape[1]),
                      "label_column": label, "gt_csv": str(gt_csv)}))


if __name__ == "__main__":
    main()
