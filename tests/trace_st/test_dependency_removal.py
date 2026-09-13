"""The three external-truth dependencies, and whether the code actually removed them.

Each test here names a dependency and fails if it is still load-bearing. They are
written against behaviour, not implementation: a test that asserts a function
exists would have passed on the branch where the platform filter was dead code.
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

from spatial_explorer.agents.analyst_agent import AnalystAgent
from trace_st.routing.tool_pool import (
    ToolProfile,
    applicable,
    profiles_from_registry,
    select_tool_pool,
)

REGISTRY = Path("src/spatial_explorer/tool_registry/tools.json")

# The measured cost table the analyst routes on. Copied here rather than imported
# so a change to it shows up as a test edit rather than a silent drift.
COSTS = {
    "graphst": 20, "stagate": 30, "banksy": 40, "sedr": 29, "cellcharter": 33,
    "spagcn": 55, "spatialpca": 432, "bayesspace": 797, "deepst": 114,
    "bass": 206, "adept": 251, "mender": 60, "spaceflow": 90, "novae": 60,
    "stlearn": 60, "ccst": 90, "const": 90, "spatialmgcn": 90, "spacel": 120,
    "precast": 300,
}


@pytest.fixture(scope="module")
def profiles():
    entries = json.loads(REGISTRY.read_text())
    tools = entries.get("tools", entries)
    return profiles_from_registry(
        {"tools": [e for e in tools if (e.get("tool_id") or e.get("id")) in COSTS]},
        measured_costs=COSTS,
    )


# ── dependency ①: the pool was five names a human wrote down ──────────────


def test_the_platform_declaration_is_actually_read(profiles):
    """The filter read `entry["platforms"]`, which no registry entry carries.

    An empty platform tuple means "declares no restriction", so reading the wrong
    key made every tool pass every platform and the derivation was decorative.
    This asserts the declarations arrive, which is the thing that was broken.
    """
    declared = {p.tool_id: p.platforms for p in profiles if p.platforms}
    assert declared, "no tool carried a platform declaration -- the filter is dead again"
    assert "visium" in declared["graphst"]
    assert "merfish" not in declared["graphst"]


def test_a_tool_is_excluded_on_a_platform_it_does_not_declare(profiles):
    by_id = {p.tool_id: p for p in profiles}
    ok, why = applicable(by_id["graphst"], platform="merfish", n_obs=4000,
                         has_he_image=False, has_reference_scrna=False)
    assert ok is False
    assert "merfish" in why


def test_the_pool_changes_with_the_platform(profiles):
    """Different platforms must yield different pools, or nothing was derived."""
    visium = set(select_tool_pool(profiles, platform="visium", n_obs=3611,
                                  n_vars=20000, has_he_image=True, has_gpu=False,
                                  budget=5, verified_on_this_machine=set(COSTS)))
    merfish = set(select_tool_pool(profiles, platform="merfish", n_obs=4000,
                                   n_vars=500, has_he_image=False, has_gpu=False,
                                   budget=5, verified_on_this_machine=set(COSTS)))
    assert visium != merfish
    assert "graphst" in visium and "graphst" not in merfish


def test_the_profile_has_nowhere_to_hide_a_quality_score():
    """Selection by expected accuracy is not available: |rho| < 0.12 within a slice.

    A field named for accuracy would let that judgement back into a decision that
    has to be made without labels, so the dataclass must not have one.
    """
    fields = set(ToolProfile.__dataclass_fields__)
    for banned in ("ari", "score", "accuracy", "rank", "quality", "prior"):
        assert not any(banned in f.lower() for f in fields), f"{banned} in {fields}"


def test_registry_coverage_is_reported_not_assumed():
    """Only a minority of entries declare requirements; the claim must match.

    If this count rises, the honest description of the mechanism changes with it,
    so the number is pinned rather than left implicit.
    """
    entries = json.loads(REGISTRY.read_text())
    tools = entries.get("tools", entries)
    declared = sum(
        1 for e in tools
        if (e.get("data_feature_match") or {}).get("platform_compatibility")
    )
    assert 0 < declared < len(tools), (
        f"{declared}/{len(tools)} entries declare a platform -- "
        "the 'derived per platform' claim only covers those"
    )


# ── dependency ②: one tool was picked, and picking has a ceiling ──────────


def test_every_tool_runs_at_every_rung_of_the_ladder():
    code = AnalystAgent._compose_verified_direct_tool_sequence(
        [("graphst", "n_clusters = 7\nadata.obs['graphst_domains'] = 'a'"),
         ("stagate", "n_clusters = 7\nadata.obs['stagate_domains'] = 'b'")],
        ladder=[6, 7, 8],
    )
    ast.parse(code)
    assert "_ladder_ks = [6, 7, 8]" in code
    assert code.count("for _rung_k in _ladder_ks:") == 2, "each tool needs its own loop"


def test_the_estimated_ladder_is_used_verbatim():
    """Recomputing {k-1, k, k+1} here would undo the gap curve's own width."""
    code = AnalystAgent._compose_verified_direct_tool_sequence(
        [("graphst", "n_clusters = 7\nadata.obs['graphst_domains'] = 'a'"),
         ("stagate", "n_clusters = 7\nadata.obs['stagate_domains'] = 'b'")],
        ladder=[5, 6, 7, 8, 9],
    )
    assert "_ladder_ks = [5, 6, 7, 8, 9]" in code


def test_the_partitions_are_pooled_rather_than_one_being_chosen():
    code = AnalystAgent._compose_verified_direct_tool_sequence(
        [("graphst", "n_clusters = 7\nadata.obs['graphst_domains'] = 'a'"),
         ("stagate", "n_clusters = 7\nadata.obs['stagate_domains'] = 'b'")],
        ladder=[6, 7, 8],
    )
    assert "_ladder_partitions.append" in code
    assert "consensus_domains" in code
    assert "CONSENSUS_DOMAINS" in code


def test_two_partitions_are_refused():
    """With two, the consensus averages two correlated errors: 0.481 vs 0.508."""
    code = AnalystAgent._compose_verified_direct_tool_sequence(
        [("graphst", "n_clusters = 7\nadata.obs['graphst_domains'] = 'a'")],
        ladder=[6, 7, 8],
    )
    assert "len(_cons_parts) >= 3" in code


# ── dependency ③: tau = 0.0226 was fitted on labelled data ────────────────


def test_the_rank_veto_needs_no_calibration_set():
    """Its false-pass rate is 1/(n_null+1) by exchangeability, not by fitting."""
    from spatial_explorer.agent_runtime.rank_veto import DEFAULT_N_NULL

    assert abs(1.0 / (DEFAULT_N_NULL + 1) - 0.047619) < 1e-5


def test_the_fitted_threshold_module_was_not_imported():
    """calibration/fitting.py sets 0.433/0.667 from six invented numbers.

    TRACE-ST labels it `prototype_frozen_fixture` and says it "constitutes no
    scientific conclusion". It must not reach this codebase.
    """
    assert not Path("src/trace_st/calibration/fitting.py").exists()


def test_the_route_scorer_was_not_imported():
    """route_selection.py carries a hardcoded pool with hardcoded scores.

    It is the thing tool_pool.py replaces, not a second copy of it.
    """
    assert not Path("src/trace_st/route_selection.py").exists()


# ── the invariant that keeps the consensus from being silently skipped ────


def test_every_costed_tool_has_a_template_that_can_run_here():
    """The cost table doubles as the candidate set the pool is derived from.

    Upstream reaches tools without an in-process template through a subprocess
    into another conda env; CROSS_ENV_TOOL_ENVS is empty here, so a costed tool
    with no template contributes no partition. Copying the upstream table gave a
    derived starmap pool of five tools where four had no template -- one
    partition survived, and the consensus (which refuses fewer than three) would
    have been skipped on every slice while the log still reported a derived pool.
    """
    missing = [t for t in AnalystAgent._TOOL_COST_SECONDS
               if not AnalystAgent._verified_direct_tool_code(t)]
    assert not missing, (
        f"costed but not runnable here: {missing} -- either add the template or "
        "drop it from _TOOL_COST_SECONDS, or the consensus goes quiet"
    )


def test_every_costed_tool_declares_an_output_column():
    """Without a registered column the ladder loop cannot collect its partition."""
    missing = [t for t in AnalystAgent._TOOL_COST_SECONDS
               if t not in AnalystAgent._DIRECT_TOOL_OUTPUT_COLUMNS]
    assert not missing, f"no output column registered for {missing}"


@pytest.mark.parametrize("platform,n_obs,n_vars,he", [
    ("visium", 3611, 33538, True),
    ("merfish", 4000, 500, False),
    ("starmap", 1207, 166, False),
    ("stereo_seq", 8000, 20000, False),
])
def test_each_platform_pool_can_still_reach_three_partitions(platform, n_obs, n_vars, he):
    """Three rungs times the runnable tools must clear the consensus minimum."""

    class Ctx:
        pass

    ctx = Ctx()
    ctx.platform, ctx.n_obs, ctx.n_vars, ctx.has_he_image = platform, n_obs, n_vars, he
    pool = AnalystAgent._fallback_verified_direct_tools(ctx)
    runnable = [t for t in pool if AnalystAgent._verified_direct_tool_code(t)]
    assert len(runnable) * 3 >= 3, f"{platform}: pool {pool} leaves {runnable}"


# ── the blind claim has to be checkable from the run's own artifacts ──────


def test_the_provenance_is_omitted_until_it_is_set():
    """An empty dict would read as 'recorded, and K came from nowhere'."""
    from spatial_explorer.agents.orchestrator import AnalysisReport

    r = AnalysisReport(plan_type="x", total_steps=0, completed_steps=0, failed_steps=0)
    assert "domain_count_provenance" not in r.to_dict()
    r.domain_count_provenance = {"n_classes": 4, "source": "gap_statistic",
                                 "ladder": [3, 4, 5], "estimate": None}
    assert r.to_dict()["domain_count_provenance"]["source"] == "gap_statistic"


def test_provenance_is_recorded_even_when_the_estimator_did_not_run():
    """Recording only on the gap branch would leave the GT runs indistinguishable.

    The point of the field is to separate "K came from the sample" from "K came
    from the annotation", so the assignment must sit outside every `if` that
    tests the estimate. Asserted on the syntax tree because the alternative is
    to boot an orchestrator.
    """
    src = Path("src/spatial_explorer/agents/orchestrator.py").read_text()
    tree = ast.parse(src)

    def guarded_by_estimate(node, chain):
        for parent in chain:
            if isinstance(parent, ast.If) and "estimate" in ast.dump(parent.test):
                return True
        return False

    found = []

    def walk(node, chain):
        for child in ast.iter_child_nodes(node):
            if (isinstance(child, ast.Assign)
                    and any(isinstance(t, ast.Attribute)
                            and t.attr == "domain_count_provenance"
                            for t in child.targets)):
                found.append(guarded_by_estimate(child, chain))
            walk(child, chain + [child])

    walk(tree, [])
    assert found, "nothing assigns report.domain_count_provenance"
    assert not any(found), "provenance recorded only when the estimator fired"


# ── the consensus must decline, not OOM, when it cannot fit ──────────────


def _run_consensus_lines(n_obs: int, n_parts: int = 3) -> str:
    """Execute just the consensus block against a stub adata, capture its print."""
    import io
    import contextlib

    import pandas as pd

    code = "\n".join(AnalystAgent._consensus_domain_lines())

    class _Obs(dict):
        pass

    class _Adata:
        def __init__(self, n):
            self.n_obs = n
            self.obs = _Obs()
            self.obs_names = pd.RangeIndex(n)

    part = pd.Series(["a"] * n_obs)
    ns = {
        "adata": _Adata(n_obs),
        "_ladder_partitions": [part] * n_parts,
        "_ladder_centre": 3,
        "_ladder_ks": [3, 4, 5],
        "_direct_success_cols": ["graphst_domains"],
    }
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        exec(compile(code, "<consensus>", "exec"), ns)
    return buf.getvalue()


def test_the_consensus_declines_instead_of_exhausting_memory():
    """Dense n x n at 200k observations is 160 GB; the OOM would land mid-step,
    after every tool had already run, and take the whole batch with it."""
    out = _run_consensus_lines(200_000)
    assert "CONSENSUS_SKIPPED" in out, out
    assert "MemoryError" in out and "GB" in out, out


def test_the_guard_does_not_fire_at_the_sizes_we_actually_run():
    """3611 spots needs ~0.16 GB. A guard that also refused these would be a
    silent regression dressed as safety."""
    out = _run_consensus_lines(3611)
    assert "MemoryError" not in out, out
    assert "CONSENSUS_DOMAINS: from 3 partitions" in out, out


def test_the_consensus_reports_a_cut_that_did_not_split():
    """maxclust returns AT MOST k, not exactly k.

    complete linkage on this co-association returned ONE cluster of all 3611
    spots and scored a perfect 1.0000 against itself across runs -- stability
    bought by not splitting. A minimum-cluster-size check misses that, because a
    single cluster has a large minimum. The count is the test, and it has to be
    said out loud rather than left in the column for someone to notice.
    """
    code = "\n".join(AnalystAgent._consensus_domain_lines())
    assert "CONSENSUS_DEGENERATE" in code
    assert "_cn_got != _ck" in code
