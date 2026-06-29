"""Unit tests for the deconvolution N-member averaging consensus (deconv_consensus experiment).

`proportion_consensus` is the deconv analog of cell_type's `consensus_vote`: it averages N stochastic DSTG
proportion matrices (spots x cell_types) into a variance-reduced consensus. Key property: it is the MEAN
(an ensemble), NEVER best-of-N (never selects a member by accuracy). GT is never involved.
"""

import json
from pathlib import Path

import anndata as ad
import numpy as np
import pandas as pd

from spatial_explorer.core5 import deconvolution_adapters


def _m(rows, index, columns):
    return pd.DataFrame(rows, index=list(index), columns=list(columns))


# ---- integration: the N-member loop inside _run_original_gcn_deconvolution_adapter (runner mocked) ----

_MEMBER_PROPS = {
    13: _m([[1.0, 0.0], [0.5, 0.5], [0.0, 1.0]], ["s1", "s2", "s3"], ["A", "B"]),
    14: _m([[0.8, 0.2], [0.5, 0.5], [0.2, 0.8]], ["s1", "s2", "s3"], ["A", "B"]),
    15: _m([[0.6, 0.4], [0.5, 0.5], [0.4, 0.6]], ["s1", "s2", "s3"], ["A", "B"]),
}


def _patch_bounded_data(monkeypatch):
    spatial = ad.AnnData(
        X=np.ones((3, 4), dtype=float),
        obs=pd.DataFrame(index=["s1", "s2", "s3"]),
        var=pd.DataFrame(index=[f"g{i}" for i in range(4)]),
    )
    reference = ad.AnnData(
        X=np.ones((6, 4), dtype=float),
        obs=pd.DataFrame({"celltype": ["A", "A", "A", "B", "B", "B"]}, index=[f"r{i}" for i in range(6)]),
        var=pd.DataFrame(index=[f"g{i}" for i in range(4)]),
    )
    monkeypatch.setattr(
        deconvolution_adapters, "_select_common_bounded_spatial_reference", lambda **kw: (spatial, reference)
    )


def _call_adapter(tmp_path, runner):
    return deconvolution_adapters._run_original_gcn_deconvolution_adapter(
        tool="dstg", mode="dstg_original_gcn", runner=runner, source_root=tmp_path,
        spatial_h5ad=tmp_path / "sp.h5ad", reference_h5ad=tmp_path / "ref.h5ad", out_dir=tmp_path / "out",
        max_spots=0, max_reference_cells=0, max_genes=0, label_column="celltype",
        seed=13, epochs=1, pseudo_spots=10, lower_cellnum=2, upper_cellnum=5,
    )


def test_dstg_adapter_consensus_over_n_members(monkeypatch, tmp_path):
    _patch_bounded_data(monkeypatch)
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_N_MEMBERS", "3")
    calls = []

    def fake_runner(**kw):
        calls.append(int(kw["seed"]))
        return _MEMBER_PROPS[int(kw["seed"])]

    out = _call_adapter(tmp_path, fake_runner)
    assert sorted(calls) == [13, 14, 15]  # three members, seeds 13/14/15
    payload = json.loads(Path(out).read_text(encoding="utf-8"))
    assert payload["consensus"] is True
    assert payload["n_members"] == 3
    cons = pd.read_csv(tmp_path / "out" / "deconvolution_result.v1.csv", index_col=0)
    assert abs(float(cons.loc["s1", "A"]) - 0.8) < 1e-6  # mean(1.0, 0.8, 0.6)
    assert abs(float(cons.loc["s2", "A"]) - 0.5) < 1e-6


def test_dstg_adapter_single_member_passthrough(monkeypatch, tmp_path):
    _patch_bounded_data(monkeypatch)
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_N_MEMBERS", "1")
    calls = []

    def fake_runner(**kw):
        calls.append(int(kw["seed"]))
        return _MEMBER_PROPS[13]

    out = _call_adapter(tmp_path, fake_runner)
    assert calls == [13]  # single run at the base seed
    payload = json.loads(Path(out).read_text(encoding="utf-8"))
    assert payload.get("consensus") is not True  # N=1 stays the legacy single-run contract
    assert not (tmp_path / "out" / "member_0").exists()
    cons = pd.read_csv(tmp_path / "out" / "deconvolution_result.v1.csv", index_col=0)
    assert abs(float(cons.loc["s1", "A"]) - 1.0) < 1e-6  # the single member's value


def test_proportion_consensus_averages_and_rows_sum_to_one():
    m1 = _m([[0.8, 0.2], [0.4, 0.6]], ["s1", "s2"], ["A", "B"])
    m2 = _m([[0.6, 0.4], [0.6, 0.4]], ["s1", "s2"], ["A", "B"])
    cons, _ = deconvolution_adapters.proportion_consensus([m1, m2])
    assert abs(cons.loc["s1", "A"] - 0.7) < 1e-9  # element-wise mean
    assert abs(cons.loc["s2", "A"] - 0.5) < 1e-9
    assert (abs(cons.sum(axis=1) - 1.0) < 1e-9).all()


def test_proportion_consensus_is_not_best_of_n():
    # member A says [1,0], member B says [0,1]; consensus MUST be the mean [0.5,0.5], never a member.
    m1 = _m([[1.0, 0.0]], ["s1"], ["A", "B"])
    m2 = _m([[0.0, 1.0]], ["s1"], ["A", "B"])
    cons, _ = deconvolution_adapters.proportion_consensus([m1, m2])
    assert abs(cons.loc["s1", "A"] - 0.5) < 1e-9
    assert abs(cons.loc["s1", "B"] - 0.5) < 1e-9


def test_proportion_consensus_renormalizes_rows():
    # rows not on the simplex -> consensus renormalizes to sum 1
    m1 = _m([[2.0, 2.0]], ["s1"], ["A", "B"])
    m2 = _m([[1.0, 3.0]], ["s1"], ["A", "B"])
    cons, _ = deconvolution_adapters.proportion_consensus([m1, m2])
    assert abs(cons.loc["s1"].sum() - 1.0) < 1e-9
    assert abs(cons.loc["s1", "A"] - 0.375) < 1e-9  # mean [1.5,2.5] -> /4


def test_proportion_consensus_confidence_tracks_disagreement():
    # s1: members agree -> ~0 variance; s2: members disagree -> higher variance
    m1 = _m([[0.5, 0.5], [1.0, 0.0]], ["s1", "s2"], ["A", "B"])
    m2 = _m([[0.5, 0.5], [0.0, 1.0]], ["s1", "s2"], ["A", "B"])
    _, conf = deconvolution_adapters.proportion_consensus([m1, m2])
    assert abs(float(conf.loc["s1", "mean_member_variance"])) < 1e-9
    assert float(conf.loc["s2", "mean_member_variance"]) > float(conf.loc["s1", "mean_member_variance"])


def test_proportion_consensus_single_member_passthrough():
    m1 = _m([[0.7, 0.3]], ["s1"], ["A", "B"])
    cons, conf = deconvolution_adapters.proportion_consensus([m1])
    assert abs(cons.loc["s1", "A"] - 0.7) < 1e-9
    assert float(conf.loc["s1", "mean_member_variance"]) == 0.0
