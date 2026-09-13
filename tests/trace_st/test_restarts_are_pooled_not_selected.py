"""Restarts go into the pool; the member does not pick one of them.

Each tool ran five restarts and kept the PAS-best. That is a selection, and it is
the step this architecture argues against -- it survived the redesign by sitting
inside the member. Measured on dlpfc151673 (prereg/pool_the_restarts.md):

    best-of-5    reproduces across two runs at ARI 0.7218
    pool-all-5                                   0.9404

and the PAS ranking is what flips: the spread across the five restarts, 0.0116,
is the same size as one seed's spread across runs, so PAS is ranking noise at
this scale rather than restart quality.

The reported per-tool column is still the PAS-best, so the score table and
downstream keep a single answer per tool; what changed is what the consensus
consumes.
"""
from __future__ import annotations

import ast
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src"))

from spatial_explorer.agents.analyst_agent import AnalystAgent  # noqa: E402

STEP = [("stagate", "n_clusters = 7\nadata.obs['stagate_domains'] = 'x'")]


def _emit(ladder=(3, 4, 5)):
    return AnalystAgent._compose_verified_direct_tool_sequence(
        list(STEP), ladder=list(ladder))


def test_the_restart_loop_keeps_every_restart():
    code = AnalystAgent._verified_direct_tool_code("stagate")
    assert "_restart_partitions = []" in code
    assert "_restart_partitions.append" in code
    # and still records which one is the reported answer
    assert "_sdd_best" in code


def test_the_ladder_pools_the_restarts():
    code = _emit()
    ast.parse(code)
    assert "_rung_parts = list(globals().get('_restart_partitions') or [])" in code
    assert "for _rp in _rung_parts:" in code
    assert "_ladder_partitions.append(_rp.astype(str)" in code


def test_a_tool_without_restarts_still_contributes_its_column():
    """banksy/graphst/a future tool with no restart loop must not silently drop out."""
    code = _emit()
    assert "if not _rung_parts and 'stagate_domains' in adata.obs.columns:" in code
    assert "_rung_parts = [adata.obs['stagate_domains']]" in code


def test_the_rung_buffer_is_cleared_between_rungs():
    """Left uncleared, rung k=5 would re-pool rung k=4's restarts."""
    code = _emit()
    i = code.index("_rung_parts = list(")
    assert "_restart_partitions = []" in code[i:i + 200]


def test_the_reported_column_is_still_one_per_tool():
    """Pooling changes what the consensus eats, not what the tool reports."""
    code = _emit()
    assert "_direct_success_cols.append('stagate_domains')" in code
    assert code.count("_direct_base_adata.obs['stagate_domains']") == 1


def test_the_rung_partition_count_is_logged():
    """Twelve members became sixty; a run that silently pools one is a regression
    nobody would see without this line."""
    assert "LADDER_RUNG_PARTITIONS" in _emit()


# ── every template with restarts must pool them, in its own namespace ─────


import pytest  # noqa: E402


@pytest.mark.parametrize("tool", ["graphst", "stagate", "banksy"])
def test_a_template_with_restarts_pools_them(tool):
    """A best-of-N left in one member makes "no selection inside the pool" false
    for that member. graphst is already reproducible per restart, so this is not
    a stability fix for it -- it is the architecture applied evenly."""
    code = AnalystAgent._verified_direct_tool_code(tool)
    assert "RESTART" in code, f"{tool} has no restart loop; this test is stale"
    assert "_restart_partitions.append" in code, tool


@pytest.mark.parametrize("tool", ["graphst", "stagate", "banksy"])
def test_the_pooling_line_uses_an_alias_its_own_template_defines(tool):
    """The first graphst patch used `_pd`, which that template never imports --
    a NameError at runtime, invisible until a real run. Each template brings its
    own pandas alias, so the check is per template."""
    code = AnalystAgent._verified_direct_tool_code(tool)
    line = next(l for l in code.splitlines() if "_restart_partitions.append" in l)
    alias = line.split("_restart_partitions.append(", 1)[1].split(".Series", 1)[0]
    assert any(f"import pandas as {alias}" in l or f"import pandas as {alias}," in l
               for l in code.splitlines()), (
        f"{tool} appends with {alias!r} but never imports pandas under that name")
