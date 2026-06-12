"""Programmatic registry for MENDER validation datasets.

The registry is intentionally lightweight so it can be imported by both the
main agent and isolated baseline runner environments without pulling in LLM or
GUI dependencies.
"""

from __future__ import annotations


MENDER_MERFISH_31_KEY = "mender_merfish_frontal_cortex_31"


def build_mender_validation_datasets() -> dict[str, dict[str, object]]:
    """Return dataset specs for MENDER paper validation assets."""
    return {
        MENDER_MERFISH_31_KEY: {
            "platform": "merfish",
            "technology": "MERFISH",
            "loader_kind": "mender_sodb_merfish_31",
            "data_path": "data/raw_external/mender/merfish_frontal_cortex_31",
            "cache_h5ad_path": (
                "data/raw_external/mender/merfish_frontal_cortex_31/"
                "MENDER_MERFISH_frontal_cortex_31_combined.h5ad"
            ),
            "ground_truth_col": "tissue",
            "cell_state_col": "clust_annot",
            "batch_col": "slice_id",
            "native_obs_cols": [
                "tissue",
                "clust_annot",
                "cell_type_annot",
                "cell_type",
                "age",
                "slice",
                "slice_id",
                "source_experiment",
                "donor_id",
                "fov",
                "center_x",
                "center_y",
                "min_x",
                "max_x",
                "min_y",
                "max_y",
            ],
            "tissue_type": "brain",
            "tissue_context": (
                "MENDER Nat Commun 2024 MERFISH mouse frontal cortex aging "
                "validation set, 31 SODB Allen2022Molecular_aging experiments"
            ),
            "paper_summary": (
                "MENDER Nature Communications 2024 multi-slice benchmark. "
                "MERFISH mouse frontal cortex aging data contain 31 slices, "
                "378,918 cells and 374 genes. The paper evaluates spatial "
                "domain predictions using tissue annotations as GT, with NMI "
                "for accuracy and PAS for spatial continuity."
            ),
        },
    }
