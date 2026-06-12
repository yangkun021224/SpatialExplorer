from __future__ import annotations

import ast

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agents.planner_agent import AnalysisStep


def test_pathway_direct_override_uses_adapter_bridge_and_fallback():
    step = AnalysisStep(
        scale_name="Pathway Enrichment",
        scale_goal="Run pathway enrichment from SVG ranking.",
        skill_name="Pathway Enrichment",
        skill_category="pathway_enrichment",
        selected_tools=["gseapy"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_gseapy_dual_pathway_trial" in code
    assert "run_fgsea_pathway_trial" in code
    assert "run_clusterprofiler_gsea_pathway_trial" in code
    assert "run_decoupler_ora_pathway_trial" in code
    assert "run_decoupler_activity_pathway_trial" in code
    assert "run_aucell_pathway_trial" in code
    assert "run_gsva_pathway_trial" in code
    assert "decoupler_ora" in code
    assert "decoupler_activity" in code
    assert "aucell" in code
    assert "gsva" in code
    assert "SPATIAL_EXPLORER_PATHWAY_GSVA_METHOD" in code
    assert "SPATIAL_EXPLORER_PATHWAY_ACTIVITY_METHOD" in code
    assert "SPATIAL_EXPLORER_PATHWAY_AUC_MAX_RANK" in code
    assert "SPATIAL_EXPLORER_PATHWAY_TOOL" in code
    assert "PATHWAY_ADAPTER_EVIDENCE" in code
    assert "PATHWAY_ADAPTER_FALLBACK" in code
    assert "marker_enrichment_fallback" in code


def test_pathway_direct_override_threads_selected_tool_order():
    step = AnalysisStep(
        scale_name="Pathway Enrichment",
        scale_goal="Run pathway enrichment from SVG ranking.",
        skill_name="Pathway Enrichment",
        skill_category="pathway_enrichment",
        selected_tools=["clusterprofiler_gsea", "gseapy_dual"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "_PATHWAY_SELECTED_TOOLS = ['clusterprofiler_gsea', 'gseapy_dual']" in code
    assert "_pathway_tool_order = []" in code
    assert "for _tool in _PATHWAY_SELECTED_TOOLS:" in code


def test_pathway_fallback_body_remains_valid_python_when_indented():
    code = "if True:\n" + "\n".join(
        "    " + line
        for line in AnalystAgent._direct_pathway_fallback_body("graphst_domains").splitlines()
    )

    ast.parse(code)
    assert "graphst_domains" in code
    assert "pathway_marker_enrichment.csv" in code
