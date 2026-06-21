"""Build the seqFISH+ deconvolution dataset (spatial query + scRNA reference h5ad) from the
spatialDWLS benchmark source, so the agent can run deconvolution FRESH/blind (not the retained
offline prediction). Legitimate dataset prep (mirrors scripts/build_her2st_h5ad.py).

Source (extracted from spatialDWLS_dataset-main.zip):
  simulated_seqFISH_grid_norm_exp.txt  genes x spots (spot id = 'x_y')
  raw_somatosensory_sc_exp.txt         genes x cells (matched somatosensory scRNA reference)
  somatosensory_sc_labels.txt          one cell-type label per reference cell
  groudtruth_cell_percentage.txt       spots x cell-type proportions (GT, for scoring only)
"""
from __future__ import annotations

from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

SRC = Path("data/datasets/Deconvolution/_seqfish_blind_build")
OUT = Path("data/datasets/Deconvolution/seqfish_blind")


def _coords_from_spot_ids(spot_ids: list[str]) -> np.ndarray:
    xy = []
    for s in spot_ids:
        parts = str(s).split("_")
        x = float(parts[0])
        y = float("_".join(parts[1:])) if len(parts) > 1 else 0.0
        xy.append([x, y])
    return np.asarray(xy, dtype=float)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)

    # --- spatial query: genes x spots -> spots x genes ---
    sp = pd.read_csv(SRC / "simulated_seqFISH_grid_norm_exp.txt", sep="\t", index_col=0)
    sp_spots = list(sp.columns)
    spatial = ad.AnnData(
        X=sp.to_numpy(dtype=float).T,
        obs=pd.DataFrame(index=[str(s) for s in sp_spots]),
        var=pd.DataFrame(index=sp.index.astype(str)),
    )
    spatial.obsm["spatial"] = _coords_from_spot_ids(sp_spots)
    spatial.write_h5ad(OUT / "seqfish_spatial.h5ad")
    print(f"spatial: {spatial.n_obs} spots x {spatial.n_vars} genes -> {OUT/'seqfish_spatial.h5ad'}")

    # --- scRNA reference: genes x cells -> cells x genes, with celltype labels ---
    ref = pd.read_csv(SRC / "raw_somatosensory_sc_exp.txt", sep="\t", index_col=0)
    labels = pd.read_csv(SRC / "somatosensory_sc_labels.txt", header=None)[0].astype(str).tolist()
    cells = list(ref.columns)
    assert len(labels) == len(cells), f"labels {len(labels)} != cells {len(cells)}"
    reference = ad.AnnData(
        X=ref.to_numpy(dtype=float).T,
        obs=pd.DataFrame({"celltype": labels}, index=[str(c) for c in cells]),
        var=pd.DataFrame(index=ref.index.astype(str)),
    )
    reference.write_h5ad(OUT / "seqfish_reference.h5ad")
    print(f"reference: {reference.n_obs} cells x {reference.n_vars} genes "
          f"({reference.obs['celltype'].nunique()} types) -> {OUT/'seqfish_reference.h5ad'}")

    # --- copy GT proportions next to the dataset for offline scoring ---
    gt = pd.read_csv(SRC / "groudtruth_cell_percentage.txt", sep="\t", index_col=0)
    gt.to_csv(OUT / "seqfish_gt_proportions.csv")
    shared = len(set(spatial.var_names) & set(reference.var_names))
    print(f"GT: {gt.shape[0]} spots x {gt.shape[1]} cell types -> {OUT/'seqfish_gt_proportions.csv'}")
    print(f"shared genes (spatial ∩ reference): {shared}")


if __name__ == "__main__":
    main()
