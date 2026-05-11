"""MERFISH loader — single-cell spatial transcriptomics (Vizgen / Moffitt format).

Data layout (Moffitt 2018 hypothalamic format):
    <dataset>/
        <NAME>_merfish_all_cells.csv   # Single large CSV

CSV columns:
    metadata (first 9): Cell_ID, Animal_ID, Animal_sex, Behavior, Bregma,
                       Centroid_X, Centroid_Y, Cell_class, Neuron_cluster_ID
    expression (rest): Gene1, Gene2, ..., Blank_1, ..., Blank_5

Coordinates (Centroid_X, Centroid_Y) are in microns (native MERFISH unit).
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.coord_normalizer import ensure_float64_coords

if TYPE_CHECKING:
    import anndata as ad


MERFISH_EFFECTIVE_RESOLUTION_UM = 1.0  # Single-cell resolution
MERFISH_DEFAULT_SUBSAMPLE_N = 200_000  # 1M cells → 200k for 13GB RAM machines

# Known metadata column names in Moffitt-style MERFISH CSVs
_METADATA_COLS = frozenset({
    "Cell_ID", "cell_id", "Animal_ID", "animal_ID", "Animal_sex", "animal_sex",
    "Behavior", "behavior", "Bregma", "bregma",
    "Centroid_X", "Centroid_Y", "centroid_x", "centroid_y",
    "Cell_class", "cell_class", "Neuron_cluster_ID", "neuron_cluster_ID",
    "fov", "FOV", "volume", "Volume",
})

# Common MERFISH control probe prefixes
_BLANK_PREFIXES = ("Blank_", "blank_", "NegControl", "neg_control")


class MERFISHLoader(BaseLoader):
    """Loader for MERFISH single-cell spatial transcriptomics data."""

    name = "merfish"

    def detect_format(self, path: Path) -> bool:
        """Detect MERFISH: a CSV in path whose header contains Centroid_X/Y."""
        try:
            path = Path(path)
            if not path.is_dir():
                return False
            for csv_file in path.glob("*.csv"):
                if self._header_has_centroids(csv_file):
                    return True
            return False
        except Exception:
            return False

    def load(self, path: Path, *, subsample_n: int | None = MERFISH_DEFAULT_SUBSAMPLE_N, **kwargs) -> "ad.AnnData":
        """Load MERFISH data from a single CSV.

        Args:
            path: Path to MERFISH dataset directory or a .csv file directly.
            subsample_n: Max cells to load. Default 200k to control memory
                on 13GB RAM machines. None = load all (~1M cells).
            **kwargs: Ignored.

        Returns:
            AnnData with obsm['spatial'] in microns and spatial_metadata.
        """
        import anndata as ad
        import numpy as np
        import pandas as pd
        from scipy import sparse

        path = Path(path)
        if path.is_dir():
            csv_files = list(path.glob("*.csv"))
            csv_file = None
            for f in csv_files:
                if self._header_has_centroids(f):
                    csv_file = f
                    break
            if csv_file is None:
                raise FileNotFoundError(
                    f"No MERFISH CSV (header with Centroid_X/Y) found in {path}"
                )
        else:
            csv_file = path

        df = pd.read_csv(csv_file)

        # Subsample if too large
        if subsample_n is not None and len(df) > subsample_n:
            print(
                f"  [MERFISHLoader] subsampling {subsample_n}/{len(df)} "
                f"cells to control memory"
            )
            df = df.sample(n=subsample_n, random_state=42).reset_index(drop=True)

        # Split metadata and expression columns
        meta_cols, gene_cols = self._split_columns(df.columns.tolist())

        # Extract coordinates (Moffitt uses Centroid_X/Centroid_Y)
        x_col = next((c for c in df.columns if c.lower() == "centroid_x"), None)
        y_col = next((c for c in df.columns if c.lower() == "centroid_y"), None)
        if x_col is None or y_col is None:
            raise ValueError(
                f"MERFISH CSV {csv_file} missing Centroid_X/Centroid_Y columns"
            )
        coords = df[[x_col, y_col]].to_numpy(dtype=np.float64)

        # Build expression matrix (cells × genes)
        X = df[gene_cols].to_numpy(dtype=np.float32)

        # Build obs from metadata columns (preserve GT + biological context)
        obs = df[meta_cols].copy()
        if "Cell_ID" in obs.columns:
            obs.index = obs["Cell_ID"].astype(str)
        elif "cell_id" in obs.columns:
            obs.index = obs["cell_id"].astype(str)
        else:
            obs.index = [f"cell_{i}" for i in range(len(df))]

        adata = ad.AnnData(
            X=sparse.csr_matrix(X),
            obs=obs,
            var=pd.DataFrame(index=gene_cols),
        )
        adata.obsm["spatial"] = coords

        # Normalize (already in microns, just ensure shape/dtype)
        ensure_float64_coords(adata)

        self._inject_metadata(adata, SpatialMetadata(
            platform="merfish",
            resolution_um=MERFISH_EFFECTIVE_RESOLUTION_UM,
            has_he=False,
            platform_version="merfish_moffitt",
            extra={
                "n_blank_probes": sum(
                    1 for g in gene_cols if any(g.startswith(p) for p in _BLANK_PREFIXES)
                ),
                "source_csv": str(csv_file),
            },
        ))

        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "merfish",
            "default_resolution_um": MERFISH_EFFECTIVE_RESOLUTION_UM,
            "supports_multi_resolution": False,
            "typical_n_genes": 150,
            "typical_n_cells_range": (50000, 2000000),
            "has_boundaries": False,
        }

    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        """MERFISH coordinates are already in microns — just ensure float64."""
        return ensure_float64_coords(adata)

    # ─── Internal helpers ─────────────────────────────────────────

    @staticmethod
    def _header_has_centroids(csv_file: Path) -> bool:
        """Check first line of CSV for Centroid_X / centroid_x columns."""
        try:
            with open(csv_file, "r", encoding="utf-8") as f:
                header = f.readline().strip()
            cols_lower = {c.strip().strip('"').lower() for c in header.split(",")}
            return "centroid_x" in cols_lower and "centroid_y" in cols_lower
        except Exception:
            return False

    @staticmethod
    def _split_columns(columns: list[str]) -> tuple[list[str], list[str]]:
        """Split CSV columns into (metadata, gene) lists.

        Heuristic:
        - Columns in _METADATA_COLS are metadata.
        - Everything else (including Blank_N) is a gene/probe column.
        """
        meta = [c for c in columns if c in _METADATA_COLS]
        genes = [c for c in columns if c not in _METADATA_COLS]
        return meta, genes
