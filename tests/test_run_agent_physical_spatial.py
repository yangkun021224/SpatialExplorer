"""Regression tests for _prefer_physical_spatial.

Standard spatial-domain methods (GraphST/STAGATE/BANKSY) build their neighbour
graph from PHYSICAL coordinates — the same thing every leaderboard (BenchmarkST
uses sc.read_visium) feeds them. Some prepared h5ads (iSTBench DLPFC) store
array/grid indices in obsm['spatial'] while keeping pixel coords in obs; passing
array indices to the graph silently handicaps every spatial function. The helper
detects the array-grid case and swaps to physical coords — blind, general, and a
no-op for data that already carries physical coordinates.
"""
from __future__ import annotations

import numpy as np
from anndata import AnnData


def _adata(spatial, obs=None):
    a = AnnData(np.zeros((len(spatial), 3), dtype=float))
    a.obsm["spatial"] = np.asarray(spatial, dtype=float)
    if obs:
        for k, v in obs.items():
            a.obs[k] = list(v)
    return a


def test_array_grid_spatial_swapped_to_physical_pixel_coords():
    import run_agent

    # obsm['spatial'] is an integer grid (~0..127); pixel coords live in obs.
    grid = [[0, 0], [1, 0], [0, 1], [127, 63]]
    imagerow = [112.9, 120.1, 113.5, 484.9]
    imagecol = [113.0, 200.2, 250.4, 300.7]
    a = _adata(grid, {"imagerow": imagerow, "imagecol": imagecol})

    run_agent._prefer_physical_spatial(a)

    # spatial is now the physical pixel coords; original kept for provenance.
    assert "spatial_array" in a.obsm
    assert np.allclose(a.obsm["spatial"][:, 0], imagerow)
    assert np.allclose(a.obsm["spatial"][:, 1], imagecol)
    assert np.array_equal(a.obsm["spatial_array"], np.asarray(grid, dtype=float))


def test_physical_float_spatial_is_left_untouched():
    import run_agent

    # Already physical (float, large range) — must be a no-op even if pixel
    # columns exist in obs.
    phys = [[112.5, 300.1], [150.2, 420.9], [200.0, 310.3], [180.7, 290.2]]
    a = _adata(phys, {"imagerow": [1, 2, 3, 4], "imagecol": [1, 2, 3, 4]})
    before = a.obsm["spatial"].copy()

    run_agent._prefer_physical_spatial(a)

    assert np.array_equal(before, a.obsm["spatial"])
    assert "spatial_array" not in a.obsm


def test_array_grid_without_pixel_columns_is_noop():
    import run_agent

    # Integer grid but no physical columns available — nothing better to swap to.
    grid = [[1, 2], [3, 4], [5, 6], [7, 8]]
    a = _adata(grid)
    before = a.obsm["spatial"].copy()

    run_agent._prefer_physical_spatial(a)

    assert np.array_equal(before, a.obsm["spatial"])
    assert "spatial_array" not in a.obsm


def test_candidate_with_smaller_range_than_grid_is_rejected():
    import run_agent

    # Defensive: a "pixel" column that is actually a smaller scale than the grid
    # must NOT be selected (avoids degrading good coords).
    grid = [[10, 20], [30, 40], [50, 60], [70, 80]]
    a = _adata(grid, {"imagerow": [0.1, 0.2, 0.3, 0.4], "imagecol": [0.1, 0.2, 0.3, 0.4]})
    before = a.obsm["spatial"].copy()

    run_agent._prefer_physical_spatial(a)

    assert np.array_equal(before, a.obsm["spatial"])
    assert "spatial_array" not in a.obsm


def test_missing_spatial_is_safe():
    import run_agent

    a = AnnData(np.zeros((3, 3), dtype=float))
    run_agent._prefer_physical_spatial(a)  # must not raise
    assert "spatial" not in a.obsm
