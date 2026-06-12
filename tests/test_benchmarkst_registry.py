"""BenchmarkST registry and loader integration checks."""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT / "src"))


def _ensure_env() -> None:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    os.environ.setdefault("MPLBACKEND", "Agg")


def _require_path(path: Path) -> None:
    if not path.exists():
        pytest.skip(f"Missing local BenchmarkST asset: {path}")


def test_benchmarkst_registry_structure():
    from spatial_explorer.benchmarkst_registry import build_benchmarkst_datasets

    datasets = build_benchmarkst_datasets()

    assert len(datasets) == 17
    assert set(datasets) == {
        "benchmarkst_her2bta1",
        "benchmarkst_her2btb1",
        "benchmarkst_her2btc1",
        "benchmarkst_her2btd1",
        "benchmarkst_her2bte1",
        "benchmarkst_her2btf1",
        "benchmarkst_her2btg2",
        "benchmarkst_her2bth1",
        "benchmarkst_mhypo_0_04",
        "benchmarkst_mhypo_0_09",
        "benchmarkst_mhypo_0_14",
        "benchmarkst_mhypo_0_19",
        "benchmarkst_mhypo_0_24",
        "benchmarkst_mpfc1",
        "benchmarkst_mpfc2",
        "benchmarkst_mpfc3",
        "benchmarkst_mvc",
    }

    for key, spec in datasets.items():
        assert spec["benchmark"] == "BenchmarkST"
        for field in (
            "dataset_raw",
            "dataset_group",
            "platform",
            "data_path",
            "tissue_type",
            "tissue_context",
            "paper_summary",
            "ground_truth_col",
            "native_obs_cols",
            "loader_kwargs",
            "current_data_path",
            "source_archive_path",
        ):
            assert field in spec, f"{key} missing {field}"

    assert datasets["benchmarkst_mvc"]["platform"] == "starmap"
    assert datasets["benchmarkst_mvc"]["ground_truth_col"] == "label"
    assert datasets["benchmarkst_mpfc1"]["platform"] == "benchmarkst_mpfc"
    assert datasets["benchmarkst_her2bta1"]["platform"] == "benchmarkst_her2st"
    assert datasets["benchmarkst_mhypo_0_04"]["platform"] == "benchmarkst_mhypo"


def test_run_agent_registers_benchmarkst_datasets():
    import run_agent
    from spatial_explorer.benchmarkst_registry import build_benchmarkst_datasets

    datasets = build_benchmarkst_datasets()
    assert set(datasets).issubset(set(run_agent.DATASETS))

    for key, spec in datasets.items():
        assert run_agent.DATASETS[key]["platform"] == spec["platform"]
        assert run_agent._DATASET_PLATFORM[key] == spec["platform"]


@pytest.mark.parametrize(
    "dataset_key",
    [
        "benchmarkst_her2bta1",
        "benchmarkst_her2btg2",
        "benchmarkst_mhypo_0_04",
        "benchmarkst_mpfc1",
        "benchmarkst_mvc",
    ],
)
def test_benchmarkst_loader_smoke(dataset_key):
    _ensure_env()

    from spatial_explorer.benchmarkst_registry import build_benchmarkst_datasets
    from spatial_explorer.data_io import load_dataset

    spec = build_benchmarkst_datasets()[dataset_key]
    data_path = Path(spec["data_path"])
    _require_path(data_path)

    adata = load_dataset(
        data_path,
        platform=spec["platform"],
        **dict(spec.get("loader_kwargs", {}) or {}),
    )

    gt_col = spec["ground_truth_col"]
    assert gt_col in adata.obs.columns
    assert "spatial" in adata.obsm
    assert adata.obsm["spatial"].shape[0] == adata.n_obs
    assert adata.uns["spatial_metadata"]["platform"] == spec["platform"]
    assert adata.obs[gt_col].notna().mean() >= 0.95
    extra = adata.uns["spatial_metadata"].get("extra", {})
    if dataset_key == "benchmarkst_her2btg2":
        assert adata.uns["spatial_metadata"]["has_he"] is True
        assert Path(extra["source_image_path"]).exists()
    if dataset_key == "benchmarkst_mvc":
        assert extra.get("ground_truth_col") == "label"
        assert extra.get("normalization_state") == "raw_counts"
    if spec["platform"] in {"benchmarkst_her2st", "benchmarkst_mhypo", "benchmarkst_mpfc"}:
        assert extra.get("normalization_state")
