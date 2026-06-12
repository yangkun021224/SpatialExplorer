"""SDMBench registry and direct-H5AD loading checks."""
from __future__ import annotations

import importlib.util
import os
import sys
from pathlib import Path

import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))
sys.path.insert(0, str(REPO_ROOT / "baselines" / "runners"))


def _ensure_env() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("MPLBACKEND", "Agg")


def _load_registry_module():
    registry_path = REPO_ROOT / "src" / "spatial_explorer" / "sdmbench_registry.py"
    spec = importlib.util.spec_from_file_location("_sdmbench_registry_test", registry_path)
    if spec is None or spec.loader is None:
        raise ImportError(f"could not load registry from {registry_path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _require_path(path: Path) -> None:
    if not path.exists():
        pytest.skip(f"Missing local SDMBench asset: {path}")


def test_sdmbench_registry_paths_are_current():
    module = _load_registry_module()
    datasets = module.build_sdmbench_datasets()

    assert len(datasets) == 34
    for key, spec in datasets.items():
        assert spec["benchmark"] == "SDMBench"
        assert spec["ground_truth_col"]
        path = REPO_ROOT / str(spec["h5ad_path"])
        _require_path(path)

    direct_h5ad_keys = {
        "sdmbench_22_slice_1",
        "sdmbench_23_slice_2",
        "sdmbench_24_slice_3",
        "sdmbench_25_merfish_0_04",
        "sdmbench_26_merfish_0_09",
        "sdmbench_27_merfish_0_14",
        "sdmbench_28_merfish_0_19",
        "sdmbench_29_merfish_0_24",
        "sdmbench_30_osmfish",
    }
    for key in direct_h5ad_keys:
        assert datasets[key]["loader_kind"] == "h5ad_direct"


@pytest.mark.parametrize(
    "dataset_key,expected_platform",
    [
        ("sdmbench_22_slice_1", "slide_seq"),
        ("sdmbench_25_merfish_0_04", "merfish"),
        ("sdmbench_30_osmfish", "merfish"),
    ],
)
def test_sdmbench_h5ad_direct_loader_smoke(dataset_key, expected_platform):
    _ensure_env()

    from _dataset_loader import get_dataset_spec, load_dataset

    spec = get_dataset_spec(dataset_key)
    _require_path(REPO_ROOT / str(spec["h5ad_path"]))
    assert spec["loader_kind"] == "h5ad_direct"

    adata, gt_col, platform = load_dataset(dataset_key)

    assert gt_col == "Region"
    assert platform == expected_platform
    assert "spatial" in adata.obsm
    assert gt_col in adata.obs.columns
    assert adata.obs[gt_col].notna().mean() >= 0.95
