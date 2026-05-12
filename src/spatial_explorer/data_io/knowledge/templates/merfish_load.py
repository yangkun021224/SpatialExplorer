"""MERFISH loading template (Moffitt format).

Platform: MERFISH (single-cell, targeted panel)
Input: Single CSV with metadata + expression columns
Output: AnnData with obsm['spatial'] in microns (already native unit)
Note: 162-gene panel — DO NOT do HVG selection
Note: Expression is NORMALIZED (not raw counts) — DO NOT re-normalize

Verified against: moffitt_hypothalamic_preoptic (1,027,848 cells × 161 genes)
"""
import numpy as np
import pandas as pd
import anndata as ad
from pathlib import Path
from scipy import sparse


SUBSAMPLE_DEFAULT = 200_000

METADATA_COLS = {
    "Cell_ID", "Animal_ID", "Animal_sex", "Behavior", "Bregma",
    "Centroid_X", "Centroid_Y", "Cell_class", "Neuron_cluster_ID",
}

BLANK_PREFIXES = ("Blank_", "blank_", "NegControl")


def detect(path: Path) -> bool:
    """Check for MERFISH: CSV with Centroid_X/Centroid_Y in header."""
    path = Path(path)
    if not path.is_dir():
        return False
    for csv_file in path.glob("*.csv"):
        try:
            with open(csv_file, "r", encoding="utf-8") as f:
                header = f.readline().strip()
            cols_lower = {c.strip().strip('"').lower() for c in header.split(",")}
            if "centroid_x" in cols_lower and "centroid_y" in cols_lower:
                return True
        except Exception:
            continue
    return False


def load(data_path: Path, subsample_n: int = SUBSAMPLE_DEFAULT, adata_path: str = None) -> "AnnData":
    """Load MERFISH data from single CSV."""
    data_path = Path(data_path)

    # Find the CSV
    csv_file = None
    for f in data_path.glob("*.csv"):
        with open(f, "r", encoding="utf-8") as fh:
            header = fh.readline()
        if "Centroid_X" in header or "centroid_x" in header.lower():
            csv_file = f
            break

    if csv_file is None:
        raise FileNotFoundError(f"No MERFISH CSV found in {data_path}")

    df = pd.read_csv(csv_file)

    # Subsample early to save memory
    if subsample_n and len(df) > subsample_n:
        df = df.sample(n=subsample_n, random_state=42).reset_index(drop=True)
        print(f"  [MERFISH] Subsampled to {subsample_n} cells")

    # Split metadata vs gene columns
    meta_cols = [c for c in df.columns if c in METADATA_COLS]
    gene_cols = [c for c in df.columns
                 if c not in METADATA_COLS
                 and not any(c.startswith(p) for p in BLANK_PREFIXES)]

    # Coordinates (already in microns — may contain negative values, that's normal)
    x_col = next((c for c in df.columns if c.lower() == "centroid_x"), None)
    y_col = next((c for c in df.columns if c.lower() == "centroid_y"), None)
    coords = df[[x_col, y_col]].to_numpy(dtype=np.float64)

    # Expression matrix (already normalized — NOT raw counts)
    X = sparse.csr_matrix(df[gene_cols].to_numpy(dtype=np.float32))

    # Build obs
    obs = df[meta_cols].copy()
    if "Cell_ID" in obs.columns:
        obs.index = obs["Cell_ID"].astype(str)
    else:
        obs.index = [f"cell_{i}" for i in range(len(df))]

    adata = ad.AnnData(X=X, obs=obs, var=pd.DataFrame(index=gene_cols))
    adata.obsm["spatial"] = coords

    # Metadata
    adata.uns["spatial_metadata"] = {
        "platform": "merfish",
        "resolution_um": 1.0,
        "has_he": False,
        "coord_unit": "um",
        "platform_version": "merfish_moffitt",
    }

    if adata_path:
        adata.write_h5ad(adata_path)

    return adata


def validate(adata) -> list:
    """Validate loaded MERFISH adata."""
    issues = []
    if "spatial" not in adata.obsm:
        issues.append("MISSING_SPATIAL")
    elif np.isnan(adata.obsm["spatial"]).any():
        n_nan = np.isnan(adata.obsm["spatial"]).any(axis=1).sum()
        issues.append(f"NAN_COORDS: {n_nan}/{adata.n_obs} cells have NaN")
    if adata.n_vars > 500:
        issues.append(f"UNEXPECTED_GENE_COUNT: {adata.n_vars} (MERFISH typically 100-300)")
    if hasattr(adata.X, "nnz") and adata.X.nnz == 0:
        issues.append("EMPTY_MATRIX")
    return issues
