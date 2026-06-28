#!/usr/bin/env python
"""
Generate Xenium ground truth CSV from 10x's official graphclust analysis.

Used for: Xenium V1 Mouse Brain MultiSection 1/2/3

Notes:
- 10x graphclust is unsupervised but well-defined; serves as "soft GT" for ARI computation.
- Salas2025 NM uses Allen Brain Atlas P56 manual annotation (different from this).
- Perfectly aligning to Salas would require a complex SVG polygon -> cell coordinates transform (skip for now).

Output CSV columns: cell_id, ground_truth_cluster
"""
import argparse
import csv
import gzip
import sys
from pathlib import Path


def generate_gt(outs_dir: Path, output_csv: Path) -> None:
    """Read 10x graphclust output + cells.csv, generate cell_id -> cluster CSV."""
    clusters_csv = outs_dir / "analysis" / "clustering" / "gene_expression_graphclust" / "clusters.csv"
    cells_csv_gz = outs_dir / "cells.csv.gz"

    if not clusters_csv.exists():
        sys.exit(f"ERROR: {clusters_csv} not found. Run unzip first.")
    if not cells_csv_gz.exists():
        sys.exit(f"ERROR: {cells_csv_gz} not found.")

    # 10x graphclust CSV format: Barcode,Cluster
    print(f"Reading {clusters_csv}...")
    cell_to_cluster = {}
    with clusters_csv.open("r") as f:
        reader = csv.reader(f)
        header = next(reader)
        for row in reader:
            cell_id, cluster = row[0], row[1]
            cell_to_cluster[cell_id] = f"Cluster_{cluster}"
    print(f"  {len(cell_to_cluster)} cells with graphclust labels")

    # Read cells.csv.gz to verify cell list
    print(f"Reading {cells_csv_gz}...")
    with gzip.open(cells_csv_gz, "rt") as f:
        reader = csv.reader(f)
        header = next(reader)
        total_cells = 0
        unmatched = 0
        with output_csv.open("w", newline="") as out:
            w = csv.writer(out)
            w.writerow(["cell_id", "ground_truth_cluster"])
            for row in reader:
                cell_id = row[0]
                cluster = cell_to_cluster.get(cell_id)
                if cluster is None:
                    unmatched += 1
                    cluster = "Unassigned"
                w.writerow([cell_id, cluster])
                total_cells += 1

    n_clusters = len(set(cell_to_cluster.values()))
    print(f"  Total cells: {total_cells}")
    print(f"  Matched: {total_cells - unmatched} ({100*(total_cells-unmatched)/total_cells:.1f}%)")
    print(f"  Unique clusters: {n_clusters}")
    print(f"Wrote {output_csv}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--outs", required=True, type=Path,
                    help="Path to Xenium outs/ directory")
    ap.add_argument("--output", required=True, type=Path,
                    help="Path for output GT CSV")
    args = ap.parse_args()
    generate_gt(args.outs, args.output)


if __name__ == "__main__":
    main()
