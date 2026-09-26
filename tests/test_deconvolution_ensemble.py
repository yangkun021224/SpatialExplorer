"""Equal-weight deconvolution ensemble (prereg deconv_ensemble_20260923, O1 rule)."""

import numpy as np
import pandas as pd
import pytest

from spatial_explorer.core5.deconvolution_ensemble import equal_weight_ensemble, is_degenerate, normalise_proportions


def _m(rows, cols, index=None):
    return pd.DataFrame(rows, columns=cols, index=index or [f"s{i}" for i in range(len(rows))])


def test_average_of_row_normalised_matrices_over_shared_spots_and_union_of_types():
    a = _m([[2, 2], [1, 3], [3, 1]], ["T1", "T2"])                      # rows sum to 4
    b = _m([[1.0, 0.0, 0.0], [0.0, 0.5, 0.5]], ["T1", "T2", "T3"], index=["s0", "s1"])   # no s2
    out, prov = equal_weight_ensemble({"a": a, "b": b})
    assert list(out.index) == ["s0", "s1"] and list(out.columns) == ["T1", "T2", "T3"]
    np.testing.assert_allclose(out.loc["s0"].to_numpy(), [(0.5 + 1.0) / 2, (0.5 + 0.0) / 2, 0.0])
    np.testing.assert_allclose(out.loc["s1"].to_numpy(), [(0.25 + 0.0) / 2, (0.75 + 0.5) / 2, 0.25])
    np.testing.assert_allclose(out.sum(axis=1).to_numpy(), 1.0)
    assert prov["members"] == ["a", "b"] and prov["excluded"] == {}


def test_unassigned_is_dropped_before_normalising():
    p = normalise_proportions(_m([[1, 1, 2]], ["T1", "T2", "Unassigned"]))
    assert list(p.columns) == ["T1", "T2"]
    np.testing.assert_allclose(p.to_numpy(), [[0.5, 0.5]])


def test_degenerate_output_is_left_out():
    flat = _m([[0.5, 0.5]] * 4, ["T1", "T2"])                             # no spatial signal
    good = _m([[0.9, 0.1], [0.1, 0.9], [0.8, 0.2], [0.3, 0.7]], ["T1", "T2"])
    assert is_degenerate(normalise_proportions(flat)) and not is_degenerate(normalise_proportions(good))
    out, prov = equal_weight_ensemble({"flat": flat, "good": good})
    assert prov["members"] == ["good"] and prov["excluded"] == {"flat": "degenerate"}
    np.testing.assert_allclose(out.to_numpy(), normalise_proportions(good).to_numpy())


def test_nothing_usable_raises():
    with pytest.raises(ValueError):
        equal_weight_ensemble({"flat": _m([[0.5, 0.5]] * 3, ["T1", "T2"])})


# ---- the agent's deconvolution step runs the ensemble when SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS is set ----
import json

import anndata as ad


def _fake_adapter(tool, matrix, calls):
    def run(**kwargs):
        calls.append(tool)
        out_dir = kwargs["out_dir"]
        out_dir.mkdir(parents=True, exist_ok=True)
        csv = out_dir / "deconvolution_result.v1.csv"
        matrix.to_csv(csv)
        res = out_dir / "deconvolution_result.v1.json"
        res.write_text(json.dumps({"schema_version": "deconvolution_result.v1", "tool": tool, "output_csv": str(csv),
                                   "n_spots": int(matrix.shape[0]), "warnings": []}), encoding="utf-8")
        return res
    return run


def _failing_adapter(**kwargs):
    raise RuntimeError("R bridge timed out")


def _run_template(monkeypatch, tmp_path, selected, adapters, ensemble_env, plan=None, pinned=None):
    from spatial_explorer.agents.analyst_agent import AnalystAgent
    import spatial_explorer.core5.deconvolution_adapters as deconv_adapters

    h5 = tmp_path / "data" / "adata_cache.h5ad"
    h5.parent.mkdir(parents=True, exist_ok=True)
    spots = [f"s{i}" for i in range(4)]
    adata = ad.AnnData(np.ones((4, 3)), obs=pd.DataFrame(index=spots), var=pd.DataFrame(index=["G1", "G2", "G3"]))
    adata.write_h5ad(h5)
    ref = tmp_path / "reference.h5ad"
    ad.AnnData(np.ones((4, 3)), obs=pd.DataFrame({"celltype_subset": ["A", "A", "B", "B"]}, index=[f"c{i}" for i in range(4)]),
               var=pd.DataFrame(index=["G1", "G2", "G3"])).write_h5ad(ref)
    for name, fn in adapters.items():
        monkeypatch.setattr(deconv_adapters, name, fn)
    monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_REFERENCE_H5AD", str(ref))
    if ensemble_env is None:
        monkeypatch.delenv("SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS", raising=False)
    else:
        monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_ENSEMBLE_TOOLS", ensemble_env)
    if plan is None:                      # the single-tool path: switch the bundled default plan off
        monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_ENSEMBLE_PLAN", "off")
    elif plan == "default":               # nothing set: the O1 L2 plan bundled with the tool
        monkeypatch.delenv("SPATIAL_EXPLORER_DECONV_ENSEMBLE_PLAN", raising=False)
    if pinned is None:
        monkeypatch.delenv("SPATIAL_EXPLORER_DECONV_TOOL", raising=False)
    else:
        monkeypatch.setenv("SPATIAL_EXPLORER_DECONV_TOOL", pinned)
    ns = {"adata": adata, "ADATA_PATH": str(h5)}
    exec(compile(AnalystAgent._direct_deconvolution_template(selected), "<deconv_template>", "exec"), ns)
    return ns["adata"], tmp_path / "csv" / "cell_type_proportions.csv"


A = _m([[0.9, 0.1], [0.2, 0.8], [0.6, 0.4], [0.3, 0.7]], ["A", "B"])
B = _m([[0.7, 0.3], [0.4, 0.6], [0.5, 0.5], [0.1, 0.9]], ["A", "B"])


def test_template_combines_the_listed_tools_with_the_equal_weight_rule(monkeypatch, tmp_path):
    calls = []
    out, csv = _run_template(monkeypatch, tmp_path, ["tangram"], {
        "run_tangram_deconvolution_adapter": _fake_adapter("tangram", A, calls),
        "run_rctd_deconvolution_adapter": _fake_adapter("rctd", B, calls),
    }, "rctd,tangram")
    assert calls == ["rctd", "tangram"]
    want, _ = equal_weight_ensemble({"rctd": B, "tangram": A})
    got = pd.read_csv(csv, index_col=0)
    np.testing.assert_allclose(got.to_numpy(), want.to_numpy())
    info = out.uns["deconvolution_adapter"]
    assert info["tool"] == "ensemble:rctd+tangram" and info["mode"] == "equal_weight_ensemble"


def test_a_failing_member_is_left_out_and_the_rest_still_combine(monkeypatch, tmp_path, capsys):
    calls = []
    out, csv = _run_template(monkeypatch, tmp_path, ["tangram"], {
        "run_tangram_deconvolution_adapter": _fake_adapter("tangram", A, calls),
        "run_rctd_deconvolution_adapter": _failing_adapter,
    }, "rctd,tangram")
    assert "DECONVOLUTION_ENSEMBLE_MEMBER_FAILED: rctd" in capsys.readouterr().out
    np.testing.assert_allclose(pd.read_csv(csv, index_col=0).to_numpy(), normalise_proportions(A).to_numpy())
    assert out.uns["deconvolution_adapter"]["tool"] == "ensemble:tangram"


def test_an_unknown_name_is_skipped_not_run_as_the_default_tool(monkeypatch, tmp_path, capsys):
    calls = []
    _run_template(monkeypatch, tmp_path, ["tangram"], {
        "run_tangram_deconvolution_adapter": _fake_adapter("tangram", A, calls),
        "run_spatialdwls_deconvolution_adapter": _fake_adapter("spatialdwls", B, calls),
    }, "tangram,not_a_tool")
    assert calls == ["tangram"]
    assert "DECONVOLUTION_ENSEMBLE_SKIPPED_TOOL: not_a_tool" in capsys.readouterr().out


def test_without_the_variable_only_the_selected_tool_runs(monkeypatch, tmp_path):
    calls = []
    out, csv = _run_template(monkeypatch, tmp_path, ["tangram"], {
        "run_tangram_deconvolution_adapter": _fake_adapter("tangram", A, calls),
        "run_rctd_deconvolution_adapter": _fake_adapter("rctd", B, calls),
    }, None)
    assert calls == ["tangram"]
    assert out.uns["deconvolution_adapter"]["tool"] == "tangram"
    np.testing.assert_allclose(pd.read_csv(csv, index_col=0).to_numpy(), A.to_numpy())


# ---- benchmark scoring reads the delivered ensemble, not a member (members stay in the bridge dir) ----
def _bridge_result(root, name, matrix, tool=None):
    d = root / "csv" / "deconvolution_adapter_bridge" / name
    d.mkdir(parents=True, exist_ok=True)
    matrix.to_csv(d / "deconvolution_result.v1.csv")
    (d / "deconvolution_result.v1.json").write_text(json.dumps({"tool": tool or name}), encoding="utf-8")


def test_spatialbenchmarking_scoring_uses_only_the_ensemble_when_present(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_spatialbenchmarking_deconv_metric

    density = _m([[3, 1], [1, 3], [2, 2], [0, 4]], ["A", "B"])
    a = ad.AnnData(np.ones((4, 2)), obs=pd.DataFrame(index=list(density.index)), var=pd.DataFrame(index=["G1", "G2"]))
    a.uns["density"] = density
    h5 = tmp_path / "cache.h5ad"
    a.write_h5ad(h5)
    ens, _ = equal_weight_ensemble({"cell2location": A, "rctd": B})
    _bridge_result(tmp_path, "cell2location", A)
    _bridge_result(tmp_path, "rctd", B)
    _bridge_result(tmp_path, "ensemble", ens, tool="ensemble:cell2location+rctd")
    _, records = compute_spatialbenchmarking_deconv_metric(h5, tmp_path)
    assert {r["agent_method"] for r in records} == {"ensemble:cell2location+rctd"}
    assert sorted(r["metric"] for r in records) == ["JSD", "PCC", "RMSE", "SSIM"]


def test_spatialbenchmarking_scoring_without_an_ensemble_is_unchanged(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_spatialbenchmarking_deconv_metric

    density = _m([[3, 1], [1, 3], [2, 2], [0, 4]], ["A", "B"])
    a = ad.AnnData(np.ones((4, 2)), obs=pd.DataFrame(index=list(density.index)), var=pd.DataFrame(index=["G1", "G2"]))
    a.uns["density"] = density
    h5 = tmp_path / "cache.h5ad"
    a.write_h5ad(h5)
    _bridge_result(tmp_path, "rctd", B)
    _, records = compute_spatialbenchmarking_deconv_metric(h5, tmp_path)
    assert {r["agent_method"] for r in records} == {"rctd"}



def test_the_bundled_l2_plan_is_the_default(monkeypatch, tmp_path, capsys):
    """Adopted 2026-09-25 by the user's decision (prereg deconv_ensemble, L2): RCTD + SpatialDWLS, equal weight."""
    calls = []
    out, csv = _run_template(monkeypatch, tmp_path, ["spatialdwls"], {
        "run_rctd_deconvolution_adapter": _fake_adapter("rctd", B, calls),
        "run_spatialdwls_deconvolution_adapter": _fake_adapter("spatialdwls", A, calls),
    }, None, plan="default")
    assert "DECONV_ENSEMBLE_PLAN: tools=rctd,spatialdwls" in capsys.readouterr().out
    assert calls == ["rctd", "spatialdwls"]
    want, _ = equal_weight_ensemble({"rctd": B, "spatialdwls": A})
    np.testing.assert_allclose(pd.read_csv(csv, index_col=0).to_numpy(), want.to_numpy())
    assert out.uns["deconvolution_adapter"]["tool"] == "ensemble:rctd+spatialdwls"


def test_a_pinned_single_tool_skips_the_default_plan(monkeypatch, tmp_path):
    """The benchmark lanes pin one tool per run; the default plan must never turn them into an ensemble."""
    calls = []
    out, _ = _run_template(monkeypatch, tmp_path, ["tangram"], {
        "run_tangram_deconvolution_adapter": _fake_adapter("tangram", A, calls),
        "run_rctd_deconvolution_adapter": _fake_adapter("rctd", B, calls),
    }, None, plan="default", pinned="tangram")
    assert calls == ["tangram"]
    assert out.uns["deconvolution_adapter"]["tool"] == "tangram"


def test_an_explicit_tool_list_wins_over_the_default_plan(monkeypatch, tmp_path):
    calls = []
    _run_template(monkeypatch, tmp_path, ["tangram"], {
        "run_tangram_deconvolution_adapter": _fake_adapter("tangram", A, calls),
        "run_rctd_deconvolution_adapter": _fake_adapter("rctd", B, calls),
    }, "tangram,rctd", plan="default")
    assert calls == ["tangram", "rctd"]
