"""The pool derivation has to survive the function the run actually calls.

`_fallback_verified_direct_tools` is correct and was unreachable: every core8 run
names tools in the plan text, `_direct_tools_for_step` returns on that branch
first, and the derivation below it never executes. The consensus_verify run log
carries no "[TRACE-ST] tool pool derived" line and used the four names the model
wrote down.

So these tests go through `_direct_tools_for_step`. A test that calls the pool
helper directly passes on a branch where the helper is dead -- that is exactly
how this got missed.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))
from spatial_explorer.agents.analyst_agent import AnalystAgent  # noqa: E402


class _Ctx:
    def __init__(self, platform, n_obs=3611, n_vars=33538, has_he_image=True):
        self.platform = platform
        self.n_obs = n_obs
        self.n_vars = n_vars
        self.has_he_image = has_he_image


class _Step:
    """Carries what a planner actually produces: prose plus a selected list."""

    def __init__(self, description="", selected_tools=None):
        self.description = description
        self.action = description
        self.selected_tools = list(selected_tools or [])
        self.name = "spatial domain identification"
        self.function = "spatial_domain_identification"


PLAN_TEXT = ("Identify spatial domains using graphst, banksy, stagate and spagcn, "
             "then compare the resulting partitions.")


def test_a_tool_named_only_in_prose_does_not_replace_the_derived_pool():
    """This is the live shape: the plan text names four tools and wins outright."""
    tools = AnalystAgent._direct_tools_for_step(
        _Step(PLAN_TEXT, ["graphst", "banksy", "stagate", "spagcn"]),
        platform_context=_Ctx("visium"),
    )
    derived = AnalystAgent._derived_tool_pool(_Ctx("visium"))
    assert derived, "nothing derived for visium -- the rest of this test is vacuous"
    missing = [t for t in derived if t not in tools]
    assert not missing, (
        f"derived {derived} but the step ran {tools}; {missing} never reached the "
        f"live path -- the plan text's names displaced the derivation")


def test_the_plan_text_still_gets_its_tools_when_they_can_run():
    """Blinding the pool must not silently drop what the planner asked for."""
    step = _Step(PLAN_TEXT, ["graphst", "banksy", "stagate", "spagcn"])
    tools = AnalystAgent._direct_tools_for_step(step, platform_context=_Ctx("visium"))
    named_and_runnable = [t for t in ("graphst", "banksy", "stagate")
                          if AnalystAgent._verified_direct_tool_code(t)]
    assert set(named_and_runnable) <= set(tools), (tools, named_and_runnable)


@pytest.mark.parametrize("platform", ["visium", "merfish", "starmap"])
def test_the_live_pool_can_still_reach_three_partitions(platform):
    """Three rungs times the runnable tools must clear the consensus minimum."""
    tools = AnalystAgent._direct_tools_for_step(
        _Step(PLAN_TEXT, ["graphst", "banksy", "stagate", "spagcn"]),
        platform_context=_Ctx(platform, n_obs=4000, n_vars=500, has_he_image=False),
    )
    runnable = [t for t in tools if AnalystAgent._verified_direct_tool_code(t)]
    assert len(runnable) * 3 >= 3, f"{platform}: {tools} leaves {runnable}"


def test_a_tool_the_platform_refuses_is_not_added_by_the_derivation():
    """Deriving the pool must not smuggle in a tool its own paper excludes."""
    tools = AnalystAgent._direct_tools_for_step(
        _Step("Identify spatial domains.", []),
        platform_context=_Ctx("merfish", n_obs=4000, n_vars=500, has_he_image=False),
    )
    derived = AnalystAgent._derived_tool_pool(
        _Ctx("merfish", n_obs=4000, n_vars=500, has_he_image=False))
    assert "graphst" not in derived, derived
    assert "graphst" not in tools, tools
