"""The 2026-09-25 SDD runtime pool: Novae out, CellCharter and BASS in (prereg sdd_v3_deploy_pool_20260925)."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from spatial_explorer.agents.analyst_agent import AnalystAgent  # noqa: E402


class _Ctx:
    def __init__(self, platform, n_obs, n_vars=2000, has_he_image=False):
        self.platform, self.n_obs, self.n_vars, self.has_he_image = platform, n_obs, n_vars, has_he_image


def test_the_runtime_pool_is_the_decided_one():
    assert set(AnalystAgent._TOOL_COST_SECONDS) == {"graphst", "stagate", "banksy", "cellcharter", "bass"}
    # Novae stays runnable when a step pins it; it just is no longer derived
    assert AnalystAgent._verified_direct_tool_code("novae")


def test_visium_derives_all_five():
    pool = AnalystAgent._derived_tool_pool(_Ctx("visium", 3611, 33538, True))
    assert set(pool) == {"graphst", "stagate", "banksy", "cellcharter", "bass"}, pool


# BASS costs 140 s per restart (BenchmarkST configuration), so 5 restarts x 3 rungs fit the 2 h step budget up to
# 7200 / (15 * 140) * 4221 = ~14.5k spots
@pytest.mark.parametrize("n_obs,admitted", [(1207, True), (4221, True), (8494, True), (14000, True), (15000, False),
                                            (20000, False)])
def test_bass_is_held_to_the_step_budget(n_obs, admitted, capsys):
    pool = AnalystAgent._derived_tool_pool(_Ctx("starmap", n_obs, 166))
    assert ("bass" in pool) is admitted, (n_obs, pool)
    if not admitted:
        assert "bass refused" in capsys.readouterr().out


def test_the_budget_leaves_the_cheap_tools_alone_at_sizes_in_use():
    for n_obs in (4221, 20000, 50000):
        pool = AnalystAgent._derived_tool_pool(_Ctx("merfish", n_obs, 500))
        assert {"banksy", "cellcharter"} <= set(pool), (n_obs, pool)


def test_merfish_fallback_no_longer_names_novae():
    ctx = _Ctx("merfish", 4000, 500)
    # the hardcoded list is what a run gets when the registry cannot be read
    orig = AnalystAgent._derived_tool_pool
    try:
        AnalystAgent._derived_tool_pool = classmethod(lambda cls, *a, **k: [])
        pool = AnalystAgent._fallback_verified_direct_tools(ctx)
    finally:
        AnalystAgent._derived_tool_pool = orig
    assert pool == ["banksy", "cellcharter"], pool


def _fake_repo(root: Path) -> Path:
    """A repo whose cellcharter runner labels spots by x-coordinate bands, shifted by the seed."""
    runners = root / "baselines" / "runners"
    runners.mkdir(parents=True)
    (runners / "_common.py").write_text("def set_seed(seed):\n    pass\n")
    (runners / "cellcharter_runner.py").write_text(
        "import numpy as np\n"
        "def run(adata, n_clusters, seed):\n"
        "    x = np.asarray(adata.obsm['spatial'])[:, 0]\n"
        "    band = np.minimum((x / (x.max() + 1e-9) * n_clusters).astype(int), n_clusters - 1)\n"
        "    adata.obs['cellcharter_domains'] = ((band + seed) % n_clusters).astype(str)\n"
        "    return 'cellcharter_domains', 'fake'\n")
    return root


def test_the_cross_env_template_runs_every_restart_and_hands_them_back(tmp_path, monkeypatch):
    import anndata as ad

    repo = _fake_repo(tmp_path / "repo")
    envs = tmp_path / "envs" / "cellcharter_env" / "bin"
    envs.mkdir(parents=True)
    # a wrapper, not a symlink: a symlinked venv python loses its site-packages
    (envs / "python").write_text(f"#!/bin/sh\nexec {sys.executable} \"$@\"\n")
    (envs / "python").chmod(0o755)
    run_root = tmp_path / "run"
    (run_root / "data").mkdir(parents=True)
    rng = np.random.default_rng(0)
    n = 60
    adata = ad.AnnData(X=rng.poisson(2.0, size=(n, 20)).astype(np.float32),
                       obs=pd.DataFrame({"graphst_domains": ["a"] * n}, index=[f"s{i}" for i in range(n)]))
    adata.obsm["spatial"] = np.c_[np.linspace(0, 100, n), rng.uniform(0, 5, n)]

    monkeypatch.chdir(repo)
    monkeypatch.setenv("SPATIAL_EXPLORER_CONDA_ENVS", str(tmp_path / "envs"))
    monkeypatch.setenv("SPATIAL_EXPLORER_GRAPHST_SEEDS", "0,1,2")
    code = AnalystAgent._verified_direct_tool_code("cellcharter").replace("n_clusters = 7", "n_clusters = 4")
    ns = {"adata": adata, "ADATA_PATH": str(run_root / "data" / "adata.h5ad"),
          "output_h5ad_path": str(run_root / "data" / "out.h5ad")}
    exec(compile(code, "cellcharter_template", "exec"), ns)

    parts = ns["_restart_partitions"]
    assert len(parts) == 3                                   # one partition per restart seed
    assert all(list(p.index) == list(adata.obs_names) for p in parts)
    x = adata.obsm["spatial"][:, 0]
    band = np.minimum((x / (x.max() + 1e-9) * 4).astype(int), 3)
    for seed, p in zip((0, 1, 2), parts):                    # the worker's labels arrive unchanged, in order
        assert list(p) == [str(v) for v in (band + seed) % 4]
    assert "cellcharter_domains" in ns["adata"].obs.columns
    # the tool never saw another tool's answer
    seen = ad.read_h5ad(run_root / "csv" / "sdd_adapter_bridge" / "cellcharter" / "k4" / "input.h5ad")
    assert "graphst_domains" not in seen.obs.columns


# ── the O3c plan: inert until bundled, narrows only on its own platform, smooths the consensus ──────────────


class _SddStep:
    scale_name = "spatial domain identification"
    scale_goal = "Identify spatial domains."
    selected_tools: list = []
    description = action = scale_goal
    name = scale_name
    function = "spatial_domain_identification"
    skill_category = "spatial_domain_detection"
    prompt_context = ""


def _write_plan(tmp_path, tools):
    import json
    p = tmp_path / "plan.json"
    p.write_text(json.dumps({"platform": "visium", "tools": tools, "refine": "GraphST refine_label, 50 nearest spots",
                             "rule": "test plan"}))
    return p


def test_the_plan_can_be_switched_off_or_pointed_at_nothing(tmp_path, monkeypatch):
    ctx = _Ctx("visium", 3611, 33538, True)
    monkeypatch.setenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", "off")
    assert AnalystAgent._sdd_plan(ctx) is None
    monkeypatch.setenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", str(tmp_path / "missing.json"))
    assert AnalystAgent._sdd_plan(ctx) is None


def test_the_plan_narrows_the_pool_on_its_own_platform_only(tmp_path, monkeypatch):
    monkeypatch.setenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", str(_write_plan(tmp_path, ["stagate", "graphst"])))
    assert AnalystAgent._direct_tools_for_step(_SddStep(), _Ctx("visium", 3611, 33538, True)) == ["stagate", "graphst"]
    merfish = AnalystAgent._direct_tools_for_step(_SddStep(), _Ctx("merfish", 4000, 500))
    assert set(merfish) == {"cellcharter", "banksy", "bass"}, merfish


def test_a_planned_single_tool_goes_through_the_consensus_and_is_smoothed(tmp_path, monkeypatch):
    ctx = _Ctx("visium", 3611, 33538, True)
    monkeypatch.setenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", str(_write_plan(tmp_path, ["graphst"])))
    code = AnalystAgent._verified_direct_code_override(_SddStep(), {"n_classes": 7}, platform_context=ctx)
    assert "CONSENSUS_DOMAINS" in code and "CONSENSUS_REFINED" in code
    monkeypatch.setenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", "off")
    code = AnalystAgent._verified_direct_code_override(_SddStep(), {"n_classes": 7}, platform_context=ctx)
    assert "CONSENSUS_DOMAINS" in code and "CONSENSUS_REFINED" not in code


def test_refine_takes_the_majority_of_the_50_nearest_spots():
    import anndata as ad

    xs, ys = np.meshgrid(np.arange(12), np.arange(12))
    xy = np.c_[xs.ravel(), ys.ravel()].astype(float)
    labels = np.where(xy[:, 0] < 6, "A", "B").astype(object)
    stray = int(np.flatnonzero((xy[:, 0] == 2) & (xy[:, 1] == 6))[0])   # deep inside the A half
    labels[stray] = "B"
    adata = ad.AnnData(X=np.zeros((len(xy), 1), dtype=np.float32),
                       obs=pd.DataFrame({"consensus_domains": pd.Categorical(labels)},
                                        index=[f"s{i}" for i in range(len(xy))]))
    adata.obsm["spatial"] = xy
    ns = {"adata": adata}
    exec("\n".join(AnalystAgent._refine_consensus_lines()), ns)
    out = ns["adata"].obs
    assert out["consensus_domains"].iloc[stray] == "A"
    assert out["consensus_domains_unrefined"].iloc[stray] == "B"
    far_b = int(np.flatnonzero((xy[:, 0] == 10) & (xy[:, 1] == 6))[0])
    assert out["consensus_domains"].iloc[far_b] == "B"


def test_the_bundled_plan_is_the_adopted_one(monkeypatch):
    """O3c v4 (post hoc, user-authorised; 0.5547 >= v3 0.5345 + 0.005): the plan is GraphST alone, its restarts'
    consensus, smoothed (it replaced v3's graphst + stagate)."""
    monkeypatch.delenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", raising=False)
    plan = AnalystAgent._sdd_plan(_Ctx("visium", 3611, 33538, True))
    assert plan and plan["tools"] == ["graphst"] and plan["refine"]
    assert AnalystAgent._sdd_plan(_Ctx("merfish", 4000, 500)) is None
    assert AnalystAgent._direct_tools_for_step(_SddStep(), _Ctx("visium", 3611, 33538, True)) == ["graphst"]
