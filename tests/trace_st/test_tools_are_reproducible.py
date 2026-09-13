"""Every tool the pool can select must be seeded, or no comparison means anything.

Only graphst seeded itself. stagate returned 0.3102 and 0.5748 on the same slice,
same k, same ladder, in two runs -- a 0.26 swing. The consensus pools stagate's
partitions, so it inherits that, and every A/B number measured across runs
(pool width, consensus over best member, consensus over PAS selection) was
confounded by it.

The seeding lives in the one funnel every template leaves through, so these tests
go through that funnel rather than inspecting templates individually.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from spatial_explorer.agents.analyst_agent import AnalystAgent  # noqa: E402

COSTED = sorted(AnalystAgent._TOOL_COST_SECONDS)


@pytest.mark.parametrize("tool", COSTED)
def test_every_selectable_tool_seeds_the_global_generators(tool):
    code = AnalystAgent._verified_direct_tool_code(tool)
    assert code, f"{tool} is costed but has no template"
    ast.parse(code)
    for needle in ("random.seed", "np.random.seed", "manual_seed"):
        assert needle in code, f"{tool}: no {needle}"


@pytest.mark.parametrize("tool", COSTED)
def test_every_selectable_tool_pins_cudnn(tool):
    """A fixed seed is not enough on GPU. graphst's own template records why:
    without this the same seed thrashed between 0.467 and 0.683 on 151669."""
    code = AnalystAgent._verified_direct_tool_code(tool)
    assert "cudnn.deterministic" in code, tool
    assert "cudnn.benchmark" in code, tool


@pytest.mark.parametrize("tool", COSTED)
def test_the_seed_is_one_knob_not_many(tool):
    """One env var sets it for every tool, so a repeat run cannot half-change."""
    code = AnalystAgent._verified_direct_tool_code(tool)
    assert "SPATIAL_EXPLORER_TOOL_SEED" in code, tool


def test_an_unknown_tool_still_gets_nothing():
    """The preamble must not turn 'no template' into a template that only seeds."""
    assert AnalystAgent._verified_direct_tool_code("not_a_tool") == ""


def test_the_preamble_cannot_break_a_template_it_wraps():
    """Concatenation, not interpolation: every wrapped template must still parse."""
    for tool in COSTED + ["adept"]:
        code = AnalystAgent._verified_direct_tool_code(tool)
        if code:
            ast.parse(code)
