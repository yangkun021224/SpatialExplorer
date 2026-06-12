from __future__ import annotations

import ast

from spatial_explorer.agents.analyst_agent import AnalystAgent
from spatial_explorer.agents.planner_agent import AnalysisStep


def test_qc_direct_override_runs_basic_qc_and_optional_scrublet_bridge():
    step = AnalysisStep(
        scale_name="Quality Control",
        scale_goal="Run QC and doublet detection.",
        skill_name="Quality Control",
        skill_category="quality_control",
        selected_tools=["scrublet"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_scrublet_qc_trial" in code
    assert "QC_ADAPTER_EVIDENCE" in code
    assert "QC_ADAPTER_FALLBACK" in code
    assert "scrublet_doublet_score" in code
    assert "total_counts" in code


def test_qc_direct_override_reindexes_scrublet_predictions_over_defaults():
    step = AnalysisStep(
        scale_name="Quality Control",
        scale_goal="Run QC and doublet detection.",
        skill_name="Quality Control",
        skill_category="quality_control",
        selected_tools=["scrublet"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    assert "_score_map.reindex(_idx)" in code
    assert "_pred_map.reindex(_idx)" in code
    assert "combine_first(_score_map)" not in code
    assert "combine_first(_pred_map)" not in code


def test_qc_direct_override_exposes_cellbender_bridge():
    step = AnalysisStep(
        scale_name="Quality Control",
        scale_goal="Run CellBender background removal.",
        skill_name="Quality Control",
        skill_category="quality_control",
        selected_tools=["cellbender"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_cellbender_qc_trial" in code
    assert "SPATIAL_EXPLORER_CELLBENDER_RAW_H5" in code
    assert "{'scrublet', 'soupx', 'cellbender', 'dropletutils', 'scdblfinder', 'singlecelltk'}" in code


def test_qc_direct_override_exposes_dropletutils_and_scdblfinder_bridges():
    step = AnalysisStep(
        scale_name="Quality Control",
        scale_goal="Run R QC doublet and empty droplet methods.",
        skill_name="Quality Control",
        skill_category="quality_control",
        selected_tools=["dropletutils", "scdblfinder"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_dropletutils_qc_trial" in code
    assert "run_scdblfinder_qc_trial" in code
    assert "SPATIAL_EXPLORER_QC_DROPLETUTILS_FDR" in code


def test_qc_direct_override_exposes_singlecelltk_bridge_without_scrublet_fallback():
    step = AnalysisStep(
        scale_name="Quality Control",
        scale_goal="Run integrated singleCellTK per-cell QC.",
        skill_name="Quality Control",
        skill_category="quality_control",
        selected_tools=["singlecelltk"],
    )

    code = AnalystAgent._verified_non_sdd_code_override(step)

    assert code is not None
    ast.parse(code)
    assert "run_singlecelltk_qc_trial" in code
    assert "'singlecelltk'" in code
    assert "{'scrublet', 'soupx', 'cellbender', 'dropletutils', 'scdblfinder', 'singlecelltk'}" in code
