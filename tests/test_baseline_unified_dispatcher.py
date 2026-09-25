"""Tests for scripts/run_baseline_unified.py command dispatch details."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(_REPO / "scripts"))


def _load_bass_runner():
    import importlib.util

    runners_dir = _REPO / "baselines" / "runners"
    sys.path.insert(0, str(runners_dir))
    module_path = runners_dir / "bass_runner.py"
    spec = importlib.util.spec_from_file_location("_bass_runner_test", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _load_nicheformer_runner():
    import importlib.util

    runners_dir = _REPO / "baselines" / "runners"
    sys.path.insert(0, str(runners_dir))
    module_path = runners_dir / "nicheformer_runner.py"
    spec = importlib.util.spec_from_file_location("_nicheformer_runner_test", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def _load_spagcn_runner():
    import importlib.util

    runners_dir = _REPO / "baselines" / "runners"
    sys.path.insert(0, str(runners_dir))
    module_path = runners_dir / "spagcn_runner.py"
    spec = importlib.util.spec_from_file_location("_spagcn_runner_test", module_path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(module)
    return module


def test_bass_dispatch_does_not_pass_tool_flag(monkeypatch, tmp_path):
    """bass_runner.py is a dedicated runner and must not receive --tool."""
    import run_baseline_unified

    captured = {}

    def fake_exists(self):
        return True

    def fake_run(cmd, env=None):
        captured["cmd"] = cmd
        captured["env"] = env

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(run_baseline_unified.Path, "exists", fake_exists)
    monkeypatch.setattr(run_baseline_unified.subprocess, "run", fake_run)

    rc = run_baseline_unified.dispatch(
        "bass", "dlpfc_151673", 42, tmp_path / "bass",
    )
    assert rc == 0
    assert "--tool" not in captured["cmd"]
    assert "bass_runner.py" in " ".join(map(str, captured["cmd"]))


def test_generic_r_dispatch_keeps_tool_flag(monkeypatch, tmp_path):
    """Generic R dispatcher needs --tool to choose BayesSpace/PRECAST/etc."""
    import run_baseline_unified

    captured = {}

    def fake_exists(self):
        return True

    def fake_run(cmd, env=None):
        captured["cmd"] = cmd
        captured["env"] = env

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(run_baseline_unified.Path, "exists", fake_exists)
    monkeypatch.setattr(run_baseline_unified.subprocess, "run", fake_run)

    rc = run_baseline_unified.dispatch(
        "spatialpca", "dlpfc_151673", 42, tmp_path / "spatialpca",
    )
    assert rc == 0
    assert "--tool" in captured["cmd"]
    assert "spatialpca" in captured["cmd"]
    assert captured["env"]["PYTHONNOUSERSITE"] == "1"


def test_dispatch_forwards_no_h5ad(monkeypatch, tmp_path):
    import run_baseline_unified

    captured = {}

    def fake_run(cmd, env=None):
        captured["cmd"] = cmd

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(run_baseline_unified.subprocess, "run", fake_run)

    rc = run_baseline_unified.dispatch(
        "novae",
        "dlpfc_151673",
        42,
        tmp_path / "dlpfc_151673" / "novae",
        no_h5ad=True,
    )

    assert rc == 0
    assert "--no-h5ad" in captured["cmd"]


def test_conda_dispatch_disables_user_site_packages(monkeypatch, tmp_path):
    import run_baseline_unified

    captured = {}

    def fake_exists(self):
        return True

    def fake_run(cmd, env=None):
        captured["cmd"] = cmd
        captured["env"] = env

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(run_baseline_unified.Path, "exists", fake_exists)
    monkeypatch.setattr(run_baseline_unified.subprocess, "run", fake_run)

    rc = run_baseline_unified.dispatch("sedr", "custom_sdd_subset", 13, tmp_path / "sedr")

    assert rc == 0
    assert captured["env"]["PYTHONNOUSERSITE"] == "1"


def test_venv_dispatch_uses_standalone_runner_and_explicit_out(monkeypatch, tmp_path):
    import run_baseline_unified

    captured = {}

    def fake_run(cmd, env=None):
        captured["cmd"] = cmd

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(run_baseline_unified.subprocess, "run", fake_run)

    out_dir = tmp_path / "contract" / "baseline_novae"
    rc = run_baseline_unified.dispatch("novae", "custom_sdd_subset", 13, out_dir)

    assert rc == 0
    assert "baselines/runners/novae_runner.py" in " ".join(map(str, captured["cmd"]))
    assert "--out" in captured["cmd"]
    assert str(out_dir) in captured["cmd"]
    assert "--output-root" not in captured["cmd"]
    assert "--tool" not in captured["cmd"]


def test_new_sdd_venv_routes_use_standalone_runners(monkeypatch, tmp_path):
    import run_baseline_unified

    captured = {}

    def fake_run(cmd, env=None):
        captured.setdefault("cmds", []).append(cmd)

        class Proc:
            returncode = 0

        return Proc()

    monkeypatch.setattr(run_baseline_unified.subprocess, "run", fake_run)

    for tool in ("spagcn", "stlearn"):
        out_dir = tmp_path / "contract" / f"baseline_{tool}"
        rc = run_baseline_unified.dispatch(tool, "custom_sdd_subset", 13, out_dir)
        assert rc == 0

    command_text = [" ".join(map(str, cmd)) for cmd in captured["cmds"]]
    assert any("baselines/runners/spagcn_runner.py" in text for text in command_text)
    assert any("baselines/runners/stlearn_runner.py" in text for text in command_text)
    assert all("--tool" not in cmd for cmd in captured["cmds"])


def test_spagcn_find_l_fallback_handles_none_and_nonfinite_values():
    spagcn_runner = _load_spagcn_runner()

    class _NoneFindL:
        @staticmethod
        def find_l(**kwargs):
            return None

    class _NanFindL:
        @staticmethod
        def find_l(**kwargs):
            return float("nan")

    class _FiniteFindL:
        @staticmethod
        def find_l(**kwargs):
            return 2.5

    assert spagcn_runner._find_l_with_fallback(_NoneFindL, adj=[[1.0]]) == 1.0
    assert spagcn_runner._find_l_with_fallback(_NanFindL, adj=[[1.0]]) == 1.0
    assert spagcn_runner._find_l_with_fallback(_FiniteFindL, adj=[[1.0]]) == 2.5


def test_runner_dataset_loader_does_not_duplicate_platform_prefix(tmp_path, monkeypatch):
    import importlib.util

    module_path = _REPO / "baselines" / "runners" / "_dataset_loader.py"
    spec = importlib.util.spec_from_file_location("_runner_dataset_loader_test", module_path)
    loader = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(loader)

    monkeypatch.setattr(loader, "PROJECT_ROOT", tmp_path)
    resolved = loader.resolve_data_path(
        "dlpfc_151673",
        "data/datasets/visium/dlpfc_cohort/151673/151673_filtered_feature_bc_matrix.h5",
    )

    assert resolved == (
        tmp_path
        / "data"
        / "datasets"
        / "visium"
        / "dlpfc_cohort"
        / "151673"
        / "151673_filtered_feature_bc_matrix.h5"
    )
    assert "visium/visium" not in resolved.as_posix()


def test_runner_dataset_loader_can_use_explicit_h5ad_env_override(tmp_path, monkeypatch):
    import anndata as ad
    import numpy as np
    import pandas as pd
    import importlib.util

    h5ad = tmp_path / "explicit_input.h5ad"
    adata = ad.AnnData(
        X=np.ones((3, 2)),
        obs=pd.DataFrame({"label": ["A", "B", "B"]}, index=["s1", "s2", "s3"]),
        var=pd.DataFrame(index=["G1", "G2"]),
        obsm={"spatial": np.column_stack([np.arange(3), np.zeros(3)])},
    )
    adata.write_h5ad(h5ad)

    module_path = _REPO / "baselines" / "runners" / "_dataset_loader.py"
    spec = importlib.util.spec_from_file_location("_runner_dataset_loader_env_test", module_path)
    loader = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(loader)

    monkeypatch.setenv("SE_RUNNER_H5AD_PATH", h5ad.as_posix())
    loaded, gt_col, platform = loader.load_dataset("not_a_registered_dataset")

    assert loaded.shape == (3, 2)
    assert gt_col == "label"
    assert platform == "visium"


def test_bass_runner_bounded_options_keep_full_defaults(monkeypatch):
    bass_runner = _load_bass_runner()

    for name in [
        "SE_BASS_MIN_CELLS",
        "SE_BASS_TIMEOUT_SEC",
        "SE_BASS_C_CELLTYPES",
    ]:
        monkeypatch.delenv(name, raising=False)

    # min_cells 1 = only all-zero genes dropped (BenchmarkST's run_BASS passes every gene; aligned 2026-09-25)
    assert bass_runner._bass_runtime_options() == {
        "min_cells": 1,
        "timeout_sec": 7200,
        "c_celltypes": None,
    }


def test_bass_runner_bounded_options_read_environment(monkeypatch):
    bass_runner = _load_bass_runner()

    monkeypatch.setenv("SE_BASS_MIN_CELLS", "2")
    monkeypatch.setenv("SE_BASS_TIMEOUT_SEC", "60")
    monkeypatch.setenv("SE_BASS_C_CELLTYPES", "4")

    assert bass_runner._bass_runtime_options() == {
        "min_cells": 2,
        "timeout_sec": 60,
        "c_celltypes": 4,
    }


def test_bass_runner_bounded_options_reject_invalid_values(monkeypatch):
    bass_runner = _load_bass_runner()

    monkeypatch.setenv("SE_BASS_MIN_CELLS", "0")

    with pytest.raises(ValueError, match="SE_BASS_MIN_CELLS"):
        bass_runner._bass_runtime_options()


def test_bass_r_script_exposes_bounded_sampling_env_controls():
    text = (_REPO / "baselines" / "runners" / "bass.R").read_text(encoding="utf-8")

    assert "SE_BASS_BURNIN" in text
    assert "SE_BASS_NSAMPLE" in text
    assert "SE_BASS_N_PCS" in text
    assert "burnin = burnin" in text
    assert "nsample = nsample" in text
    assert "nPC = n_pc" in text


def test_const_runner_bounds_pca_components_for_tiny_contracts():
    import importlib.util

    module_path = _REPO / "baselines" / "runners" / "const_runner.py"
    spec = importlib.util.spec_from_file_location("_const_runner_test", module_path)
    const_runner = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(const_runner)

    assert const_runner._bounded_cell_feat_dim(120, 240, 300) == 119
    assert const_runner._bounded_cell_feat_dim(650, 240, 300) == 239


def test_spatialmgcn_runner_has_bounded_hvg_fallback():
    text = (_REPO / "baselines" / "runners" / "spatialmgcn_runner.py").read_text(encoding="utf-8")

    assert "seurat_v3 HVG failed" in text
    assert 'flavor="seurat"' in text
    assert "min(100" in text


def test_spatialpca_r_script_bounds_small_dataset_parameters():
    text = (_REPO / "baselines" / "runners" / "spatialpca.R").read_text(encoding="utf-8")

    assert 'options(Seurat.object.assay.version = "v3")' in text
    assert "gene_number <- min(3000L, nrow(counts))" in text
    assert "min_locations <- min(20L" in text
    assert "gene.number = gene_number" in text
    assert "manual_spatialpca_object" in text
    assert "spatial_pc_num <- min(20L" in text


def test_nicheformer_runner_requires_checkpoint_and_has_no_pca_fallback():
    text = (_REPO / "baselines" / "runners" / "nicheformer_runner.py").read_text(encoding="utf-8")

    assert "SE_NICHEFORMER_CHECKPOINT" in text
    assert "nicheformer.ckpt" in text
    assert "load_from_checkpoint" in text
    assert "Nicheformer-fallback" not in text
    assert "PCA+KMeans fallback" not in text


def test_nicheformer_runner_accepts_checkpoint_directory_override(monkeypatch, tmp_path):
    nicheformer_runner = _load_nicheformer_runner()
    checkpoint = tmp_path / "published_weights.ckpt"
    checkpoint.write_bytes(b"not-a-real-unit-test-checkpoint")

    monkeypatch.setenv("SE_NICHEFORMER_CHECKPOINT", tmp_path.as_posix())

    assert nicheformer_runner._checkpoint_path() == checkpoint
    assert nicheformer_runner._require_checkpoint() == checkpoint


def test_nicheformer_runner_rejects_ambiguous_checkpoint_directory(monkeypatch, tmp_path):
    nicheformer_runner = _load_nicheformer_runner()
    (tmp_path / "a.ckpt").write_bytes(b"a")
    (tmp_path / "b.ckpt").write_bytes(b"b")

    monkeypatch.setenv("SE_NICHEFORMER_CHECKPOINT", tmp_path.as_posix())

    with pytest.raises(FileNotFoundError, match="multiple Nicheformer checkpoint candidates"):
        nicheformer_runner._require_checkpoint()


def _coords_adata(obs_cols=(), obsm=()):
    import anndata as ad
    import numpy as np
    import pandas as pd

    n = 4
    obs = pd.DataFrame(index=[f"s{i}" for i in range(n)])
    for c in obs_cols:
        obs[c] = np.arange(n) * (2 if c.endswith("col") else 1)
    a = ad.AnnData(X=np.zeros((n, 1), dtype=np.float32), obs=obs)
    for k in obsm:
        a.obsm[k] = np.full((n, 2), 100.0 if k == "spatial" else 7.0)
    return a


def test_bass_uses_visium_array_coordinates_like_benchmarkst(monkeypatch):
    bass_runner = _load_bass_runner()
    monkeypatch.delenv("SE_BASS_COORDS", raising=False)
    xy, src = bass_runner._bass_coords(_coords_adata(obsm=("spatial", "spatial_array")))
    assert src == "spatial_array" and xy[0, 0] == 7.0
    xy, src = bass_runner._bass_coords(_coords_adata(obs_cols=("array_row", "array_col"), obsm=("spatial",)))
    assert src == "array_row/array_col" and list(xy[1]) == [1.0, 2.0]
    xy, src = bass_runner._bass_coords(_coords_adata(obsm=("spatial",)))
    assert src == "spatial" and xy[0, 0] == 100.0


def test_bass_coords_can_be_forced_back_to_spatial(monkeypatch):
    bass_runner = _load_bass_runner()
    monkeypatch.setenv("SE_BASS_COORDS", "spatial")
    xy, src = bass_runner._bass_coords(_coords_adata(obsm=("spatial", "spatial_array")))
    assert src == "spatial" and xy[0, 0] == 100.0
