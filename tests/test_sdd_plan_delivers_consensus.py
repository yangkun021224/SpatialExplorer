"""The run hands on the step's consensus whenever the step made one, and the Core8 report scores the column the
run handed on. Under the Visium plan that is the plan's rule (prereg sdd_v3_deploy_pool_20260925); on every other
platform it replaced a PAS selection after prereg sdd_nonvisium_delivery_20260929 (eight unscored BenchmarkST
sections: mean ARI +0.061, 5 wins, 1 loss, 2 ties).
"""
from __future__ import annotations

import json
import tempfile
from types import SimpleNamespace

import numpy as np
from anndata import AnnData

from spatial_explorer.agents.orchestrator import AnalysisReport, Orchestrator

VISIUM = SimpleNamespace(platform="visium")
COLS = ["graphst_domains", "consensus_domains"]


def _plan(tmp_path, monkeypatch, platform="visium"):
    p = tmp_path / "plan.json"
    p.write_text(json.dumps({"platform": platform, "tools": ["graphst"], "refine": "GraphST refine_label"}))
    monkeypatch.setenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", str(p))


def test_plan_active_delivers_the_consensus(tmp_path, monkeypatch):
    _plan(tmp_path, monkeypatch)
    assert Orchestrator._plan_consensus_col(COLS, VISIUM) == "consensus_domains"


def test_without_a_plan_the_consensus_is_still_delivered(monkeypatch):
    monkeypatch.setenv("SPATIAL_EXPLORER_SDD_ENSEMBLE_PLAN", "off")
    assert Orchestrator._plan_consensus_col(COLS, VISIUM) == "consensus_domains"


def test_other_platforms_deliver_the_consensus_and_no_consensus_means_the_usual_selection(tmp_path, monkeypatch):
    _plan(tmp_path, monkeypatch)
    for platform in ("merfish", "starmap", "stereo_seq", "slide_seq"):
        cols = ["banksy_domains", "bass_domains", "consensus_domains"]
        assert Orchestrator._plan_consensus_col(cols, SimpleNamespace(platform=platform)) == "consensus_domains"
    assert Orchestrator._plan_consensus_col(["graphst_domains"], VISIUM) is None
    assert Orchestrator._plan_consensus_col(["banksy_domains"], SimpleNamespace(platform="merfish")) is None


def test_delivered_column_is_serialised():
    r = AnalysisReport(plan_type="core8", total_steps=1, completed_steps=1, failed_steps=0)
    assert "delivered_domain_col" not in r.to_dict()
    r.delivered_domain_col = "consensus_domains"
    assert r.to_dict()["delivered_domain_col"] == "consensus_domains"


def _two_candidates():
    """'noisy_domains' is spatially incoherent (high PAS); 'smooth_domains' is coherent (low PAS), so the mirrored
    blind selection would report 'smooth'."""
    rng = np.random.default_rng(0)
    xs, ys = np.meshgrid(np.arange(12), np.arange(12))
    xs, ys = xs.ravel().astype(float), ys.ravel().astype(float)
    a = AnnData(np.zeros((xs.size, 3)))
    a.obsm["spatial"] = np.column_stack([xs, ys])
    gt = (xs >= 6).astype(int)
    a.obs["gt"] = [str(v) for v in gt]
    noisy = gt.copy()
    flip = rng.random(xs.size) < 0.30
    noisy[flip] = 1 - noisy[flip]
    a.obs["noisy_domains"] = [str(v) for v in noisy]
    a.obs["smooth_domains"] = [str(v) for v in (ys >= 6).astype(int)]
    return a


def test_report_scores_the_delivered_column():
    from spatial_explorer.agent_runtime.core8_figures import compute_sdd_metric_and_figures

    with tempfile.TemporaryDirectory() as out:
        path = f"{out}/adata.h5ad"
        _two_candidates().write_h5ad(path)
        _, mirrored = compute_sdd_metric_and_figures(path, out, gt_col="gt")
        _, delivered = compute_sdd_metric_and_figures(path, out, gt_col="gt", delivered_col="noisy_domains")
        _, unknown = compute_sdd_metric_and_figures(path, out, gt_col="gt", delivered_col="absent_domains")
    ari = lambda recs: next(r for r in recs if r["metric"] == "ARI")
    assert ari(mirrored)["agent_method"] == "smooth"
    assert ari(delivered)["agent_method"] == "noisy" and ari(delivered)["selection_basis"] == "pipeline_delivered"
    assert ari(unknown)["agent_method"] == "smooth"          # a column the run did not produce: mirror as before
