from __future__ import annotations

import ast

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agents.planner_agent import AnalysisStep


def test_svg_direct_override_uses_adapter_bridge_with_selected_order():
    step = AnalysisStep(
        scale_name="Spatially Variable Genes",
        scale_goal="Detect spatially variable genes.",
        skill_name="Spatially Variable Genes",
        skill_category="spatial_variable_genes",
        selected_tools=["sparkx", "moran_i"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_svg_adapter" in code
    assert "_SVG_SELECTED_TOOLS = ['sparkx', 'moran_i']" in code
    assert "spatial_variable_genes.csv" in code
    assert "'ranked_gene_csv': str(_svg_ranked_csv)" in code
    assert "SVG_ADAPTER_EVIDENCE" in code
    assert "SVG_ADAPTER_FALLBACK" in code


def test_svg_direct_template_knows_spatialde():
    code = AnalystAgent._direct_svg_template(["spatialde", "sparkx"])

    ast.parse(code)
    assert "_SVG_SELECTED_TOOLS = ['spatialde', 'sparkx']" in code
    assert "'spatialde'" in code


def test_svg_direct_template_knows_somde():
    code = AnalystAgent._direct_svg_template(["somde", "sparkx"])

    ast.parse(code)
    assert "_SVG_SELECTED_TOOLS = ['somde', 'sparkx']" in code
    assert "'somde'" in code


def _assigned_literal(code: str, name: str):
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id == name for t in node.targets
        ):
            return ast.literal_eval(node.value)
    raise AssertionError(f"{name} is not assigned in the generated code")


def test_svg_direct_template_knows_scgco():
    code = AnalystAgent._direct_svg_template(["scgco", "sparkx"])

    assert _assigned_literal(code, "_SVG_SELECTED_TOOLS") == ["scgco", "sparkx"]
    # The known set grows as adapters land; what matters is that scgco is in it.
    assert "scgco" in _assigned_literal(code, "_SVG_KNOWN_TOOLS")


def test_svg_fallback_body_remains_valid_python_when_indented():
    code = "if True:\n" + "\n".join(
        "    " + line for line in AnalystAgent._direct_svg_fallback_body().splitlines()
    )

    ast.parse(code)
    assert "spatial_variable_genes" in code
