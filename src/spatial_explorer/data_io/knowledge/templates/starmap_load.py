"""STARmap loading template (benchmark h5ad packages).

Platform: STARmap (in situ sequencing, single-cell, targeted panel)
Input: .h5ad file (or a directory holding one), as the benchmark packages ship it
Output: AnnData with obsm['spatial'] float64 in the package's native units
Note: panels are small (~1,000 genes or fewer) — HVG selection keeps everything
Note: ground truth, when present, is one of obs['original_clusters'] / 'label' /
      'ground_truth' / 'gt'

Delegates to spatial_explorer.data_io.loaders.starmap_loader.StarmapLoader so the
template and the pipeline load a STARmap file the same way.
"""
from pathlib import Path


def detect(path: Path) -> bool:
    """Check for a STARmap h5ad (file or directory) by name, as the loader does."""
    from spatial_explorer.data_io.loaders.starmap_loader import StarmapLoader

    return StarmapLoader().detect_format(Path(path))


def load(data_path: Path, subsample_n: int = 0, adata_path: str = None) -> "AnnData":
    """Load a STARmap h5ad and attach the standard spatial_metadata contract."""
    from spatial_explorer.data_io.loaders.starmap_loader import StarmapLoader

    adata = StarmapLoader().load(Path(data_path))
    if subsample_n and adata.n_obs > subsample_n:
        import numpy as np

        keep = np.sort(np.random.default_rng(42).choice(adata.n_obs, size=subsample_n, replace=False))
        adata = adata[keep].copy()
        print(f"  [STARmap] Subsampled to {subsample_n} cells")
    if adata_path:
        adata.write_h5ad(adata_path)
    return adata


def validate(adata) -> list:
    """Validate loaded STARmap adata."""
    issues = []
    if "spatial" not in adata.obsm:
        issues.append("missing obsm['spatial']")
    elif adata.obsm["spatial"].shape[1] < 2:
        issues.append("obsm['spatial'] has fewer than 2 columns")
    if adata.n_obs == 0 or adata.n_vars == 0:
        issues.append(f"empty matrix: {adata.n_obs} cells x {adata.n_vars} genes")
    meta = adata.uns.get("spatial_metadata", {})
    if meta.get("platform") != "starmap":
        issues.append("spatial_metadata['platform'] is not 'starmap'")
    return issues
