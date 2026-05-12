"""Slide-seq v2 loader — high-resolution bead-array spatial transcriptomics.

Data layout:
    <dataset>/
        Puck_XXX.digital_expression.txt.gz   # gzipped TSV, genes × beads (transposed)
        Puck_XXX_bead_locations.csv          # barcode, xcoord, ycoord (comma-sep)
           OR
        Puck_XXX_coords.csv                  # alternative format with index col
        ssHippo_RCTD.csv                     # optional RCTD cell-type annotations

Coordinates are in arbitrary puck units that approximate microns (each bead
is ~10μm, so coords are treated as microns directly per Rodriques et al.).
"""
from __future__ import annotations

import csv
import gzip
from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.coord_normalizer import ensure_float64_coords

if TYPE_CHECKING:
    import anndata as ad


SLIDESEQ_BEAD_DIAMETER_UM = 10.0


class SlideSeqLoader(BaseLoader):
    """Loader for Slide-seq v2 bead-array spatial transcriptomics data."""

    name = "slide_seq"

    def detect_format(self, path: Path) -> bool:
        """Detect Slide-seq: *.digital_expression.txt.gz in path."""
        try:
            path = Path(path)
            if not path.is_dir():
                return False
            return any(path.glob("*.digital_expression.txt.gz"))
        except Exception:
            return False

    def load(self, path: Path, *, subsample_n: int | None = None, **kwargs) -> "ad.AnnData":
        """Load Slide-seq v2 data.

        Args:
            path: Path to Slide-seq dataset directory.
            subsample_n: Max beads to keep after loading. None = keep all.
                Set to 30000 for 13GB RAM machines running Novae/BANKSY.
            **kwargs: Ignored.

        Returns:
            AnnData with obsm['spatial'] in microns and spatial_metadata.
        """
        import anndata as ad
        import numpy as np
        import pandas as pd
        from scipy import sparse

        path = Path(path)
        expr_files = list(path.glob("*.digital_expression.txt.gz"))
        if not expr_files:
            raise FileNotFoundError(
                f"No *.digital_expression.txt.gz found in {path}"
            )
        expr_file = expr_files[0]

        # Load expression matrix — file is genes × beads (transposed).
        # Use chunked sparse construction to avoid dense 5GB+ DataFrame.
        gene_names, bead_barcodes, X = self._load_expression_sparse(expr_file)

        # Load bead coordinates — file format varies between pucks
        coords_df = self._load_bead_coords(path)
        coords = self._align_coords(bead_barcodes, coords_df)

        # Build AnnData
        obs = pd.DataFrame(index=bead_barcodes)

        # Optional RCTD annotations (hippocampus puck)
        rctd_files = list(path.glob("*RCTD*.csv")) + list(path.glob("*rctd*.csv"))
        if rctd_files:
            rctd_df = pd.read_csv(rctd_files[0], index_col=0)
            for col in ("spot_class", "celltype_1", "celltype_2"):
                if col in rctd_df.columns:
                    obs[col] = obs.index.map(rctd_df[col].to_dict())

        adata = ad.AnnData(
            X=X,
            obs=obs,
            var=pd.DataFrame(index=gene_names),
        )
        adata.obsm["spatial"] = coords
        ensure_float64_coords(adata)

        # Subsample if requested (for memory safety on 13GB RAM machines)
        if subsample_n is not None and adata.n_obs > subsample_n:
            rng = np.random.default_rng(42)
            idx = np.sort(rng.choice(adata.n_obs, subsample_n, replace=False))
            adata = adata[idx].copy()
            print(f"  [SlideSeqLoader] Subsampled {subsample_n}/{len(bead_barcodes)} beads")

        self._inject_metadata(adata, SpatialMetadata(
            platform="slide_seq",
            resolution_um=SLIDESEQ_BEAD_DIAMETER_UM,
            has_he=False,
            platform_version="slide_seq_v2",
            extra={
                "puck_name": expr_file.stem.replace(".digital_expression.txt", ""),
                "has_rctd": bool(rctd_files),
            },
        ))

        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "slide_seq",
            "default_resolution_um": SLIDESEQ_BEAD_DIAMETER_UM,
            "supports_multi_resolution": False,
            "typical_n_genes": 20000,
            "typical_n_cells_range": (30000, 100000),
            "has_boundaries": False,
        }

    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        """Slide-seq coordinates are treated as microns — just ensure float64."""
        return ensure_float64_coords(adata)

    # ─── Internal helpers ─────────────────────────────────────────

    @staticmethod
    def _load_expression_sparse(expr_file: Path):
        """Load genes×beads TSV into a transposed sparse CSR matrix.

        Reads line-by-line to avoid materializing the full dense matrix
        in memory. Peak memory: ~2× the final sparse matrix size instead
        of the full dense 5GB+ DataFrame.

        Returns:
            (gene_names: list[str], bead_barcodes: list[str], X: csr_matrix)
            where X is (n_beads, n_genes) sparse float32.
        """
        import gzip
        import numpy as np
        from scipy import sparse

        rows_data = []  # list of (gene_idx, [(bead_idx, value), ...])
        bead_barcodes = None
        gene_names = []

        with gzip.open(str(expr_file), "rt", encoding="utf-8") as f:
            header = f.readline().rstrip("\n").split("\t")
            bead_barcodes = header[1:]  # first column is GENE name
            n_beads = len(bead_barcodes)

            for gene_idx, line in enumerate(f):
                parts = line.rstrip("\n").split("\t")
                gene_names.append(parts[0])
                # Only store non-zero entries
                row_entries = []
                for bead_idx, val_str in enumerate(parts[1:]):
                    if val_str and val_str != "0" and val_str != "0.0":
                        try:
                            v = float(val_str)
                            if v != 0.0:
                                row_entries.append((bead_idx, v))
                        except ValueError:
                            pass
                rows_data.append(row_entries)

        n_genes = len(gene_names)

        # Build COO data for the TRANSPOSED matrix (beads × genes)
        total_nnz = sum(len(r) for r in rows_data)
        row_idx = np.empty(total_nnz, dtype=np.int32)
        col_idx = np.empty(total_nnz, dtype=np.int32)
        data = np.empty(total_nnz, dtype=np.float32)

        pos = 0
        for gene_i, entries in enumerate(rows_data):
            for bead_i, val in entries:
                row_idx[pos] = bead_i   # transposed: bead is row
                col_idx[pos] = gene_i   # transposed: gene is col
                data[pos] = val
                pos += 1

        X = sparse.csr_matrix(
            (data, (row_idx, col_idx)),
            shape=(n_beads, n_genes),
            dtype=np.float32,
        )

        print(
            f"  [SlideSeqLoader] Loaded {n_genes} genes × {n_beads} beads "
            f"(nnz={X.nnz}, density={X.nnz / (n_genes * n_beads):.4f})"
        )
        return gene_names, bead_barcodes, X

    @staticmethod
    def _load_bead_coords(path: Path):
        """Load bead coordinates. Handles two known formats:

        Format A (hippocampus): MIXED DELIMITER
            Header: TAB-separated → "barcodes\\txcoord\\tycoord"
            Data:   COMMA-separated → "AACGTCATAATCGT,888.95,3219.5"
            Cols:   barcode, xcoord, ycoord (barcode first, no index)

        Format B (olfactory_bulb, somatosensory): standard CSV
            Header: ",xcoord,ycoord,barcode"
            Data:   "0,10.298,3031.2,TTTTTTTTTTTTTT"
            Cols:   index, xcoord, ycoord, barcode (barcode last, has index)
        """
        import pandas as pd

        candidates = (
            list(path.glob("*_bead_locations.csv"))
            + list(path.glob("*_coords.csv"))
            + list(path.glob("*bead*.csv"))
            + list(path.glob("*coord*.csv"))
        )
        if not candidates:
            raise FileNotFoundError(
                f"No bead locations / coords CSV found in {path}"
            )

        coords_file = candidates[0]

        # Read first TWO lines to detect format
        with open(coords_file, "r", encoding="utf-8") as f:
            header_line = f.readline().rstrip("\n")
            data_line = f.readline().rstrip("\n")

        # Format A: header has TAB but data has COMMA (hippocampus)
        if "\t" in header_line and "," in data_line and "\t" not in data_line:
            df = pd.read_csv(
                coords_file, skiprows=1, header=None,
                names=["barcode", "xcoord", "ycoord"],
            )
        else:
            # Format B: standard CSV (may have index column)
            df = pd.read_csv(coords_file, index_col=0)

        return df

    @staticmethod
    def _align_coords(bead_barcodes: list[str], coords_df):
        """Align coordinates to bead order.

        coords_df may have columns: barcodes/barcode, xcoord/x_coord/x, ycoord/y_coord/y.
        """
        import numpy as np

        # Find barcode column
        barcode_col = None
        for cand in ("barcodes", "barcode", "Barcode", "Barcodes"):
            if cand in coords_df.columns:
                barcode_col = cand
                break

        if barcode_col is None and coords_df.index.name in ("barcodes", "barcode"):
            coords_df = coords_df.reset_index()
            barcode_col = coords_df.columns[0]

        # Find x/y columns
        x_col = next(
            (c for c in coords_df.columns
             if c.lower() in ("xcoord", "x_coord", "x", "center_x", "centerx")),
            None,
        )
        y_col = next(
            (c for c in coords_df.columns
             if c.lower() in ("ycoord", "y_coord", "y", "center_y", "centery")),
            None,
        )
        if x_col is None or y_col is None:
            raise ValueError(
                f"Could not find x/y coordinate columns in {list(coords_df.columns)}"
            )

        # Build lookup
        n_beads = len(bead_barcodes)
        coords = np.full((n_beads, 2), np.nan, dtype=np.float64)

        if barcode_col is None:
            # Align by row order if lengths match
            if len(coords_df) == n_beads:
                coords[:, 0] = coords_df[x_col].to_numpy(dtype=np.float64)
                coords[:, 1] = coords_df[y_col].to_numpy(dtype=np.float64)
            return coords

        bc_to_idx = {bc: i for i, bc in enumerate(bead_barcodes)}
        for _, row in coords_df.iterrows():
            bc = str(row[barcode_col])
            idx = bc_to_idx.get(bc)
            if idx is None:
                continue
            coords[idx] = [float(row[x_col]), float(row[y_col])]

        return coords
