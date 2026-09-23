#!/usr/bin/env python3
"""Build the IPMN-HG1 CCI dataset h5ad from the paper expression CSV.

Legitimate dataset prep (mirrors scripts/prepare_agent_runtime_cci_h5ad_inputs.py
+ agent_runtime/cci_input_preparation.prepare_cci_csv_to_h5ad). The IPMN CSVs are
the ONLY CCI inputs with no prepared h5ad — and unlike the MOSTA/DLPFC expression
CSVs (which carry only ``x,y,cell,cell_type`` + genes), the IPMN CSV interleaves 10
RCTD cell-type **fraction** columns (``B.cell``, ``T.cell``, ...) BEFORE the gene
block. Those fraction columns are deconvolution proportions, NOT genes, so they
must be EXCLUDED from the expression matrix X (otherwise CCI ligand-receptor
co-expression would run over 10 fake "genes"). We keep them in ``obs`` for
provenance, leaving X = pure genes, matching the MOSTA prepared h5ad layout
(obs: x/y/cell/cell_type; obsm['spatial']; X float32 gene matrix).

Source CSV (Benchmarking-CCI / Genome Biology 13059_2026_4063):
  data/functions/cci/raw/IPMN_HG1_exprsn_df.csv
    col 0 (Unnamed: 0) = Visium barcode (== ``cell``)
    x, y                = spatial pixel coords
    cell                = barcode id
    <10 *.cell columns> = RCTD cell-type fractions (sum -> 1.0 per spot)
    cell_type           = argmax cell-type label
    <19730 gene columns>= raw counts

GT for pathway-F1 scoring (HUMAN, IPMN-associated-cancer curated truth):
  data/derived/_audits/cell_communication_trials/table_s1_pathway_truth.v1.json
"""
from __future__ import annotations

from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
SRC_CSV = ROOT / "data/functions/cci/raw/IPMN_HG1_exprsn_df.csv"
OUT_H5AD = ROOT / "data/functions/cci/raw/prepared/IPMN_HG1.h5ad"

# Same metadata exclusion set as cci_input_preparation.METADATA_COLUMNS.
_META_COLUMNS = {"unnamed: 0", "x", "y", "cell", "cell_type"}


def _is_fraction_column(name: str) -> bool:
    """RCTD cell-type fraction columns end in '.cell' (B.cell, T.cell, ...)."""
    return name.endswith(".cell")


def main(argv: list[str] | None = None) -> int:
    import argparse

    ap = argparse.ArgumentParser(description="Build an IPMN CCI h5ad (default: HG1).")
    ap.add_argument("--sample", default="HG1", choices=["LG1", "HG1", "PDAC3"],
                    help="IPMN sample; the three Fig 3B single samples share one CSV layout")
    args = ap.parse_args(argv)
    src_csv = ROOT / f"data/functions/cci/raw/IPMN_{args.sample}_exprsn_df.csv"
    out_h5ad = ROOT / f"data/functions/cci/raw/prepared/IPMN_{args.sample}.h5ad"

    frame = pd.read_csv(src_csv)
    columns = [str(column) for column in frame.columns]

    # First column is the unnamed barcode index; alias it to `cell` if needed.
    if "cell" not in columns and columns and columns[0].strip().lower() == "unnamed: 0":
        frame = frame.rename(columns={columns[0]: "cell"})
        columns = [str(column) for column in frame.columns]

    missing = [c for c in ("x", "y", "cell", "cell_type") if c not in columns]
    if missing:
        raise ValueError(f"IPMN CSV missing required columns: {missing}")

    fraction_columns = [c for c in columns if _is_fraction_column(c)]
    expression_columns = [
        c
        for c in columns
        if c.strip().lower() not in _META_COLUMNS and not _is_fraction_column(c)
    ]
    if not expression_columns:
        raise ValueError("IPMN CSV has no gene expression columns")

    obs = pd.DataFrame(index=frame["cell"].astype(str))
    obs["x"] = pd.to_numeric(frame["x"], errors="coerce").to_numpy()
    obs["y"] = pd.to_numeric(frame["y"], errors="coerce").to_numpy()
    obs["cell"] = frame["cell"].astype(str).to_numpy()
    obs["cell_type"] = frame["cell_type"].astype(str).to_numpy()
    # Preserve the RCTD fractions as provenance (NOT part of X).
    for col in fraction_columns:
        obs[col] = pd.to_numeric(frame[col], errors="coerce").to_numpy()

    x = frame[expression_columns].apply(pd.to_numeric, errors="coerce").fillna(0.0)
    adata = ad.AnnData(
        X=x.to_numpy(dtype=np.float32),
        obs=obs,
        var=pd.DataFrame(index=[str(c) for c in expression_columns]),
    )
    adata.obsm["spatial"] = obs[["x", "y"]].to_numpy(dtype=np.float32)
    adata.uns["cci_celltype_fraction_columns"] = list(fraction_columns)
    adata.uns["source_csv"] = src_csv.relative_to(ROOT).as_posix()

    out_h5ad.parent.mkdir(parents=True, exist_ok=True)
    adata.write_h5ad(out_h5ad)

    print(f"wrote {out_h5ad.relative_to(ROOT)}")
    print(f"  shape = ({adata.n_obs}, {adata.n_vars})  (genes only; fractions in obs)")
    print(f"  cell_type ({adata.obs['cell_type'].nunique()}): "
          f"{adata.obs['cell_type'].value_counts().to_dict()}")
    print(f"  fraction cols kept in obs ({len(fraction_columns)}): {fraction_columns}")
    print(f"  obsm['spatial'] = {adata.obsm['spatial'].shape}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
