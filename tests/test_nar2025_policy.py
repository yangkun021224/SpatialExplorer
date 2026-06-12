"""NAR2025 audit policy checks."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pandas as pd


REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "scripts"))


def _load_policy_module():
    policy_path = REPO_ROOT / "src" / "spatial_explorer" / "nar2025_policy.py"
    spec = importlib.util.spec_from_file_location("_nar2025_policy_test", policy_path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_nar2025_policy_map_covers_real_dataset_rows():
    module = _load_policy_module()
    policy = module.nar2025_policy_map()

    assert len(module.NAR2025_DATASET_ORDER) == 30
    assert set(policy) == set(module.NAR2025_DATASET_ORDER)
    assert module.NAR2025_BLOCKED_SOURCE_ROWS == {"151670", "151672"}
    assert all(spec["gt_source_kind"] != "missing_gt_policy" for spec in policy.values())


def test_nar2025_policy_selects_verified_gt_columns():
    policy = _load_policy_module().nar2025_policy_map()

    assert policy["10X_BC"]["gt_col"] == "fine_annot_type"
    assert policy["10X_MB"]["gt_col"] == "cluster"
    assert policy["ST_PDAC_A"]["gt_col"] == "Ground Truth"
    assert policy["SeqFish_embro_2"]["gt_col"] == "celltype_mapped_refined"
    assert policy["Stereo_AB"]["gt_col"] == "Annotation"

    assert policy["STARmap_MVC"]["gt_col"] == "ground_truth"
    assert "label" in policy["STARmap_MVC"]["note"]


def test_nar2025_dlpfc_policy_keeps_blocked_and_class_count_hints():
    policy = _load_policy_module().nar2025_policy_map()

    assert policy["151669"]["gt_col"] == "layer_guess"
    assert policy["151669"]["registry_status"] == "auxiliary_ready_for_registry"
    assert "observed class count is 5" in policy["151669"]["note"]

    assert policy["151670"]["registry_status"] == "blocked_source_or_matrix"
    assert policy["151672"]["recommended_wave"] == "blocked"

    assert policy["151673"]["registry_status"] == "auxiliary_ready_for_registry"
    assert "observed class count is 7" in policy["151673"]["note"]


def test_registry_audit_uses_nar2025_policy_before_generic_gt_guess():
    import build_four_benchmark_registry_draft as audit

    policy = audit.load_nar2025_policy_map()
    row = pd.Series(
        {
            "benchmark": "NAR2025",
            "dataset_raw": "STARmap_MVC",
            "likely_gt_columns": "ground_truth;label",
        }
    )

    assert audit.ground_truth_guess(row, policy) == ("ground_truth", "h5ad.obs")


def test_registry_audit_uses_nar2025_policy_for_blocked_rows():
    import build_four_benchmark_registry_draft as audit

    policy = audit.load_nar2025_policy_map()
    row = pd.Series(
        {
            "benchmark": "NAR2025",
            "dataset_raw": "151670",
            "dataset_key": "151670",
            "locator_status": "",
            "task_family": "single_slice_ari_auxiliary",
            "formal_use": "auxiliary_pending",
            "current_data_path_exists": True,
            "primary_matrix_exists": False,
            "adapter_family": "visium_10x_h5_spatial_dir_missing_count",
        }
    )

    status, action, reason = audit.status_and_action(
        row,
        probe_status="",
        registered=False,
        workbook_exists=True,
        nar2025_policy=policy,
    )

    assert status == "blocked_source_or_matrix"
    assert action == "replace_or_exclude_source"
    assert "DLPFC policy uses metadata layer_guess" in reason
    assert audit.recommended_wave(row, status, policy) == "blocked"
