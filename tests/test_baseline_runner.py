"""Smoke tests for scripts/run_baseline.py — the independent baseline
harness that runs spatial-domain tools without the agent layer.

These tests verify the gating logic and the harness scaffolding (load
+ result writing + ARI computation) without invoking the real tool
runtimes (which need GPU and minutes of training). The actual tool
behavior is validated separately via direct invocation on small data.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO / "scripts"))
sys.path.insert(0, str(_REPO))
sys.path.insert(0, str(_REPO / "src"))


# ── Gating ───────────────────────────────────────────────────────────
@pytest.mark.parametrize(
    "tool,n_obs,platform,expect_gated",
    [
        ("graphst", 167780, "xenium", True),   # 167K > max_spots=25K
        ("graphst", 4992, "visium", False),
        ("graphst", 3639, "visium", False),
        ("stagate", 3639, "visium", False),
        ("stagate", 102519, "stereo_seq", True),  # 102K > max=20K
        ("banksy", 167780, "xenium", False),
        ("banksy", 121767, "stereo_seq", False),  # 121K < max=500K
        ("novae", 167780, "xenium", False),       # 167K < max=200K
        ("novae", 121767, "stereo_seq", False),   # soft gate, runs anyway
    ],
)
def test_gating(tool, n_obs, platform, expect_gated):
    from run_baseline import _check_gating
    gated, reason = _check_gating(tool, n_obs, platform)
    assert gated is expect_gated, (
        f"{tool} on {platform} n={n_obs}: expected gated={expect_gated}, "
        f"got {gated} (reason={reason!r})"
    )


# ── n_clusters resolution ────────────────────────────────────────────
def test_n_clusters_dlpfc_br5595_group_is_five(monkeypatch):
    """Br5595 group (151669-672) should resolve to 5 layers."""
    from run_baseline import _resolve_n_clusters

    class _FakeObs:
        columns = []
    class _FakeAdata:
        obs = _FakeObs()
        obs.columns = []

    assert _resolve_n_clusters("dlpfc_151670", _FakeAdata()) == 5
    assert _resolve_n_clusters("dlpfc_151673", _FakeAdata()) == 7


def test_n_clusters_from_gt(monkeypatch):
    """When GT column present, n_clusters comes from GT nunique."""
    import pandas as pd
    from run_baseline import _resolve_n_clusters
    from types import SimpleNamespace

    obs = pd.DataFrame({
        "ground_truth_layer": pd.Categorical(
            ["L1", "L2", "L3", "L4", "L5", "L6", "WM"] * 10
        ),
    })
    adata = SimpleNamespace(obs=obs)
    assert _resolve_n_clusters("dlpfc_151673", adata) == 7


def test_n_clusters_ignores_unlabeled_xenium_gt(monkeypatch):
    """Salas Xenium GT includes many Unlabeled rows; K must count regions only."""
    import pandas as pd
    from run_baseline import _resolve_n_clusters
    from types import SimpleNamespace

    labels = [f"R{i}" for i in range(17)] + ["Unlabeled"] * 100
    obs = pd.DataFrame({"ground_truth_region": pd.Categorical(labels)})
    adata = SimpleNamespace(obs=obs)
    assert _resolve_n_clusters("xenium_v1_mouse_brain_section_1", adata) == 17


def test_novae_checkpoint_pair_uses_mouse_for_mouse_datasets():
    from types import SimpleNamespace
    from run_baseline import _novae_checkpoint_pair

    primary, fallback = _novae_checkpoint_pair(
        SimpleNamespace(uns={
            "_spatial_explorer_dataset": "xenium_v1_mouse_brain_section_1",
            "_spatial_explorer_platform": "xenium",
        })
    )
    assert primary == "MICS-Lab/novae-mouse-0"
    assert fallback == "MICS-Lab/novae-human-0"

    primary, _ = _novae_checkpoint_pair(
        SimpleNamespace(uns={
            "_spatial_explorer_dataset": "mosta_e11.5",
            "_spatial_explorer_platform": "stereo_seq",
        })
    )
    assert primary == "MICS-Lab/novae-mouse-0"


def test_novae_checkpoint_pair_defaults_to_human_for_human_datasets():
    from types import SimpleNamespace
    from run_baseline import _novae_checkpoint_pair

    primary, fallback = _novae_checkpoint_pair(
        SimpleNamespace(uns={
            "_spatial_explorer_dataset": "dlpfc_151673",
            "_spatial_explorer_platform": "visium",
        })
    )
    assert primary == "MICS-Lab/novae-human-0"
    assert fallback == "MICS-Lab/novae-mouse-0"


# ── Tool meta loading ────────────────────────────────────────────────
def test_load_tool_meta_finds_all_baselines():
    from run_baseline import _load_tool_meta
    for tool in ("graphst", "stagate", "banksy", "novae"):
        meta = _load_tool_meta(tool)
        assert meta["id"] == tool
        assert "data_feature_match" in meta


def test_load_tool_meta_unknown_raises():
    from run_baseline import _load_tool_meta
    with pytest.raises(KeyError):
        _load_tool_meta("not_a_real_tool")


# ── Tools registry exposes 4 baselines ──────────────────────────────
def test_baseline_tools_registry():
    from run_baseline import _TOOLS
    assert set(_TOOLS.keys()) == {"graphst", "stagate", "banksy", "novae"}
    for fn in _TOOLS.values():
        assert callable(fn)


# ── Result schema ────────────────────────────────────────────────────
def test_run_one_writes_skipped_result_when_gated(tmp_path):
    """If a tool is gated out, result.json must still be written."""
    from run_baseline import run_one

    # graphst on Xenium Rep2 (118K cells) is hard-gated by max_spots=25K
    result = run_one(
        dataset="xenium_janesick_breast_rep2",
        tool="graphst",
        seed=42,
        output_root=tmp_path,
    )
    out = tmp_path / "xenium_janesick_breast_rep2" / "graphst" / "result.json"
    assert out.exists()
    persisted = json.loads(out.read_text())
    assert persisted["gated_out"] is True
    assert "max_spots" in persisted["gating_reason"]
    assert persisted["elapsed_sec"] == 0.0


def test_run_one_labels_h5ad_path_with_relative_output_root(monkeypatch, tmp_path):
    """Relative output roots should not produce h5ad_write_error."""
    from pathlib import Path
    import numpy as np
    import pandas as pd
    import anndata as ad
    import run_agent
    import run_baseline

    n = 350
    labels = ["a", "b"] * (n // 2)
    adata = ad.AnnData(
        X=np.zeros((n, 3), dtype=np.float32),
        obs=pd.DataFrame(
            {"ground_truth_layer": pd.Categorical(labels)},
            index=[f"s{i}" for i in range(n)],
        ),
        var=pd.DataFrame(index=[f"g{i}" for i in range(3)]),
    )
    adata.obsm["spatial"] = np.zeros((n, 2), dtype=np.float32)

    def fake_load_data(dataset, clean_obs=True, platform=None):
        return "fake.h5ad", {}, adata, "ground_truth_layer"

    def fake_runner(adata_in, n_clusters, seed):
        adata_in.obs["banksy_domains"] = pd.Categorical(labels)
        return "banksy_domains", "fake-banksy"

    monkeypatch.setattr(run_agent, "_load_data", fake_load_data)
    monkeypatch.setitem(run_baseline._TOOLS, "banksy", fake_runner)

    rel_root = Path("outputs/test_baseline_runner_relative")
    result = run_baseline.run_one(
        dataset="dlpfc_151673",
        tool="banksy",
        seed=42,
        output_root=rel_root,
    )
    assert result["error"] is None
    assert "h5ad_write_error" not in result
    assert result["labels_h5ad"].endswith(
        "outputs/test_baseline_runner_relative/dlpfc_151673/banksy/labels.h5ad"
    )


def test_run_one_no_h5ad_skips_label_file(monkeypatch, tmp_path):
    import numpy as np
    import pandas as pd
    import anndata as ad
    import run_agent
    import run_baseline

    labels = ["a", "b"] * 4
    adata = ad.AnnData(
        X=np.zeros((8, 3), dtype=np.float32),
        obs=pd.DataFrame(
            {"ground_truth_layer": pd.Categorical(labels)},
            index=[f"s{i}" for i in range(8)],
        ),
        var=pd.DataFrame(index=[f"g{i}" for i in range(3)]),
    )
    adata.obsm["spatial"] = np.zeros((8, 2), dtype=np.float32)

    def fake_load_data(dataset, clean_obs=True, platform=None):
        return "fake.h5ad", {}, adata, "ground_truth_layer"

    def fake_runner(adata_in, n_clusters, seed):
        assert adata_in.uns["_spatial_explorer_dataset"] == "dlpfc_151673"
        assert adata_in.uns["_spatial_explorer_platform"] == "visium"
        adata_in.obs["banksy_domains"] = pd.Categorical(labels)
        return "banksy_domains", "fake-banksy"

    monkeypatch.setattr(run_agent, "_load_data", fake_load_data)
    monkeypatch.setitem(run_baseline._TOOLS, "banksy", fake_runner)

    result = run_baseline.run_one(
        dataset="dlpfc_151673",
        tool="banksy",
        seed=42,
        output_root=tmp_path,
        no_h5ad=True,
    )
    out_dir = tmp_path / "dlpfc_151673" / "banksy"
    assert result["error"] is None
    assert "labels_h5ad" not in result
    assert not (out_dir / "labels.h5ad").exists()


def test_baseline_dataset_loader_final_roster_specs():
    sys.path.insert(0, str(_REPO / "baselines" / "runners"))
    from _dataset_loader import get_dataset_spec

    xenium = get_dataset_spec("xenium_v1_mouse_brain_section_1")
    assert xenium["ground_truth_col"] == "ground_truth_region"
    assert xenium["cell_type_csv_label_col"] == "Annotation"

    mosta = get_dataset_spec("mosta_e11.5")
    assert mosta["ground_truth_col"] == "annotation"
    assert mosta["platform"] == "stereo_seq"
