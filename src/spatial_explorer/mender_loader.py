"""Loaders for MENDER validation datasets.

This module is standalone by design: baseline runner environments load it by
file path, so keep imports local and avoid importing the broader package.
"""

from __future__ import annotations

from pathlib import Path
from typing import Iterable


EXPECTED_MENDER_MERFISH_EXPERIMENTS: tuple[str, ...] = (
    "MsBrainAgingSpatialDonor_10_0",
    "MsBrainAgingSpatialDonor_10_1",
    "MsBrainAgingSpatialDonor_10_2",
    "MsBrainAgingSpatialDonor_11_0",
    "MsBrainAgingSpatialDonor_11_1",
    "MsBrainAgingSpatialDonor_11_2",
    "MsBrainAgingSpatialDonor_12_0",
    "MsBrainAgingSpatialDonor_12_1",
    "MsBrainAgingSpatialDonor_1_0",
    "MsBrainAgingSpatialDonor_2_0",
    "MsBrainAgingSpatialDonor_2_1",
    "MsBrainAgingSpatialDonor_3_0",
    "MsBrainAgingSpatialDonor_3_1",
    "MsBrainAgingSpatialDonor_4_0",
    "MsBrainAgingSpatialDonor_4_1",
    "MsBrainAgingSpatialDonor_4_2",
    "MsBrainAgingSpatialDonor_5_0",
    "MsBrainAgingSpatialDonor_5_1",
    "MsBrainAgingSpatialDonor_5_2",
    "MsBrainAgingSpatialDonor_6_0",
    "MsBrainAgingSpatialDonor_6_1",
    "MsBrainAgingSpatialDonor_6_2",
    "MsBrainAgingSpatialDonor_7_0",
    "MsBrainAgingSpatialDonor_7_1",
    "MsBrainAgingSpatialDonor_7_2",
    "MsBrainAgingSpatialDonor_8_0",
    "MsBrainAgingSpatialDonor_8_1",
    "MsBrainAgingSpatialDonor_8_2",
    "MsBrainAgingSpatialDonor_9_0",
    "MsBrainAgingSpatialDonor_9_1",
    "MsBrainAgingSpatialDonor_9_2",
)


def _cache_is_current(cache_path: Path, source_files: Iterable[Path]) -> bool:
    if not cache_path.exists():
        return False
    cache_mtime = cache_path.stat().st_mtime
    return all(path.exists() and path.stat().st_mtime <= cache_mtime for path in source_files)


def _sanitize_obs(adata) -> None:
    import pandas as pd

    categorical_cols = {
        "tissue",
        "clust_annot",
        "cell_type_annot",
        "cell_type",
        "age",
        "slice",
        "slice_id",
        "source_experiment",
        "donor_id",
    }
    for col in list(adata.obs.columns):
        series = adata.obs[col]
        if col in categorical_cols:
            adata.obs[col] = pd.Categorical(series.astype(str))
        elif series.dtype == object:
            text = series.astype(str)
            if text.nunique(dropna=False) <= max(128, int(0.1 * len(text))):
                adata.obs[col] = pd.Categorical(text)
            else:
                adata.obs[col] = text


def load_mender_sodb_merfish_31(
    source_dir: str | Path,
    cache_path: str | Path | None = None,
    *,
    use_cache: bool = True,
    write_cache: bool = True,
):
    """Load the MENDER 31-experiment MERFISH validation set.

    The official SODB asset is distributed as one h5ad per experiment. This
    loader validates the expected 31-file identity, concatenates the files, and
    stores a combined cache for repeated agent/baseline runs.
    """
    import anndata as ad
    import scanpy as sc

    source_dir = Path(source_dir)
    if cache_path is not None:
        cache_path = Path(cache_path)

    expected_files = [
        source_dir / f"{experiment}.h5ad"
        for experiment in EXPECTED_MENDER_MERFISH_EXPERIMENTS
    ]
    missing = [str(path) for path in expected_files if not path.exists()]
    if missing:
        raise FileNotFoundError(
            "MENDER SODB MERFISH 31-slice files are incomplete; "
            f"missing {len(missing)} file(s): {missing[:5]}"
        )

    if (
        use_cache
        and cache_path is not None
        and _cache_is_current(cache_path, expected_files)
    ):
        adata = sc.read_h5ad(str(cache_path))
        adata.var_names_make_unique()
        return adata

    adatas = []
    for experiment, path in zip(EXPECTED_MENDER_MERFISH_EXPERIMENTS, expected_files):
        cur = sc.read_h5ad(str(path))
        cur.var_names_make_unique()
        cur.obs["source_experiment"] = experiment
        if "slice_id" not in cur.obs.columns:
            cur.obs["slice_id"] = experiment
        cur.obs_names = [f"{experiment}:{obs}" for obs in cur.obs_names.astype(str)]
        cur.obs_names_make_unique()
        adatas.append(cur)

    adata = ad.concat(
        adatas,
        join="inner",
        merge="same",
        uns_merge="same",
        label=None,
        index_unique=None,
    )
    adata.var_names_make_unique()
    _sanitize_obs(adata)
    adata.uns["mender_validation"] = {
        "dataset": "Allen2022Molecular_aging",
        "n_expected_experiments": len(EXPECTED_MENDER_MERFISH_EXPERIMENTS),
        "source_dir": str(source_dir),
        "ground_truth_col": "tissue",
        "cell_state_col": "clust_annot",
        "batch_col": "slice_id",
        "primary_metrics": ["NMI", "PAS"],
    }

    if write_cache and cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        adata.write_h5ad(str(cache_path))

    return adata
