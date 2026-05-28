#!/usr/bin/env python
"""
Generate Xenium ground truth from Salas2025 Nature Methods manual annotation.

Source: Salas Xenium_benchmarking repo `Xenium_new/SpatiaLabels_Xenium_new_rep<N>.csv`
        — per-cell annotations using Allen Brain Atlas P56 manual annotation.

This is the **EXACT GT used in Salas 2025 Fig 5h** for benchmarking 7 domain
identification methods (Binning/BANKSY/Neighbor/SPACEL/STAGATE/SpaGCN/deepST).

Approach:
1. Read Salas CSV (161,973 ~ rows, 23,076 with SA labels, rest unlabeled).
2. Flip Y sign (Salas uses negative Y, Xenium uses positive Y).
3. KDTree match each Xenium cell (x_centroid, y_centroid) to nearest Salas row.
4. Inherit SA label if distance < threshold AND label not empty.

Output CSV: cell_id, ground_truth_region (Salas Allen Brain Atlas label or 'Unlabeled')
"""
import argparse
import csv
import gzip
import sys
from pathlib import Path


def generate_gt(outs_dir: Path, salas_csv: Path, output_csv: Path, max_dist: float = 50.0) -> None:
    """KDTree-match Xenium cells to Salas annotation, output per-cell GT."""
    import numpy as np
    import pandas as pd
    from scipy.spatial import cKDTree

    cells_csv_gz = outs_dir / "cells.csv.gz"
    if not cells_csv_gz.exists():
        sys.exit(f"ERROR: {cells_csv_gz} not found.")
    if not salas_csv.exists():
        sys.exit(f"ERROR: {salas_csv} not found.")

    # 1. Read Xenium cells
    print(f"Reading Xenium {cells_csv_gz}...")
    with gzip.open(cells_csv_gz, "rt") as f:
        cells = pd.read_csv(f)
    print(f"  {len(cells)} Xenium cells, coord range "
          f"x=[{cells['x_centroid'].min():.1f}, {cells['x_centroid'].max():.1f}], "
          f"y=[{cells['y_centroid'].min():.1f}, {cells['y_centroid'].max():.1f}]")

    # 2. Read Salas annotation
    print(f"Reading Salas {salas_csv}...")
    salas = pd.read_csv(salas_csv, index_col=0)
    salas["SA"] = salas["SA"].fillna("").astype(str)
    n_labeled = (salas["SA"] != "").sum()
    print(f"  {len(salas)} Salas rows, {n_labeled} labeled "
          f"({100*n_labeled/len(salas):.1f}%)")

    # 3. Flip Y sign for Salas (Salas uses -y, Xenium uses +y)
    salas_y_flipped = -salas["y"].values
    print(f"  Salas after Y-flip: x=[{salas['x'].min():.1f}, {salas['x'].max():.1f}], "
          f"y=[{salas_y_flipped.min():.1f}, {salas_y_flipped.max():.1f}]")

    # 4. Build KDTree over Salas LABELED rows only (we don't want to inherit "Unlabeled")
    labeled_mask = (salas["SA"].values != "")
    labeled_coords = np.column_stack([salas["x"].values[labeled_mask], salas_y_flipped[labeled_mask]])
    labeled_labels = salas["SA"].values[labeled_mask]
    print(f"  Building KDTree on {len(labeled_coords)} labeled Salas cells...")
    tree = cKDTree(labeled_coords)

    # 5. Query each Xenium cell
    print(f"  Querying nearest neighbors for {len(cells)} Xenium cells...")
    xenium_coords = np.column_stack([cells["x_centroid"].values, cells["y_centroid"].values])
    distances, indices = tree.query(xenium_coords, k=1)

    # 6. Assign labels
    n_assigned = 0
    n_unlabeled = 0
    rows = []
    for i, (cell_id, dist, idx) in enumerate(zip(cells["cell_id"], distances, indices)):
        if dist <= max_dist:
            label = labeled_labels[idx]
            n_assigned += 1
        else:
            label = "Unlabeled"
            n_unlabeled += 1
        rows.append((cell_id, label, f"{dist:.1f}"))

    # 7. Write output
    with output_csv.open("w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["cell_id", "ground_truth_region", "salas_distance"])
        for row in rows:
            w.writerow(row)

    unique_labels = len(set(labeled_labels))
    print(f"\n  Total Xenium cells: {len(cells)}")
    print(f"  Assigned (dist<{max_dist}): {n_assigned} ({100*n_assigned/len(cells):.1f}%)")
    print(f"  Unlabeled (dist>{max_dist}): {n_unlabeled} ({100*n_unlabeled/len(cells):.1f}%)")
    print(f"  Unique labels (regions): {unique_labels}")
    print(f"Wrote {output_csv}")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--outs", required=True, type=Path)
    ap.add_argument("--salas", required=True, type=Path)
    ap.add_argument("--output", required=True, type=Path)
    ap.add_argument("--max-dist", type=float, default=50.0,
                    help="Max distance (μm) for label inheritance (default 50)")
    args = ap.parse_args()
    generate_gt(args.outs, args.salas, args.output, args.max_dist)


if __name__ == "__main__":
    main()
