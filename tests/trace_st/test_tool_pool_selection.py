"""The pool is derived from the data, not read from a per-platform list.

The Visium pool was five names written into the adapter. Two things are wrong
with that. The names were chosen partly by what happened to run at the time and
partly by ARI measured on this project's own eight slices, which is the
selection leak the protocol exists to prevent; and a hardcoded list cannot say
anything at all about a platform nobody has run.

Selection is legitimate when the criterion is a checkable fact about the data
and the tool -- does this tool support this platform, does the data meet the
spot count the tool's own publication states, is the hardware it needs present.
It is not legitimate when the criterion is expected accuracy: no truth-free
criterion ranks tool quality, measured at |rho| < 0.12 within a slice, so a rule
that picks "the tools that will do well here" is using a signal that does not
exist.

Where applicability leaves more tools than the budget allows, the tiebreak has
to be stated in advance and must not consult any dataset's scores. Method-family
diversity comes first -- the measured gain comes from diversity rather than
individual strength -- and cost breaks ties inside a family.
"""

import pytest

from trace_st.routing.tool_pool import (
    ToolProfile,
    select_tool_pool,
)


def _profile(tool_id, family, cost, *, platforms=("visium",), min_spots=0,
             max_spots=10**9, needs_image=False, needs_gpu=False, needs_reference=False):
    return ToolProfile(
        tool_id=tool_id, family=family, cost_seconds=cost, platforms=tuple(platforms),
        min_spots=min_spots, max_spots=max_spots, requires_he_image=needs_image,
        requires_gpu=needs_gpu, requires_reference_scrna=needs_reference,
    )


CANDIDATES = [
    _profile("graphst", "graph_contrastive", 20, min_spots=1000, max_spots=25000),
    _profile("stagate", "graph_attention", 30, min_spots=1000, max_spots=20000),
    _profile("banksy", "neighborhood_augmentation", 40, min_spots=300),
    _profile("spagcn", "histology_gcn", 55, min_spots=500, max_spots=20000, needs_image=True),
    _profile("bayesspace", "bayesian_mrf", 797, min_spots=300),
    _profile("spatialpca", "spatial_dimension_reduction", 432, min_spots=300),
    _profile("ccst", "graph_contrastive", 90, min_spots=1000, max_spots=50000),
    _profile("novae", "foundation_model", 60, min_spots=500, max_spots=200000),
]


def test_a_tool_whose_spot_range_excludes_the_data_is_dropped():
    """The bound is the tool's own published requirement, not our judgement."""
    pool = select_tool_pool(CANDIDATES, platform="visium", n_obs=400, budget=8)
    assert "graphst" not in pool, "graphst declares min_spots=1000 and the slice has 400"
    assert "banksy" in pool, "banksy declares min_spots=300"


def test_a_tool_needing_an_image_is_dropped_when_there_is_none():
    without = select_tool_pool(CANDIDATES, platform="visium", n_obs=5000,
                               has_he_image=False, budget=8)
    with_image = select_tool_pool(CANDIDATES, platform="visium", n_obs=5000,
                                  has_he_image=True, budget=8)
    assert "spagcn" not in without
    assert "spagcn" in with_image


def test_a_gpu_flag_costs_priority_when_there_is_no_gpu():
    """Superseded an earlier assertion that the flag excluded the tool outright.

    That version was wrong in a way real data exposed: it dropped four tools
    from a CPU machine that had just run all four. The flag now changes where a
    tool sits in the order, not whether it is there.
    """
    candidates = CANDIDATES + [_profile("gpu_only", "deep", 1, needs_gpu=True)]
    without_gpu = select_tool_pool(candidates, platform="visium", n_obs=5000,
                                   has_gpu=False, budget=9)
    with_gpu = select_tool_pool(candidates, platform="visium", n_obs=5000,
                                has_gpu=True, budget=9)
    assert "gpu_only" in without_gpu and "gpu_only" in with_gpu
    # cheapest of all at 1s, so with a GPU it leads; without one it is demoted
    assert with_gpu.index("gpu_only") < without_gpu.index("gpu_only")


def test_a_tool_that_does_not_support_the_platform_is_dropped():
    candidates = CANDIDATES + [_profile("visium_only", "x", 10, platforms=("visium",))]
    assert "visium_only" not in select_tool_pool(candidates, platform="merfish",
                                                 n_obs=5000, budget=9)


def test_the_budget_is_filled_one_family_at_a_time():
    """Diversity first: the measured gain comes from spanning method families.

    graphst and ccst share a family, so a budget of three must not spend two of
    its places there while another family goes unrepresented.
    """
    pool = select_tool_pool(CANDIDATES, platform="visium", n_obs=5000,
                            has_he_image=True, budget=3)
    families = {c.family for c in CANDIDATES if c.tool_id in pool}
    assert len(families) == 3, f"three places should buy three families, got {pool}"


def test_cost_breaks_ties_inside_a_family():
    """graphst at 20s and ccst at 90s are the same family; the cheap one wins.

    Cost is a fact about the tool. Expected accuracy is not available and must
    not be used here.
    """
    pool = select_tool_pool(CANDIDATES, platform="visium", n_obs=5000, budget=8)
    assert "graphst" in pool
    assert pool.index("graphst") < pool.index("ccst")


def test_the_budget_is_respected():
    for budget in (1, 3, 5, 8):
        pool = select_tool_pool(CANDIDATES, platform="visium", n_obs=5000,
                                has_he_image=True, budget=budget)
        assert len(pool) <= budget


def test_selection_never_consults_a_score():
    """A profile carries no accuracy field, so no rule here can read one."""
    assert not any(
        "ari" in f or "score" in f or "accuracy" in f
        for f in ToolProfile.__dataclass_fields__
    )


def test_an_empty_result_is_returned_rather_than_a_wrong_pool():
    pool = select_tool_pool(CANDIDATES, platform="visium", n_obs=10, budget=5)
    assert pool == [], "no tool declares support for ten spots; say so rather than guess"


# ── a declared GPU requirement is not evidence the tool needs one ──


def test_a_declared_gpu_requirement_does_not_exclude_a_tool_known_to_run_without_one():
    """The registry's gpu_required means "faster on a GPU", not "impossible without".

    Treating it as a hard exclusion dropped GraphST, STAGATE, SEDR and
    CellCharter from a CPU machine that had just run all four of them across
    twelve slices. A local record of the tool completing is stronger evidence
    than the metadata's flag, and where the two disagree the observation wins.
    """
    candidates = [
        _profile("gpu_flagged", "a", 20, needs_gpu=True),
        _profile("plain", "b", 20),
    ]
    # no local evidence: the flag stands, and the tool is merely deprioritised
    without_evidence = select_tool_pool(candidates, platform="visium", n_obs=5000,
                                        has_gpu=False, budget=2)
    assert "gpu_flagged" in without_evidence, (
        "a GPU flag should cost a tool its priority, not its place"
    )

    # with local evidence it is treated as an ordinary CPU tool
    with_evidence = select_tool_pool(candidates, platform="visium", n_obs=5000,
                                     has_gpu=False, budget=1,
                                     verified_on_this_machine={"gpu_flagged"})
    assert with_evidence == ["gpu_flagged"], (
        "a tool observed to complete here should not be penalised for the flag"
    )


def test_an_unverified_gpu_tool_ranks_below_a_verified_cpu_tool():
    candidates = [
        _profile("gpu_unverified", "a", 10, needs_gpu=True),
        _profile("cpu_verified", "b", 50),
    ]
    pool = select_tool_pool(candidates, platform="visium", n_obs=5000, has_gpu=False,
                            budget=2, verified_on_this_machine={"cpu_verified"})
    assert pool.index("cpu_verified") < pool.index("gpu_unverified")


def test_hard_requirements_are_still_hard():
    """Relaxing the GPU flag must not relax the requirements that are real."""
    candidates = [_profile("too_big", "a", 10, max_spots=1000)]
    assert select_tool_pool(candidates, platform="visium", n_obs=5000, budget=2,
                            verified_on_this_machine={"too_big"}) == []


# ── the derivation has to reach the pipeline, not just the test suite ──


def test_the_adapter_derives_its_visium_pool_rather_than_reading_a_list():
    """A module nothing calls changes nothing.

    The applicability rule was written, tested and verified on real data, and
    then not wired in: eight end-to-end slices ran on the hardcoded five names
    while the derivation sat unused. That is the same failure as the ladder,
    where layer 2 computed the rungs and the analyst recomputed its own.
    """
    from spatial_explorer.agents.analyst_agent import AnalystAgent
    from spatial_explorer.data_io.platform_context import PlatformContext

    context = PlatformContext(platform="visium", n_obs=4221, n_vars=33538,
                              resolution_um=55.0)
    pool = AnalystAgent._fallback_verified_direct_tools(context)
    assert pool, "a Visium slice of this size must get a pool"
    assert all(isinstance(t, str) for t in pool)






# --------------------------------------------------------------------------
# The budget counts tools, not seconds, so cost only breaks ties. SPARK ran 67
# minutes on one 1937-gene section without returning and is still selected once
# the budget is wide enough to reach it. A tool that cannot finish has to be
# refused on its own measured cost.
from trace_st.routing.tool_pool import ToolProfile, select_tool_pool


def _svg_profiles():
    seconds = {"spanve": 1, "sparkx": 5, "somde": 16, "moran_i": 20,
               "spatialde": 41, "spark": 4020}
    return [ToolProfile(tool_id=name, family=name, cost_seconds=cost)
            for name, cost in seconds.items()]


def test_without_a_ceiling_a_wide_budget_reaches_the_unrunnable_tool():
    pool = select_tool_pool(_svg_profiles(), platform="visium", n_obs=2669,
                            n_vars=1937, budget=8)
    assert "spark" in pool


def test_a_ceiling_refuses_it_however_wide_the_budget():
    for budget in (5, 6, 8, 20):
        pool = select_tool_pool(_svg_profiles(), platform="visium", n_obs=2669,
                                n_vars=1937, budget=budget,
                                cost_ceiling_seconds=600)
        assert "spark" not in pool, f"budget {budget} let it through"
        assert len(pool) == 5


def test_the_refusal_is_recorded_with_its_reason():
    """A tool dropped silently is a routing decision nobody can audit."""
    explain: list[dict] = []
    select_tool_pool(_svg_profiles(), platform="visium", n_obs=2669, n_vars=1937,
                     budget=8, cost_ceiling_seconds=600, explain=explain)
    entry = next(e for e in explain if e["tool_id"] == "spark")
    assert entry["applicable"] is False
    assert "4020" in entry["reason"] and "600" in entry["reason"]


def test_a_ceiling_above_every_cost_changes_nothing():
    plain = select_tool_pool(_svg_profiles(), platform="visium", n_obs=2669,
                             n_vars=1937, budget=8)
    with_ceiling = select_tool_pool(_svg_profiles(), platform="visium", n_obs=2669,
                                    n_vars=1937, budget=8,
                                    cost_ceiling_seconds=10_000)
    assert plain == with_ceiling


def test_no_ceiling_is_the_default():
    """Adding the parameter must not change any existing caller's pool."""
    assert select_tool_pool(_svg_profiles(), platform="visium", n_obs=2669,
                            n_vars=1937, budget=8) == [
        "spanve", "sparkx", "somde", "moran_i", "spatialde", "spark"]


# Two tests stayed behind with the changes they depend on. One asserts the
# derived pool differs by dataset size, which needs registry entries this branch
# did not take; the other calls a fallback signature that exists only where the
# analyst agent was changed. Both belong to pool derivation, not to the cost
# ceiling imported here, and both would have altered tool selection -- and so
# the benchmark numbers the paper reports.
