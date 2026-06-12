"""Ground-truth filtering helpers.

Rows labeled ``Unlabeled`` are outside the annotated ROI for the Salas Xenium
benchmark and must not affect class counts or ARI/NMI.
"""
from __future__ import annotations

import pandas as pd

from spatial_explorer.ground_truth import (
    compute_ari_nmi,
    compute_pas,
    ground_truth_n_classes,
    valid_gt_mask,
)


def test_valid_gt_mask_filters_unlabeled_and_placeholders():
    s = pd.Series(["A", "Unlabeled", "", None, "nan", " B "])
    mask = valid_gt_mask(s)
    assert mask.tolist() == [True, False, False, False, False, True]


def test_ground_truth_n_classes_excludes_unlabeled():
    s = pd.Series(["L1", "L2", "Unlabeled", "L2", "unknown", None])
    assert ground_truth_n_classes(s) == 2


def test_compute_ari_nmi_reports_labeled_row_count_only():
    gt = pd.Series(["A", "A", "Unlabeled", "B", "B"])
    pred = pd.Series(["x", "x", "y", "z", "z"])
    out = compute_ari_nmi(gt, pred)
    assert out["n_gt_evaluated"] == 4
    assert out["ari"] == 1.0
    assert out["nmi"] == 1.0


def test_compute_pas_flags_majority_different_neighbors():
    coords = [[i, 0] for i in range(12)]
    labels = ["A"] + ["B"] * 10 + ["A"]
    out = compute_pas(labels, coords, k=10)
    assert out["pas_n_evaluated"] == 12
    assert out["pas_n_abnormal"] == 2
    assert out["pas"] == round(2 / 12, 6)
