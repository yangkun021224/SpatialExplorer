"""SVG rank merge (prereg svg_ensemble_20260923, O2): the rule, the agent's SVG step, and which result is scored."""

import json

import anndata as ad
import numpy as np
import pandas as pd

from spatial_explorer.core5.svg_ensemble import rank_average, tool_scores

GENES = [f"g{i}" for i in range(6)]


def _sparkx_table(pvals):
    return pd.DataFrame({"feature_name": GENES, "gene": GENES, "adjustedPval": pvals, "score": -np.log10(pvals)})


def _moran_table(stat):
    return pd.DataFrame({"feature_name": GENES, "gene": GENES, "I": stat, "score": stat})


SPX = _sparkx_table([1e-9, 1e-6, 1e-3, 0.2, 0.5, 0.9])      # g0 most spatial
MOR = _moran_table([0.1, 0.9, 0.5, 0.3, 0.2, 0.0])           # g1 most spatial


def test_scores_follow_the_benchmark_direction_and_unscored_genes_rank_last():
    s = tool_scores("sparkx", _sparkx_table([1e-9, np.nan, 1e-3, 0.2, 0.5, 0.9]))
    assert s.idxmax() == "g0" and s.idxmin() == "g1"   # NaN p -> 1 (benchmark rule), below every scored gene


def test_rank_average_is_the_mean_rank_percentile():
    merged = rank_average({"sparkx": tool_scores("sparkx", SPX), "moran_i": tool_scores("moran_i", MOR)})
    want = (tool_scores("sparkx", SPX).rank(pct=True) + tool_scores("moran_i", MOR).rank(pct=True)) / 2
    pd.testing.assert_series_equal(merged, want.loc[sorted(GENES)], check_names=False)


# ---- the agent's SVG step ----
def _fake_svg_adapter(tables, calls, fail=()):
    def run(tool_id, h5ad_path, out_dir, **kwargs):
        calls.append(tool_id)
        if tool_id in fail:
            raise RuntimeError("R bridge timed out")
        out_dir.mkdir(parents=True, exist_ok=True)
        csv = out_dir / f"{tool_id}.csv"
        tables[tool_id].to_csv(csv, index=False)
        res = out_dir / "svg_result.json"
        res.write_text(json.dumps({"tool": tool_id, "output_csv": str(csv), "n_genes_ranked": 6}), encoding="utf-8")
        return res
    return run


def _run_svg_template(monkeypatch, tmp_path, selected, ensemble_env, fail=(), plan=None, platform=None):
    from spatial_explorer.agents.analyst_agent import AnalystAgent
    import spatial_explorer.core5.svg_adapters as svg_adapters

    h5 = tmp_path / "data" / "adata_cache.h5ad"
    h5.parent.mkdir(parents=True, exist_ok=True)
    a = ad.AnnData(np.ones((5, 6)), obs=pd.DataFrame(index=[f"s{i}" for i in range(5)]), var=pd.DataFrame(index=GENES))
    a.obsm["spatial"] = np.arange(10, dtype=float).reshape(5, 2)
    calls = []
    monkeypatch.setattr(svg_adapters, "run_svg_adapter", _fake_svg_adapter({"sparkx": SPX, "moran_i": MOR}, calls, fail))
    if ensemble_env is None:
        monkeypatch.delenv("SPATIAL_EXPLORER_SVG_ENSEMBLE_TOOLS", raising=False)
    else:
        monkeypatch.setenv("SPATIAL_EXPLORER_SVG_ENSEMBLE_TOOLS", ensemble_env)
    if platform is not None:
        a.uns["spatial_metadata"] = {"platform": platform}
    monkeypatch.delenv("SPATIAL_EXPLORER_SVG_TOOL", raising=False)
    if plan is None:                      # the single-tool path: switch the bundled default plan off
        monkeypatch.setenv("SPATIAL_EXPLORER_SVG_ENSEMBLE_PLAN", "off")
    elif plan == "default":               # nothing set: the adopted O2 R3 plan bundled with the tool
        monkeypatch.delenv("SPATIAL_EXPLORER_SVG_ENSEMBLE_PLAN", raising=False)
    else:
        plan_file = tmp_path / "svg_plan.json"
        plan_file.write_text(json.dumps(plan), encoding="utf-8")
        monkeypatch.setenv("SPATIAL_EXPLORER_SVG_ENSEMBLE_PLAN", str(plan_file))
    ns = {"adata": a, "ADATA_PATH": str(h5)}
    exec(compile(AnalystAgent._direct_svg_template(selected), "<svg_template>", "exec"), ns)
    return ns["adata"], pd.read_csv(tmp_path / "csv" / "spatial_variable_genes.csv"), calls


def test_template_merges_the_listed_tools(monkeypatch, tmp_path):
    out, ranked, calls = _run_svg_template(monkeypatch, tmp_path, ["sparkx"], "sparkx,moran_i")
    assert calls == ["sparkx", "moran_i"]
    want = rank_average({"sparkx": tool_scores("sparkx", SPX), "moran_i": tool_scores("moran_i", MOR)})
    got = ranked.set_index("feature_name")["score"]
    np.testing.assert_allclose(got.loc[want.index].to_numpy(), want.to_numpy())
    assert out.uns["spatial_variable_genes_adapter"]["tool"] == "ensemble:sparkx+moran_i"
    assert (tmp_path / "csv" / "svg_adapter_bridge" / "ensemble" / "ensemble.csv").exists()


def test_a_failing_member_is_left_out(monkeypatch, tmp_path, capsys):
    out, ranked, _ = _run_svg_template(monkeypatch, tmp_path, ["sparkx"], "sparkx,moran_i", fail=("moran_i",))
    assert "SVG_ENSEMBLE_MEMBER_FAILED: moran_i" in capsys.readouterr().out
    assert out.uns["spatial_variable_genes_adapter"]["tool"] == "ensemble:sparkx"
    assert ranked["feature_name"].iloc[0] == "g0"


def test_without_the_variable_only_the_first_selected_tool_runs(monkeypatch, tmp_path):
    out, ranked, calls = _run_svg_template(monkeypatch, tmp_path, ["moran_i", "sparkx"], None)
    assert calls == ["moran_i"]
    assert out.uns["spatial_variable_genes_adapter"]["tool"] == "moran_i"
    assert ranked["gene"].iloc[0] == "g1"


# ---- benchmark scoring ----
def test_simulation_scoring_uses_only_the_merged_ranking_when_present(tmp_path):
    from spatial_explorer.agent_runtime.core8_figures import compute_svg_simulation_metric

    genes = [f"g{i}" for i in range(12)]                        # the scorer needs >= 10 genes
    rng = np.random.default_rng(0)
    bridge = tmp_path / "csv" / "svg_adapter_bridge"
    for tool, col, vals in (("sparkx", "adjustedPval", rng.uniform(1e-9, 1, 12)), ("moran_i", "I", rng.uniform(0, 1, 12))):
        (bridge / tool).mkdir(parents=True)
        pd.DataFrame({"feature_name": genes, "gene": genes, col: vals, "score": vals}).to_csv(bridge / tool / f"{tool}.csv", index=False)
    (bridge / "ensemble").mkdir()
    pd.DataFrame({"feature_name": genes, "gene": genes, "score": rng.uniform(0, 1, 12)}).to_csv(bridge / "ensemble" / "ensemble.csv", index=False)
    (bridge / "ensemble" / "ensemble_svg_result.v1.json").write_text(json.dumps({"tool": "ensemble:sparkx+moran_i"}), encoding="utf-8")
    a = ad.AnnData(np.ones((3, 12)), obs=pd.DataFrame(index=["s0", "s1", "s2"]),
                   var=pd.DataFrame({"gene": [f"b{i // 3}" for i in range(12)], "spatial_var": [1.0, 0.5, 0.0] * 4}, index=genes))
    h5 = tmp_path / "truth.h5ad"
    a.write_h5ad(h5)
    _, records = compute_svg_simulation_metric(h5, tmp_path)
    assert {r["agent_method"] for r in records} == {"ensemble:sparkx+moran_i"}
    assert sorted(r["metric"] for r in records) == ["Kendall", "auPRC"]
    (bridge / "ensemble" / "ensemble.csv").unlink()           # no merge -> every tool is scored, as before
    _, records = compute_svg_simulation_metric(h5, tmp_path)
    assert {r["agent_method"] for r in records} == {"moran_i", "sparkx"}


# ---- the Core8 result contract reports the delivered merge, not a member ----
def test_result_contract_prefers_the_ensemble_and_accepts_the_merged_svg_result(monkeypatch, tmp_path):
    from spatial_explorer.core8_result_contract import _FUNCTION_SPECS, _candidate_result_paths, _parse_json_backed_result

    _run_svg_template(monkeypatch, tmp_path, ["moran_i"], "sparkx,moran_i")
    for tool in ("sparkx", "moran_i"):   # members' own contract-shaped results, as the real adapters write them
        (tmp_path / "csv" / "svg_adapter_bridge" / tool / f"{tool}_svg_result.v1.json").write_text(
            json.dumps({"schema_version": "svg_result.v1", "tool": tool, "output_csv": "x.csv", "n_genes_ranked": 6}),
            encoding="utf-8")
    paths = [p for p in _candidate_result_paths(tmp_path, _FUNCTION_SPECS["spatial_variable_genes"]) if p.exists()]
    assert paths[0].parent.name == "ensemble"          # although moran_i is the spec's fixed primary path
    result = _parse_json_backed_result("spatial_variable_genes", paths[0], expected_status="completed")
    assert result.tool == "ensemble:sparkx+moran_i"


# ---- deployed R3: the tool list follows the dataset's platform ----

PLAN = {"global": ["sparkx"], "by_platform": {"visium": ["sparkx", "moran_i"]}}


def test_plan_picks_the_platform_list_and_falls_back_to_global():
    from spatial_explorer.core5.svg_ensemble import plan_tools

    assert plan_tools(PLAN, "10x_visium") == (["sparkx", "moran_i"], "platform:visium")   # canonicalised
    assert plan_tools(PLAN, "merfish") == (["sparkx"], "global")
    assert plan_tools(PLAN, None) == (["sparkx"], "global")


def test_template_runs_the_platform_list_from_the_plan(monkeypatch, tmp_path, capsys):
    out, _, calls = _run_svg_template(monkeypatch, tmp_path, ["sparkx"], None, plan=PLAN, platform="visium")
    assert calls == ["sparkx", "moran_i"]
    assert "SVG_ENSEMBLE_PLAN: basis=platform:visium" in capsys.readouterr().out
    assert out.uns["spatial_variable_genes_adapter"]["tool"] == "ensemble:sparkx+moran_i"


def test_template_uses_the_global_list_for_a_platform_the_plan_lacks(monkeypatch, tmp_path):
    out, _, calls = _run_svg_template(monkeypatch, tmp_path, ["moran_i"], None, plan=PLAN, platform="merfish")
    assert calls == ["sparkx"]
    assert out.uns["spatial_variable_genes_adapter"]["tool"] == "ensemble:sparkx"


def test_an_explicit_tool_list_wins_over_the_plan(monkeypatch, tmp_path):
    _, _, calls = _run_svg_template(monkeypatch, tmp_path, ["sparkx"], "moran_i", plan=PLAN, platform="visium")
    assert calls == ["moran_i"]


def test_the_bundled_r3_plan_is_the_default(monkeypatch, tmp_path, capsys):
    import json as _json

    from spatial_explorer.resources import bundled_resource

    bundled = _json.loads(bundled_resource("svg", "ensemble_plan_o2_r3.json").read_text())
    assert bundled["by_platform"]["visium"] == ["sparkx", "spanve"]
    _, _, calls = _run_svg_template(monkeypatch, tmp_path, ["moran_i"], None, plan="default", platform="visium")
    assert calls == ["sparkx", "spanve"]                  # spanve has no fake table here, so it is left out
    assert "SVG_ENSEMBLE_PLAN: basis=platform:visium tools=sparkx,spanve" in capsys.readouterr().out


def test_a_pinned_single_tool_skips_the_default_plan(monkeypatch, tmp_path):
    from spatial_explorer.agents.analyst_agent import AnalystAgent
    import spatial_explorer.core5.svg_adapters as svg_adapters

    h5 = tmp_path / "data" / "adata_cache.h5ad"
    h5.parent.mkdir(parents=True, exist_ok=True)
    a = ad.AnnData(np.ones((5, 6)), obs=pd.DataFrame(index=[f"s{i}" for i in range(5)]), var=pd.DataFrame(index=GENES))
    a.obsm["spatial"] = np.arange(10, dtype=float).reshape(5, 2)
    a.uns["spatial_metadata"] = {"platform": "visium"}
    calls = []
    monkeypatch.setattr(svg_adapters, "run_svg_adapter", _fake_svg_adapter({"sparkx": SPX, "moran_i": MOR}, calls, ()))
    monkeypatch.delenv("SPATIAL_EXPLORER_SVG_ENSEMBLE_TOOLS", raising=False)
    monkeypatch.delenv("SPATIAL_EXPLORER_SVG_ENSEMBLE_PLAN", raising=False)
    monkeypatch.setenv("SPATIAL_EXPLORER_SVG_TOOL", "moran_i")       # how the benchmark lanes pin one tool
    ns = {"adata": a, "ADATA_PATH": str(h5)}
    exec(compile(AnalystAgent._direct_svg_template(["sparkx"]), "<svg_template>", "exec"), ns)
    assert calls == ["moran_i"]
