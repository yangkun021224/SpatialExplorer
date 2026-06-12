"""Ground-truth policy for NAR2025 auxiliary benchmark rows.

This module is intentionally dependency-free so audit scripts can load it by
file path without importing the full spatial_explorer package.
"""
from __future__ import annotations


NAR2025_DLPFC_SLICES = (
    "151507",
    "151508",
    "151509",
    "151510",
    "151669",
    "151670",
    "151671",
    "151672",
    "151673",
    "151674",
    "151675",
    "151676",
)

NAR2025_DLPFC_5_CLASS = {"151669", "151670", "151671", "151672"}
NAR2025_BLOCKED_SOURCE_ROWS = {"151670", "151672"}

NAR2025_DATASET_ORDER = (
    "10X_BC",
    "10X_MB",
    *NAR2025_DLPFC_SLICES,
    "STARmap_AD",
    "STARmap_BZ5",
    "STARmap_MPC",
    "STARmap_MVC",
    "ST_Hip_1",
    "ST_Hip_2",
    "ST_PDAC_A",
    "SeqFish_embro_1",
    "SeqFish_embro_2",
    "SeqFish_plus_cortex",
    "Slide-seqV2_MKD",
    "Slide-seqV2_MKN",
    "Slide-seqV2_embryo",
    "Stereo_AB",
    "Stereo_DPI",
    "Stereo_MB",
)


def nar2025_policy_spec(dataset_raw: str) -> dict[str, str]:
    """Return the selected GT policy for one NAR2025 real-data row."""
    if dataset_raw == "10X_BC":
        return {
            "gt_col": "fine_annot_type",
            "gt_source_kind": "metadata.tsv",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": "Official code uses fine_annot_type, not 4-class annot_type.",
        }
    if dataset_raw == "10X_MB":
        return {
            "gt_col": "cluster",
            "gt_source_kind": "h5ad.obs",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": "Mouse brain h5ad stores the benchmark label in obs['cluster'].",
        }
    if dataset_raw in NAR2025_DLPFC_SLICES:
        blocked = dataset_raw in NAR2025_BLOCKED_SOURCE_ROWS
        n_hint = "5" if dataset_raw in NAR2025_DLPFC_5_CLASS else "7"
        return {
            "gt_col": "layer_guess",
            "gt_source_kind": "metadata.tsv",
            "registry_status": (
                "blocked_source_or_matrix"
                if blocked
                else "auxiliary_ready_for_registry"
            ),
            "recommended_wave": (
                "blocked" if blocked else "W3_nar2025_dlpfc_auxiliary"
            ),
            "note": (
                f"DLPFC policy uses metadata layer_guess; observed class count is {n_hint}. "
                "Some official scripts hard-code 7, but method-specific scripts use 5 "
                "for 151669-151672."
            ),
        }
    if dataset_raw in {"STARmap_AD", "STARmap_BZ5", "STARmap_MPC", "STARmap_MVC"}:
        note = "STARmap NAR policy uses obs['ground_truth']."
        if dataset_raw == "STARmap_MVC":
            note += " obs['label'] is a 7-class alternate annotation and is not the NAR policy."
        return {
            "gt_col": "ground_truth",
            "gt_source_kind": "h5ad.obs",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": note,
        }
    if dataset_raw in {"ST_Hip_1", "ST_Hip_2"}:
        return {
            "gt_col": "ground_truth",
            "gt_source_kind": "h5ad.obs",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": "Hippocampus h5ad contains obs['ground_truth']; obs['cluster'] is not selected.",
        }
    if dataset_raw == "ST_PDAC_A":
        return {
            "gt_col": "Ground Truth",
            "gt_source_kind": "h5ad.obs",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": "PDAC h5ad uses the space-containing column name 'Ground Truth'.",
        }
    if dataset_raw == "SeqFish_embro_2":
        return {
            "gt_col": "celltype_mapped_refined",
            "gt_source_kind": "h5ad.obs",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": "SeqFish embryo 2 follows the official SeqFish celltype_mapped_refined policy.",
        }
    if dataset_raw in {"SeqFish_embro_1", "SeqFish_plus_cortex"}:
        return {
            "gt_col": "ground_truth",
            "gt_source_kind": "h5ad.obs",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": "Selected GT is obs['ground_truth'].",
        }
    if dataset_raw in {
        "Slide-seqV2_MKD",
        "Slide-seqV2_MKN",
        "Slide-seqV2_embryo",
    }:
        return {
            "gt_col": "ground_truth",
            "gt_source_kind": "h5ad.obs",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": "Slide-seqV2 h5ads include obs['ground_truth']; cell_type is auxiliary.",
        }
    if dataset_raw == "Stereo_AB":
        return {
            "gt_col": "Annotation",
            "gt_source_kind": "h5ad.obs",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": "Stereo_AB uses obs['Annotation'].",
        }
    if dataset_raw in {"Stereo_DPI", "Stereo_MB"}:
        return {
            "gt_col": "ground_truth",
            "gt_source_kind": "h5ad.obs",
            "registry_status": "auxiliary_ready_for_registry",
            "recommended_wave": "W4_nar2025_auxiliary",
            "note": "Selected GT is obs['ground_truth'].",
        }
    return {
        "gt_col": "",
        "gt_source_kind": "missing_gt_policy",
        "registry_status": "auxiliary_needs_gt_policy",
        "recommended_wave": "W4_nar2025_auxiliary",
        "note": "No explicit NAR2025 GT policy is defined for this row.",
    }


def nar2025_policy_map() -> dict[str, dict[str, str]]:
    """Return all currently expected NAR2025 real-data policies."""
    return {name: nar2025_policy_spec(name) for name in NAR2025_DATASET_ORDER}
