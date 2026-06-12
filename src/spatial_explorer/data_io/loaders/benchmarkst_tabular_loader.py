"""BenchmarkST tabular loaders.

These loaders mirror the BenchmarkST reproducibility data conventions for
families that are not distributed as ready-to-use h5ad/10x folders:

- HER2 positive breast tumors: ST count TSV + labeled coordinates TSV
- mouse hypothalamus MERFISH: count/info xlsx sheets
- mouse prefrontal cortex STARmap: count/info xlsx sheets

They intentionally avoid changing agent/tool logic. The goal is to expose the
same families as standard AnnData objects for validation and later benchmark
runs.
"""
from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from spatial_explorer.data_io.base_loader import BaseLoader, SpatialMetadata
from spatial_explorer.data_io.coord_normalizer import ensure_float64_coords

if TYPE_CHECKING:
    import anndata as ad


def _resolve_root(path: Path, required: tuple[str, ...]) -> Path:
    """Return the directory containing all required relative paths."""
    path = Path(path)
    candidates = [path] if path.is_dir() else [path.parent]
    candidates.extend(path.parents)
    for candidate in candidates:
        if all((candidate / rel).exists() for rel in required):
            return candidate
    raise FileNotFoundError(
        f"Could not resolve BenchmarkST root for {path}; required={required}"
    )


def _categorize_small_obs_columns(obs) -> None:
    """Make low-cardinality object columns stable for h5ad writing."""
    import pandas as pd

    for col in list(obs.columns):
        series = obs[col]
        if str(series.dtype) == "object":
            text = series.astype("string").fillna("")
            if text.nunique(dropna=False) <= max(128, int(0.1 * len(text))):
                obs[col] = pd.Categorical(text.astype(str))
            else:
                obs[col] = text.astype(str)


def _first_existing_file(paths: list[Path]) -> Path | None:
    for path in paths:
        if path.exists() and path.is_file():
            return path
    return None


def _resolve_her2_he_path(root: Path, section_id: str) -> Path | None:
    """Find the source HER2ST H&E image for a section."""
    section = section_id.strip()
    patient = section[:1]
    image_dir = root / "ST-imgs" / patient / section
    if not image_dir.exists():
        return None
    candidates: list[Path] = []
    for pattern in ("*HE*.jpg", "*HE*.jpeg", "*HE*.png", "*.jpg", "*.jpeg", "*.png"):
        candidates.extend(sorted(image_dir.glob(pattern)))
    return _first_existing_file(candidates)


class BenchmarkSTHer2STLoader(BaseLoader):
    """Loader for BenchmarkST HER2ST breast tumor sections."""

    name = "benchmarkst_her2st"

    def detect_format(self, path: Path) -> bool:
        try:
            root = _resolve_root(
                Path(path),
                ("ST-cnts", "ST-spotfiles", "ST-pat/lbl"),
            )
            return root.exists()
        except Exception:
            return False

    def load(self, path: Path, *, section_id: str = "A1", **kwargs) -> "ad.AnnData":
        import anndata as ad
        import numpy as np
        import pandas as pd
        from scipy import sparse

        root = _resolve_root(
            Path(path),
            ("ST-cnts", "ST-spotfiles", "ST-pat/lbl"),
        )
        cnt_file = root / "ST-cnts" / f"{section_id}.tsv"
        coord_file = root / "ST-spotfiles" / f"{section_id}_selection.tsv"
        gt_file = root / "ST-pat" / "lbl" / f"{section_id}_labeled_coordinates.tsv"
        if not cnt_file.exists():
            raise FileNotFoundError(cnt_file)
        if not gt_file.exists():
            raise FileNotFoundError(gt_file)

        cnt = pd.read_csv(cnt_file, sep="\t")
        spot_col = cnt.columns[0]
        cnt[spot_col] = cnt[spot_col].astype(str)
        cnt = cnt.set_index(spot_col)

        gt = pd.read_csv(gt_file, sep="\t")
        required_gt_cols = {"x", "y", "pixel_x", "pixel_y", "label"}
        missing = required_gt_cols - set(gt.columns)
        if missing:
            raise ValueError(f"{gt_file} missing columns: {sorted(missing)}")
        gt = gt.dropna(subset=["x", "y", "pixel_x", "pixel_y", "label"]).copy()
        gt["spot_id"] = (
            gt["x"].round().astype(int).astype(str)
            + "x"
            + gt["y"].round().astype(int).astype(str)
        )
        gt = gt.drop_duplicates("spot_id").set_index("spot_id")

        common = [idx for idx in cnt.index.astype(str) if idx in gt.index]
        if not common:
            raise ValueError(f"No HER2ST count/label overlap for section {section_id}")

        gene_cols = [str(c) for c in cnt.columns]
        X = sparse.csr_matrix(cnt.loc[common].to_numpy(dtype=np.float32))
        obs = gt.loc[common].copy()
        obs.index = common
        obs.index.name = None
        obs["original_clusters"] = obs["label"].astype(str)

        if coord_file.exists():
            coords = pd.read_csv(coord_file, sep="\t")
            if {"x", "y"}.issubset(coords.columns):
                coords["spot_id"] = (
                    coords["x"].astype(int).astype(str)
                    + "x"
                    + coords["y"].astype(int).astype(str)
                )
                coords = coords.drop_duplicates("spot_id").set_index("spot_id")
                for col in ["x", "y", "new_x", "new_y", "selected"]:
                    if col in coords.columns:
                        obs[f"spotfile_{col}"] = coords.reindex(common)[col].values

        _categorize_small_obs_columns(obs)
        adata = ad.AnnData(
            X=X,
            obs=obs,
            var=pd.DataFrame(index=gene_cols),
        )
        adata.obsm["spatial"] = obs[["pixel_x", "pixel_y"]].to_numpy(dtype=np.float64)
        adata.var_names_make_unique()
        ensure_float64_coords(adata)

        annotated_img = root / "ST-pat" / "img" / f"{section_id}_annotated.png"
        source_img = _resolve_her2_he_path(root, section_id)
        self._inject_metadata(adata, SpatialMetadata(
            platform="benchmarkst_her2st",
            resolution_um=1.0,
            has_he=source_img is not None or annotated_img.exists(),
            coord_unit="pixel",
            platform_version="benchmarkst_her2st_tsv",
            extra={
                "benchmark": "BenchmarkST",
                "section_id": section_id,
                "ground_truth_col": "original_clusters",
                "normalization_state": "raw_counts",
                "source_image_path": str(source_img) if source_img is not None else "",
                "source_annotated_image_path": str(annotated_img) if annotated_img.exists() else "",
                "source_count_path": str(cnt_file),
                "source_gt_path": str(gt_file),
                "source_coord_path": str(coord_file) if coord_file.exists() else "",
            },
        ))
        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "benchmarkst_her2st",
            "default_resolution_um": 1.0,
            "supports_multi_resolution": False,
            "typical_n_genes": 15000,
            "typical_n_cells_range": (150, 750),
            "has_boundaries": False,
        }

    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        return ensure_float64_coords(adata)


class BenchmarkSTMerfishHypothalamusLoader(BaseLoader):
    """Loader for BenchmarkST mouse hypothalamus MERFISH sections."""

    name = "benchmarkst_mhypo"

    def detect_format(self, path: Path) -> bool:
        try:
            root = _resolve_root(
                Path(path),
                ("MERFISH_Animal1_cnts.xlsx", "MERFISH_Animal1_info.xlsx"),
            )
            return root.exists()
        except Exception:
            return False

    def load(self, path: Path, *, section_id: str = "-0.04", **kwargs) -> "ad.AnnData":
        import anndata as ad
        import numpy as np
        import pandas as pd
        from scipy import sparse

        root = _resolve_root(
            Path(path),
            ("MERFISH_Animal1_cnts.xlsx", "MERFISH_Animal1_info.xlsx"),
        )
        cnt_file = root / "MERFISH_Animal1_cnts.xlsx"
        info_file = root / "MERFISH_Animal1_info.xlsx"
        cnt = pd.read_excel(cnt_file, sheet_name=section_id)
        info = pd.read_excel(info_file, sheet_name=section_id)

        if cnt.shape[1] < 2:
            raise ValueError(f"{cnt_file} sheet {section_id} has no cell columns")
        if info.shape[1] not in {5, 6}:
            raise ValueError(
                f"{info_file} sheet {section_id} expected 5 or 6 columns, "
                f"found {info.shape[1]}"
            )

        cell_ids = [str(c) for c in cnt.columns[1:]]
        gene_names = cnt.iloc[:, 0].astype(str).tolist()
        X = sparse.csr_matrix(cnt.iloc[:, 1:].T.to_numpy(dtype=np.float32))

        info = info.copy()
        if info.shape[1] == 5:
            info.columns = [
                "psuedo_barcodes",
                "x",
                "y",
                "original_clusters",
                "Neuron_cluster_ID",
            ]
        else:
            info.columns = [
                "psuedo_barcodes",
                "x",
                "y",
                "cell_types",
                "Neuron_cluster_ID",
                "original_clusters",
            ]
        info["psuedo_barcodes"] = info["psuedo_barcodes"].astype(str)
        info = info.drop_duplicates("psuedo_barcodes").set_index("psuedo_barcodes")

        common = [cid for cid in cell_ids if cid in info.index]
        if len(common) != len(cell_ids):
            missing = len(cell_ids) - len(common)
            raise ValueError(
                f"{section_id}: {missing} count columns are missing from info sheet"
            )
        obs = info.loc[common].copy()
        obs.index.name = None
        obs["original_clusters"] = obs["original_clusters"].astype(str)
        _categorize_small_obs_columns(obs)

        adata = ad.AnnData(
            X=X,
            obs=obs,
            var=pd.DataFrame(index=gene_names),
        )
        adata.obsm["spatial"] = obs[["x", "y"]].to_numpy(dtype=np.float64)
        adata.var_names_make_unique()
        ensure_float64_coords(adata)

        self._inject_metadata(adata, SpatialMetadata(
            platform="benchmarkst_mhypo",
            resolution_um=1.0,
            has_he=False,
            coord_unit="um",
            platform_version="benchmarkst_merfish_xlsx",
            extra={
                "benchmark": "BenchmarkST",
                "section_id": section_id,
                "ground_truth_col": "original_clusters",
                "normalization_state": "preprocessed_float",
                "source_count_path": str(cnt_file),
                "source_info_path": str(info_file),
            },
        ))
        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "benchmarkst_mhypo",
            "default_resolution_um": 1.0,
            "supports_multi_resolution": False,
            "typical_n_genes": 160,
            "typical_n_cells_range": (4700, 6000),
            "has_boundaries": False,
        }

    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        return ensure_float64_coords(adata)


class BenchmarkSTStarMapMPFCLoader(BaseLoader):
    """Loader for BenchmarkST STARmap mouse prefrontal cortex sections."""

    name = "benchmarkst_mpfc"

    def detect_format(self, path: Path) -> bool:
        try:
            root = _resolve_root(
                Path(path),
                (
                    "starmap_mpfc_starmap_cnts.xlsx",
                    "starmap_mpfc_starmap_info.xlsx",
                ),
            )
            return root.exists()
        except Exception:
            return False

    def load(
        self,
        path: Path,
        *,
        section_id: str = "20180417_BZ5_control",
        **kwargs,
    ) -> "ad.AnnData":
        import anndata as ad
        import numpy as np
        import pandas as pd
        from scipy import sparse

        root = _resolve_root(
            Path(path),
            (
                "starmap_mpfc_starmap_cnts.xlsx",
                "starmap_mpfc_starmap_info.xlsx",
            ),
        )
        cnt_file = root / "starmap_mpfc_starmap_cnts.xlsx"
        info_file = root / "starmap_mpfc_starmap_info.xlsx"
        cnt = pd.read_excel(cnt_file, sheet_name=section_id)
        info = pd.read_excel(info_file, sheet_name=section_id)

        if cnt.shape[1] < 2:
            raise ValueError(f"{cnt_file} sheet {section_id} has no cell columns")
        if info.shape[1] != 5:
            raise ValueError(
                f"{info_file} sheet {section_id} expected 5 columns, "
                f"found {info.shape[1]}"
            )

        cell_ids = [str(c) for c in cnt.columns[1:]]
        gene_names = cnt.iloc[:, 0].astype(str).tolist()
        X = sparse.csr_matrix(cnt.iloc[:, 1:].T.to_numpy(dtype=np.float32))

        info = info.copy()
        info.columns = ["psuedo_barcodes", "x", "y", "gt", "original_clusters"]
        info["psuedo_barcodes"] = info["psuedo_barcodes"].astype(str)
        info = info.drop_duplicates("psuedo_barcodes").set_index("psuedo_barcodes")

        common = [cid for cid in cell_ids if cid in info.index]
        if len(common) != len(cell_ids):
            missing = len(cell_ids) - len(common)
            raise ValueError(
                f"{section_id}: {missing} count columns are missing from info sheet"
            )
        obs = info.loc[common].copy()
        obs.index.name = None
        obs["original_clusters"] = obs["original_clusters"].astype(str)
        _categorize_small_obs_columns(obs)

        adata = ad.AnnData(
            X=X,
            obs=obs,
            var=pd.DataFrame(index=gene_names),
        )
        adata.obsm["spatial"] = obs[["x", "y"]].to_numpy(dtype=np.float64)
        adata.var_names_make_unique()
        ensure_float64_coords(adata)

        self._inject_metadata(adata, SpatialMetadata(
            platform="benchmarkst_mpfc",
            resolution_um=1.0,
            has_he=False,
            coord_unit="native",
            platform_version="benchmarkst_starmap_xlsx",
            extra={
                "benchmark": "BenchmarkST",
                "section_id": section_id,
                "ground_truth_col": "original_clusters",
                "normalization_state": "raw_counts",
                "source_count_path": str(cnt_file),
                "source_info_path": str(info_file),
            },
        ))
        return adata

    def platform_info(self) -> dict:
        return {
            "platform": "benchmarkst_mpfc",
            "default_resolution_um": 1.0,
            "supports_multi_resolution": False,
            "typical_n_genes": 160,
            "typical_n_cells_range": (1000, 1200),
            "has_boundaries": False,
        }

    def normalize_coords(self, adata: "ad.AnnData", **kwargs) -> "ad.AnnData":
        return ensure_float64_coords(adata)
