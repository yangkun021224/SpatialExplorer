"""iSTBench registry and metric contract checks."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest


REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))


def _load_registry_module():
    path = REPO_ROOT / "src" / "spatial_explorer" / "istbench_registry.py"
    spec = importlib.util.spec_from_file_location("_istbench_registry_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_metrics_module():
    path = REPO_ROOT / "src" / "spatial_explorer" / "istbench_metrics.py"
    spec = importlib.util.spec_from_file_location("_istbench_metrics_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _load_baseline_dataset_loader_module():
    path = REPO_ROOT / "baselines" / "runners" / "_dataset_loader.py"
    spec = importlib.util.spec_from_file_location("_baseline_dataset_loader_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _require_path(path: Path) -> None:
    if not path.exists():
        pytest.skip(f"Missing local iSTBench asset: {path}")


def test_istbench_registry_has_18_multislice_rows_plus_tnbc():
    module = _load_registry_module()
    datasets = module.build_istbench_datasets()

    assert len(datasets) == 19
    assert sum(1 for spec in datasets.values() if spec["role"] == "slice_representation_only") == 1
    assert datasets["istbench_dlpfc_sample1"]["ground_truth_col"] == "original_domain"
    assert datasets["istbench_dlpfc_sample1"]["slice_col"] == "slices"
    assert datasets["istbench_tnbc"]["task_family"] == "slice_representation"
    assert datasets["istbench_tnbc"]["n_slices"] == 40
    assert all("tissue_type" in spec for spec in datasets.values())
    assert datasets["istbench_starmap"]["tissue_type"] == "brain"
    assert datasets["istbench_tnbc"]["tissue_type"] == "breast"


def test_run_agent_tissue_type_resolution_has_safe_fallback():
    import run_agent

    assert run_agent._resolve_tissue_type({"tissue_type": " brain "}) == "brain"
    assert (
        run_agent._resolve_tissue_type({"tissue_context": "iSTBench missing-type context"})
        == "iSTBench missing-type context"
    )
    assert run_agent._resolve_tissue_type({}) == "unknown"


def test_istbench_loader_reads_combined_h5ad():
    module = _load_registry_module()
    spec = module.get_istbench_spec("STARMap")
    path = Path(str(spec["combined_h5ad_path"]))
    _require_path(path)

    adata = module.load_istbench_dataset("STARMap")

    assert adata.n_obs == spec["n_obs"]
    assert adata.n_vars == spec["n_vars"]
    assert spec["ground_truth_col"] in adata.obs.columns
    assert spec["slice_col"] in adata.obs.columns
    assert spec["spatial_key"] in adata.obsm
    assert adata.uns["spatial_metadata"]["platform"] == "starmap"
    assert adata.uns["spatial_metadata"]["n_slices"] == spec["n_slices"]


def test_run_agent_runtime_loads_istbench_starmap():
    import run_agent

    spec = run_agent.DATASETS["istbench_starmap"]
    _require_path(Path(str(spec["combined_h5ad_path"])))

    h5ad_path, summary, adata, gt_col = run_agent._load_data(
        "istbench_starmap",
        clean_obs=True,
    )

    assert Path(h5ad_path).exists()
    assert gt_col == "original_domain"
    assert adata.n_obs == spec["n_obs"]
    assert adata.n_vars == spec["n_vars"]
    assert "original_domain" in adata.obs.columns
    assert "slices" in adata.obs.columns
    assert "Spatial coords: obsm['spatial']" in summary
    assert adata.uns["spatial_metadata"]["benchmark"] == "iSTBench"


def test_baseline_dataset_loader_loads_istbench_starmap():
    loader = _load_baseline_dataset_loader_module()
    spec = loader.get_dataset_spec("istbench_starmap")
    _require_path(Path(str(spec["combined_h5ad_path"])))

    adata, gt_col, platform = loader.load_dataset("istbench_starmap")

    assert gt_col == "original_domain"
    assert platform == "starmap"
    assert adata.n_obs == spec["n_obs"]
    assert adata.obs["slices"].astype(str).nunique() == spec["n_slices"]
    assert adata.uns["spatial_metadata"]["slice_col"] == "slices"


def test_run_agent_pas_uses_istbench_slices_column():
    import anndata as ad
    import run_agent

    adata = ad.AnnData(X=np.zeros((6, 2), dtype=np.float32))
    adata.obs["pred"] = pd.Categorical(["A", "A", "A", "B", "B", "B"])
    adata.obs["slices"] = pd.Categorical(["1", "1", "1", "2", "2", "2"])
    adata.obsm["spatial"] = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [2.0, 0.0],
            [10.0, 0.0],
            [11.0, 0.0],
            [12.0, 0.0],
        ],
        dtype=np.float32,
    )

    out = run_agent._compute_pas_for_prediction(adata, "pred")
    assert out["pas_batch_col"] == "slices"
    assert out["pas_n_slices"] == 2
    assert out["pas_macro_by_slice"] is not None


def test_run_agent_accuracy_uses_istbench_metric_layer(tmp_path):
    import anndata as ad
    import run_agent

    obs = pd.DataFrame(
        {
            "original_domain": pd.Categorical(["A", "B", "C", "A", "B", "C"]),
            "agent_domains": pd.Categorical(["A", "B", "C", "A", "B", "C"]),
            "slices": pd.Categorical(["1", "1", "1", "2", "2", "2"]),
        },
        index=[f"s{i}" for i in range(6)],
    )
    adata = ad.AnnData(X=np.zeros((6, 2), dtype=np.float32), obs=obs)
    adata.obsm["spatial"] = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [2.0, 0.0],
            [0.0, 0.0],
            [1.0, 0.0],
            [2.0, 0.0],
        ],
        dtype=np.float32,
    )
    adata.uns["spatial_metadata"] = {
        "benchmark": "iSTBench",
        "slice_col": "slices",
        "ground_truth_col": "original_domain",
        "spatial_key": "spatial",
    }

    h5ad_path = tmp_path / "adata.h5ad"
    adata.write_h5ad(h5ad_path)
    results = run_agent._find_accuracy(
        str(h5ad_path),
        str(tmp_path / "outputs"),
        "original_domain",
        original_cols={"original_domain", "slices"},
    )

    assert results
    assert results[0]["column"] == "agent_domains"
    assert results[0]["ari"] == 1.0
    assert "chaos" in results[0]
    assert results[0]["pas"] == results[0]["pas_macro_by_slice"]


def test_istbench_metrics_follow_official_slice_wise_pas_contract():
    import anndata as ad

    module = _load_metrics_module()

    adata = ad.AnnData(X=np.zeros((6, 2), dtype=np.float32))
    adata.obs["original_domain"] = pd.Categorical(["A", "A", "A", "A", "B", "A"])
    adata.obs["pred"] = pd.Categorical(["A", "A", "A", "A", "B", "A"])
    adata.obs["slices"] = pd.Categorical(["1", "1", "1", "2", "2", "2"])
    adata.obsm["spatial"] = np.array(
        [
            [0.0, 0.0],
            [1.0, 0.0],
            [2.0, 0.0],
            [0.0, 0.0],
            [1.0, 0.0],
            [2.0, 0.0],
        ],
        dtype=np.float32,
    )

    out = module.compute_istbench_metrics(adata, "pred")

    assert out["ari"] == 1.0
    assert out["nmi"] == 1.0
    assert out["pas"] == pytest.approx(1 / 6, abs=1e-6)
    assert out["pas_macro_by_slice"] == pytest.approx(1 / 6, abs=1e-6)
    assert out["pas_by_slice"]["1"] == 0.0
    assert out["pas_by_slice"]["2"] == pytest.approx(1 / 3, abs=1e-6)
    assert out["n_slices"] == 2
    assert out["chaos"] is not None
    assert out["chaos_macro_by_slice"] is not None
