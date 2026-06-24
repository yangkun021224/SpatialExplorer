"""TDD — red-line: harmonize_predicted_labels must NOT credit distinct bare-generic labels.

_normalize_celltype_label drops generic tokens (cells/neurons/positive/cell type), so "Neurons"
and "Cells" both normalize to '' and were treated as interchangeable -> a genuinely wrong call
credited as correct by peeking at the GT vocabulary (latent GT-leak; integrity audit finding).
Fix: never key/lookup on an empty normalized form -> bare-generic labels stay distinct.
"""
from sklearn.metrics import accuracy_score

from spatial_explorer.core5.cell_type_metrics import harmonize_predicted_labels


def test_bare_generic_labels_not_collapsed():
    y_true = ["Cells", "Cells", "Astrocyte"]
    y_pred = ["Neurons", "Neurons", "Astrocyte"]
    out = harmonize_predicted_labels(y_pred, y_true)
    assert out[0] != "Cells" and out[1] != "Cells"     # distinct types not falsely merged
    assert accuracy_score(y_true, out) < 1.0           # not falsely credited 1.0


def test_legitimate_spelling_variants_still_harmonize():
    out = harmonize_predicted_labels(
        ["Excitatory neurons", "T-cell", "Astrocytes"],
        ["Excitatory neurons", "T cell", "Astrocyte"])
    assert out == ["Excitatory neurons", "T cell", "Astrocyte"]  # non-empty norms still map
