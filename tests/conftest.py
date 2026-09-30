"""
Shared test fixtures for SpatialExplorer.

- .env.local loading from project root
- sys.path configuration for src/ and vendored/ imports
- Matplotlib headless backend for CI/testing
- Session-scoped visium dataset cache
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")  # headless backend — no GUI windows during tests

import pytest

# Project root = parent of tests/
_project_root = Path(__file__).resolve().parent.parent

# Add project root, src/, and vendored/ to Python path. Several tests import
# local modules from scripts/; keep the repository root ahead of site packages.
_root_dir = str(_project_root)
_src_dir = str(_project_root / "src")
_vendored_dir = str(_project_root / "vendored")
for _p in [_root_dir, _src_dir, _vendored_dir]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

from spatial_explorer._compat import configure_dask_dataframe_backend

configure_dask_dataframe_backend()

# Load .env.local
from dotenv import load_dotenv

env_file = _project_root / ".env.local"
if env_file.exists():
    load_dotenv(env_file, override=True)
else:
    import warnings
    warnings.warn(
        f".env.local not found at {env_file}. "
        "API-dependent tests will be skipped."
    )


@pytest.fixture(scope="session")
def _visium_cache():
    """Session-scoped: download visium dataset once and cache."""
    import squidpy as sq
    try:
        return sq.datasets.visium_hne_adata()
    except Exception:
        import scanpy as sc
        import warnings
        warnings.warn("squidpy visium_hne_adata download failed, using scanpy visium_sge fallback")
        adata = sc.datasets.visium_sge(sample_id="V1_Human_Lymph_Node")
        adata.var_names_make_unique()
        sc.pp.filter_genes(adata, min_cells=10)
        sc.pp.normalize_total(adata, target_sum=1e4)
        sc.pp.log1p(adata)
        sc.pp.highly_variable_genes(adata, n_top_genes=2000)
        sc.pp.pca(adata, n_comps=15)
        sc.pp.neighbors(adata)
        sc.tl.leiden(adata, key_added="cluster", resolution=0.5)
        return adata


@pytest.fixture
def visium_adata(_visium_cache):
    """Function-scoped: each test gets an independent adata copy."""
    return _visium_cache.copy()


@pytest.fixture(autouse=True)
def _close_plots():
    """Close all matplotlib figures after each test."""
    yield
    import matplotlib.pyplot as plt
    plt.close("all")


@pytest.fixture(autouse=True)
def _sdd_plan_off_unless_a_test_sets_it(monkeypatch):
    """The bundled O3c SDD plan narrows a Visium step to its trained tools. Tests of the pool derivation describe
    the unplanned behaviour, so the plan is off unless the environment or a test sets
    SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN itself (tests/trace_st/test_deploy_pool_20260925.py does)."""
    import os
    if "SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN" not in os.environ:
        monkeypatch.setenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", "off")


@pytest.fixture(autouse=True)
def _deconv_plan_off_unless_a_test_sets_it(monkeypatch):
    """The bundled O1 L2 plan (RCTD + SpatialDWLS, adopted 2026-09-25) turns an unpinned deconvolution step into an
    ensemble. Tests of the single-tool path describe the unplanned behaviour, so the plan is off unless the
    environment or a test sets SPATIAL_EXPLORER_DECONV_ENSEMBLE_PLAN itself (tests/test_deconvolution_ensemble.py does)."""
    import os
    if "SPATIAL_EXPLORER_DECONV_ENSEMBLE_PLAN" not in os.environ:
        monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_ENSEMBLE_PLAN", "off")


@pytest.fixture(autouse=True)
def _image_strict_off_and_not_halted(monkeypatch):
    """.env.local turns on SE_IMAGE_STRICT for the live gateway (2026-09-29); the image tests describe the paths they
    select, so strict is off unless a test sets it (tests/test_image_bridge_strict.py does). A failure in the
    strict path stops every later image request in the process, so each test also starts and ends un-halted."""
    from spatial_explorer.bridges import image_bridge
    monkeypatch.delenv("SE_IMAGE_STRICT", raising=False)
    image_bridge.reset_halt()
    yield
    image_bridge.reset_halt()
