"""Regression: the autonomous multi-restart + blind PAS-best improvement is
GENERAL, not graphst-specific. The runner-based SDD direct templates (stagate /
banksy) must also run N restarts and keep the most spatially-coherent (lowest PAS)
labelling, selected without ground truth.
"""
from __future__ import annotations

import ast


def _template(tool_id: str) -> str:
    from spatial_explorer.agents.analyst_agent import AnalystAgent

    fn = AnalystAgent._baseline_runner_direct_template
    fn = getattr(fn, "__func__", fn)
    return fn(tool_id)


def test_runner_templates_compile_and_have_multirestart_pas():
    for tool in ("stagate", "banksy"):
        code = _template(tool)
        ast.parse(code)          # syntactic validity
        compile(code, f"<{tool}>", "exec")
        # GT-free PAS-best multi-restart present
        assert "_compute_pas" in code, tool
        assert "SDD_RESTART:" in code, tool
        assert "SDD_SELECTED:" in code, tool
        assert "_sdd_best" in code, tool
        assert "SPATIAL_EXPLORER_GRAPHST_SEEDS" in code, tool
        # each restart runs on a fresh copy (no cross-seed leakage of state)
        assert "adata.copy()" in code, tool
        # blind: selection is by PAS, never by the ground-truth column
        assert "original_domain" not in code, tool
        assert "adjusted_rand" not in code and "ARI" not in code, tool


def test_runner_template_falls_back_to_single_seed_without_coords():
    # When there are no spatial coordinates, PAS is undefined → single seed=42.
    code = _template("stagate")
    assert "_sdd_sp is None" in code
    assert "_sdd_seeds = [42]" in code


def test_graphst_direct_template_still_multirestart():
    """Guard: generalising to the runner template must not regress the GraphST
    direct template's own multi-restart."""
    import spatial_explorer.agents.analyst_agent as mod

    text = open(mod.__file__).read()
    assert "GRAPHST_RESTART" in text
    assert "GRAPHST_SELECTED" in text
