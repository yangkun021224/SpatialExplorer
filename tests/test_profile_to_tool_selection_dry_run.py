import json

import anndata as ad
import numpy as np
import pandas as pd

from scripts.profile_to_tool_selection_dry_run import build_profile_and_selection


def test_build_profile_and_selection_from_h5ad(tmp_path):
    adata = ad.AnnData(
        X=np.ones((12, 5), dtype=np.float32),
        obs=pd.DataFrame(index=[f"cell{i}" for i in range(12)]),
        var=pd.DataFrame(index=[f"Gene{i}" for i in range(5)]),
    )
    adata.obsm["spatial"] = np.column_stack(
        [np.arange(12, dtype=float), np.arange(12, dtype=float)]
    )
    adata.uns["spatial_metadata"] = {
        "platform": "starmap",
        "resolution_um": 1.0,
        "has_he": False,
    }
    h5ad_path = tmp_path / "mini_starmap.h5ad"
    profile_out = tmp_path / "profile.json"
    report_out = tmp_path / "tool_selection.json"
    adata.write_h5ad(h5ad_path)

    profile, report = build_profile_and_selection(
        h5ad_path=h5ad_path,
        dataset_name="mini_starmap",
        profile_out=profile_out,
        report_out=report_out,
        tasks=["spatial_domain_detection"],
        platform_override="starmap",
    )

    assert profile["dataset_name"] == "mini_starmap"
    assert profile["platform_guess"] == "starmap"
    assert report["dataset_id"] == "mini_starmap"
    assert report["data_profile"]["platform_guess"] == "starmap"
    assert profile_out.exists()
    assert report_out.exists()
    # capability-matrix row count = registry-growth sanity check; bump on intentional tool additions
    assert json.loads(report_out.read_text())["capability_matrix_rows"] == 140


def test_build_profile_and_selection_from_project_loader(tmp_path, monkeypatch):
    adata = ad.AnnData(
        X=np.ones((10, 4), dtype=np.float32),
        obs=pd.DataFrame(
            {"original_clusters": ["a", "a", "b", "b", "c", "c", "d", "d", "a", "b"]},
            index=[f"cell{i}" for i in range(10)],
        ),
        var=pd.DataFrame(index=[f"Gene{i}" for i in range(4)]),
    )
    adata.obsm["spatial"] = np.column_stack(
        [np.arange(10, dtype=float), np.arange(10, dtype=float)]
    )
    adata.uns["spatial_metadata"] = {
        "platform": "benchmarkst_mhypo",
        "resolution_um": 1.0,
        "has_he": False,
    }

    calls = []

    def fake_load_dataset(path, platform=None, **kwargs):
        calls.append((path, platform, kwargs))
        return adata

    monkeypatch.setattr(
        "spatial_explorer.data_io.factory.load_dataset",
        fake_load_dataset,
    )

    profile_out = tmp_path / "profile.json"
    report_out = tmp_path / "tool_selection.json"
    input_path = tmp_path / "benchmarkst_mhypo_root"

    profile, report = build_profile_and_selection(
        h5ad_path=input_path,
        dataset_name="benchmarkst_mhypo_0_04",
        profile_out=profile_out,
        report_out=report_out,
        tasks=["spatial_domain_detection"],
        ground_truth_col="original_clusters",
        loader_platform="benchmarkst_mhypo",
        loader_kwargs={"section_id": "-0.04"},
    )

    assert calls == [(input_path, "benchmarkst_mhypo", {"section_id": "-0.04"})]
    assert profile["dataset_name"] == "benchmarkst_mhypo_0_04"
    assert profile["platform_guess"] == "merfish"
    assert profile["input_loader_platform"] == "benchmarkst_mhypo"
    assert profile["input_loader_kwargs"] == {"section_id": "-0.04"}
    assert profile["ground_truth_col"] == "original_clusters"
    assert report["data_profile"]["platform_guess"] == "merfish"
