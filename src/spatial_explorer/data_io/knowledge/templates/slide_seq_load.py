"""Slide-seq v2 loading template.

Platform: Slide-seq v2 (bead-array, 10μm beads)
Input: digital_expression.txt.gz (genes×beads TSV) + bead_locations/coords CSV
Output: AnnData with obsm['spatial'] in microns

CRITICAL: Coordinate file format varies between pucks!
- hippocampus: MIXED DELIMITER (header=TAB, data=COMMA), cols=(barcode,x,y)
- olfactory/somatosensory: standard CSV with index, cols=(idx,x,y,barcode)

Verified against: hippocampus_puck_200115_08, olfactory_bulb, somatosensory_cortex
"""
import gzip
import numpy as np
import pandas as pd
import anndata as ad
from pathlib import Path
from scipy import sparse


def detect(path: Path) -> bool:
    """Check for Slide-seq: *.digital_expression.txt.gz."""
    path = Path(path)
    if not path.is_dir():
        return False
    return any(path.glob("*.digital_expression.txt.gz"))


def load(data_path: Path, adata_path: str = None) -> "AnnData":
    """Load Slide-seq v2 data with sparse matrix construction."""
    data_path = Path(data_path)

    # Find expression file
    expr_file = next(data_path.glob("*.digital_expression.txt.gz"))

    # Load expression as sparse (genes × beads → transpose to beads × genes)
    gene_names, bead_barcodes, X = _load_expression_sparse(expr_file)

    # Load coordinates (handles format variants)
    coords = _load_coords(data_path, bead_barcodes)

    # Build AnnData
    obs = pd.DataFrame(index=bead_barcodes)

    # Optional RCTD annotations
    rctd_files = list(data_path.glob("*RCTD*.csv")) + list(data_path.glob("*rctd*.csv"))
    if rctd_files:
        rctd_df = pd.read_csv(rctd_files[0], index_col=0)
        for col in ("spot_class", "celltype_1", "celltype_2"):
            if col in rctd_df.columns:
                obs[col] = obs.index.map(rctd_df[col].to_dict())

    adata = ad.AnnData(X=X, obs=obs, var=pd.DataFrame(index=gene_names))
    adata.obsm["spatial"] = coords

    # Metadata
    adata.uns["spatial_metadata"] = {
        "platform": "slide_seq",
        "resolution_um": 10.0,
        "has_he": False,
        "coord_unit": "um",
        "platform_version": "slide_seq_v2",
    }

    if adata_path:
        adata.write_h5ad(adata_path)

    return adata


def _load_expression_sparse(expr_file: Path):
    """Read genes×beads gzipped TSV into transposed sparse CSR.

    Reads line-by-line to avoid dense 5GB+ DataFrame OOM.
    """
    rows_data = []
    gene_names = []

    with gzip.open(str(expr_file), "rt", encoding="utf-8") as f:
        header = f.readline().rstrip("\n").split("\t")
        bead_barcodes = header[1:]
        n_beads = len(bead_barcodes)

        for line in f:
            parts = line.rstrip("\n").split("\t")
            gene_names.append(parts[0])
            row_entries = []
            for bead_idx, val_str in enumerate(parts[1:]):
                if val_str and val_str != "0":
                    try:
                        v = float(val_str)
                        if v != 0.0:
                            row_entries.append((bead_idx, v))
                    except ValueError:
                        pass
            rows_data.append(row_entries)

    n_genes = len(gene_names)
    total_nnz = sum(len(r) for r in rows_data)

    # Build COO for transposed matrix (beads × genes)
    row_idx = np.empty(total_nnz, dtype=np.int32)
    col_idx = np.empty(total_nnz, dtype=np.int32)
    data = np.empty(total_nnz, dtype=np.float32)

    pos = 0
    for gene_i, entries in enumerate(rows_data):
        for bead_i, val in entries:
            row_idx[pos] = bead_i
            col_idx[pos] = gene_i
            data[pos] = val
            pos += 1

    X = sparse.csr_matrix((data, (row_idx, col_idx)), shape=(n_beads, n_genes))
    print(f"  [SlideSeq] {n_genes} genes × {n_beads} beads, nnz={X.nnz}")
    return gene_names, bead_barcodes, X


def _load_coords(data_path: Path, bead_barcodes: list) -> np.ndarray:
    """Load bead coordinates, handling format variants.

    Variant A (hippocampus): header=TAB, data=COMMA, cols=(barcode,x,y)
    Variant B (olfactory/somatosensory): standard CSV, cols=(idx,x,y,barcode)
    """
    # Find coordinate file
    candidates = (
        list(data_path.glob("*_bead_locations.csv"))
        + list(data_path.glob("*_coords.csv"))
    )
    if not candidates:
        raise FileNotFoundError(f"No coordinate file found in {data_path}")
    coords_file = candidates[0]

    # Detect format by reading first two lines
    with open(coords_file, "r", encoding="utf-8") as f:
        header_line = f.readline().rstrip("\n")
        data_line = f.readline().rstrip("\n")

    # Variant A: header has TAB but data has COMMA (hippocampus)
    if "\t" in header_line and "," in data_line and "\t" not in data_line:
        df = pd.read_csv(coords_file, skiprows=1, header=None,
                         names=["barcode", "xcoord", "ycoord"])
        barcode_col = "barcode"
        x_col, y_col = "xcoord", "ycoord"
    else:
        # Variant B: standard CSV with index column
        df = pd.read_csv(coords_file, index_col=0)
        # Find barcode and coord columns
        barcode_col = next((c for c in df.columns if c.lower() in ("barcode", "barcodes")), None)
        x_col = next((c for c in df.columns if c.lower() in ("xcoord", "x_coord", "x")), None)
        y_col = next((c for c in df.columns if c.lower() in ("ycoord", "y_coord", "y")), None)

    if x_col is None or y_col is None:
        raise ValueError(f"Cannot find x/y columns in {coords_file}: {list(df.columns)}")

    # Build barcode → (x, y) lookup
    if barcode_col and barcode_col in df.columns:
        bc_to_xy = dict(zip(
            df[barcode_col].astype(str),
            zip(df[x_col].astype(float), df[y_col].astype(float))
        ))
    else:
        # Align by row order (barcodes match expression header order)
        bc_to_xy = dict(zip(
            [str(i) for i in range(len(df))],
            zip(df[x_col].astype(float), df[y_col].astype(float))
        ))
        # Actually use bead_barcodes order directly
        coords = np.column_stack([
            df[x_col].to_numpy(dtype=np.float64),
            df[y_col].to_numpy(dtype=np.float64),
        ])
        if len(coords) == len(bead_barcodes):
            return coords

    # Align to bead_barcodes order
    n = len(bead_barcodes)
    coords = np.full((n, 2), np.nan, dtype=np.float64)
    for i, bc in enumerate(bead_barcodes):
        xy = bc_to_xy.get(bc)
        if xy:
            coords[i] = xy

    n_matched = np.isfinite(coords[:, 0]).sum()
    print(f"  [SlideSeq] Coords matched: {n_matched}/{n} beads")
    if n_matched < n * 0.5:
        print(f"  [SlideSeq] WARNING: <50% barcodes matched — check format!")

    return coords


def validate(adata) -> list:
    """Validate loaded Slide-seq adata."""
    issues = []
    if "spatial" not in adata.obsm:
        issues.append("MISSING_SPATIAL")
    else:
        n_nan = np.isnan(adata.obsm["spatial"]).any(axis=1).sum()
        if n_nan > 0:
            pct = 100 * n_nan / adata.n_obs
            issues.append(f"NAN_COORDS: {n_nan}/{adata.n_obs} beads ({pct:.1f}%) have NaN coords")
    if hasattr(adata.X, "nnz") and adata.X.nnz == 0:
        issues.append("EMPTY_MATRIX")
    return issues
