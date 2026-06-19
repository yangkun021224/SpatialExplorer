"""Leakage-control regression: the reported SDD benchmark metric must be the
BLIND (GT-free PAS) selected domain column, never the best-by-ARI column.

Ground truth (ARI/NMI) may be used only to SCORE the blindly chosen column, not
to decide which column to report. compute_sdd_metric_and_figures previously sorted
candidates by ARI and reported the best-by-ARI tool — oracle tool selection that
inflated the blind number whenever PAS-best != ARI-best. This test builds exactly
that divergence and asserts the reported method is the PAS-best one, with the
oracle best-by-ARI surfaced separately and labelled.
"""
from __future__ import annotations

import tempfile

import numpy as np
from anndata import AnnData


def _divergent_adata():
    """GT = 2 vertical halves. 'noisy_domains' = GT + salt-and-pepper flips (HIGH
    ARI but spatially incoherent → HIGH PAS). 'smooth_domains' = 2 HORIZONTAL
    halves (spatially coherent → LOW PAS, but orthogonal to GT → LOW ARI). So
    ARI-best = noisy, PAS-best = smooth: the blind pick must be 'smooth'.
    """
    rng = np.random.default_rng(0)
    n = 12
    xs, ys = np.meshgrid(np.arange(n), np.arange(n))
    xs = xs.ravel().astype(float)
    ys = ys.ravel().astype(float)
    N = xs.size

    a = AnnData(np.zeros((N, 3), dtype=float))
    a.obsm["spatial"] = np.column_stack([xs, ys])

    gt = (xs >= n / 2).astype(int)  # vertical split
    a.obs["gt"] = [str(v) for v in gt]

    noisy = gt.copy()
    flip = rng.random(N) < 0.30
    noisy[flip] = 1 - noisy[flip]
    a.obs["noisy_domains"] = [str(v) for v in noisy]

    smooth = (ys >= n / 2).astype(int)  # horizontal split (orthogonal to gt)
    a.obs["smooth_domains"] = [str(v) for v in smooth]
    return a


def test_reported_sdd_metric_is_blind_pas_not_ari_best():
    from spatial_explorer.agent_runtime.core8_figures import (
        compute_sdd_metric_and_figures,
    )
    from spatial_explorer.ground_truth import compute_pas
    from sklearn.metrics import adjusted_rand_score

    a = _divergent_adata()
    xy = a.obsm["spatial"]
    gt = a.obs["gt"].values

    ari_noisy = adjusted_rand_score(gt, a.obs["noisy_domains"].values)
    ari_smooth = adjusted_rand_score(gt, a.obs["smooth_domains"].values)
    pas_noisy = compute_pas(a.obs["noisy_domains"].values, xy)["pas"]
    pas_smooth = compute_pas(a.obs["smooth_domains"].values, xy)["pas"]

    # Precondition: this fixture genuinely diverges (ARI-best != PAS-best).
    assert ari_noisy > ari_smooth, (ari_noisy, ari_smooth)
    assert pas_smooth < pas_noisy, (pas_smooth, pas_noisy)

    with tempfile.TemporaryDirectory() as out:
        path = f"{out}/adata.h5ad"
        a.write_h5ad(path)
        _figs, recs = compute_sdd_metric_and_figures(
            path, out, gt_col="gt",
            targets={"ARI": (0.5, "ref"), "NMI": (0.5, "ref")},
        )

    assert recs, "expected metric records"
    ari_rec = next(r for r in recs if r["metric"] == "ARI")

    # Reported (blind) method = PAS-best = 'smooth', NOT the ARI-best 'noisy'.
    assert ari_rec["agent_method"] == "smooth", ari_rec
    assert ari_rec["selection_basis"] == "blind_pas", ari_rec
    assert abs(ari_rec["agent_value"] - ari_smooth) < 1e-3, ari_rec

    # Oracle best-by-ARI surfaced separately and labelled = 'noisy'.
    assert ari_rec["oracle_best_method"] == "noisy", ari_rec
    assert abs(ari_rec["oracle_best_value"] - ari_noisy) < 1e-3, ari_rec

    # The two genuinely differ (the bug would have reported the oracle value).
    assert ari_rec["agent_value"] != ari_rec["oracle_best_value"], ari_rec


def test_biology_gated_selection_picks_marker_aligned_column():
    """Verdict B: when a marker panel FITS (genes present + K consistent), the reported SDD
    column is the one most consistent with known biology, labelled 'blind_biology'. Here
    'bio' aligns with horizontal marker bands; 'misaligned' is orthogonal vertical bands."""
    from spatial_explorer.agent_runtime.core8_figures import compute_sdd_metric_and_figures
    from spatial_explorer.agent_runtime.biology_markers import (
        MarkerPanel, compute_marker_agreement,
    )

    n = 12
    xs, ys = np.meshgrid(np.arange(n), np.arange(n))
    xs = xs.ravel().astype(float); ys = ys.ravel().astype(float)
    N = xs.size
    genes = ["GENE_A", "GENE_B", "GENE_C"]
    hband = (ys // (n / 3)).astype(int)          # 3 horizontal bands (0,1,2)
    vband = (xs // (n / 3)).astype(int)          # 3 vertical bands (orthogonal)
    X = np.full((N, 3), 0.1, dtype=float)
    for i in range(3):
        X[hband == i, i] = 5.0                   # gene i marks horizontal band i

    a = AnnData(X)
    a.var_names = genes
    a.obsm["spatial"] = np.column_stack([xs, ys])
    a.obs["gt"] = [str(v) for v in hband]
    a.obs["bio_domains"] = [str(v) for v in hband]          # aligned with markers
    a.obs["misaligned_domains"] = [str(v) for v in vband]   # orthogonal to markers

    panel = MarkerPanel(
        name="test3", markers={"A": ["GENE_A"], "B": ["GENE_B"], "C": ["GENE_C"]},
        expected_k=3, k_tolerance=1,
    )
    # precondition: bio really is the more marker-consistent clustering
    ag_bio = compute_marker_agreement(a.obs["bio_domains"].values, X, genes, panel.markers)["marker_agreement"]
    ag_mis = compute_marker_agreement(a.obs["misaligned_domains"].values, X, genes, panel.markers)["marker_agreement"]
    assert ag_bio > ag_mis, (ag_bio, ag_mis)

    with tempfile.TemporaryDirectory() as out:
        path = f"{out}/adata.h5ad"
        a.write_h5ad(path)
        _figs, recs = compute_sdd_metric_and_figures(path, out, gt_col="gt", marker_panel=panel)

    ari_rec = next(r for r in recs if r["metric"] == "ARI")
    assert ari_rec["selection_basis"] == "blind_biology", ari_rec
    assert ari_rec["agent_method"] == "bio", ari_rec


def test_when_pas_and_ari_agree_blind_equals_oracle():
    """Sanity: when the most-coherent column is also the best-ARI column, the
    blind report and the oracle coincide (no spurious divergence)."""
    from spatial_explorer.agent_runtime.core8_figures import (
        compute_sdd_metric_and_figures,
    )

    rng = np.random.default_rng(1)
    n = 12
    xs, ys = np.meshgrid(np.arange(n), np.arange(n))
    xs = xs.ravel().astype(float); ys = ys.ravel().astype(float)
    N = xs.size
    a = AnnData(np.zeros((N, 3), dtype=float))
    a.obsm["spatial"] = np.column_stack([xs, ys])
    gt = (xs >= n / 2).astype(int)
    a.obs["gt"] = [str(v) for v in gt]
    # good = exact GT (best ARI AND lowest PAS); bad = noisy (worse both)
    a.obs["good_domains"] = [str(v) for v in gt]
    bad = gt.copy(); bad[rng.random(N) < 0.35] ^= 1
    a.obs["bad_domains"] = [str(v) for v in bad]

    with tempfile.TemporaryDirectory() as out:
        path = f"{out}/adata.h5ad"
        a.write_h5ad(path)
        _figs, recs = compute_sdd_metric_and_figures(path, out, gt_col="gt")

    ari_rec = next(r for r in recs if r["metric"] == "ARI")
    assert ari_rec["agent_method"] == "good", ari_rec
    assert ari_rec["agent_value"] == ari_rec["oracle_best_value"], ari_rec
