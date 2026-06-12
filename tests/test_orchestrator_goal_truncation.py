from types import SimpleNamespace

from spatial_explorer.agents.orchestrator import (
    _fix_injection_allowed_by_step_budget,
    _goal_requested_categories,
    _truncation_priority_for_goal,
)


def test_goal_requested_categories_detects_qc_and_cell_type():
    requested = _goal_requested_categories("Run a bounded QC and cell type annotation smoke")

    assert "preprocessing" in requested
    assert "quality_control" in requested
    assert "cell_type_annotation" in requested
    assert "spatial_domain_detection" not in requested


def test_goal_aware_truncation_prefers_requested_qc_over_default_sdd():
    goal = "Run a bounded validation smoke for quality control and cell type annotation planning only"
    sdd = SimpleNamespace(skill_category="spatial_domain_detection", scale_name="domains", scale_goal="detect domains")
    qc = SimpleNamespace(skill_category="preprocessing", scale_name="qc", scale_goal="quality control and doublets")
    cell = SimpleNamespace(
        skill_category="cell_type_annotation",
        scale_name="cell types",
        scale_goal="annotate cell types",
    )

    assert _truncation_priority_for_goal(qc, goal) > _truncation_priority_for_goal(sdd, goal)
    assert _truncation_priority_for_goal(cell, goal) > _truncation_priority_for_goal(sdd, goal)


def test_fix_injection_respects_max_steps_for_soft_sources():
    assert _fix_injection_allowed_by_step_budget(0, 2, "consistency") is True
    assert _fix_injection_allowed_by_step_budget(2, 1, "consistency") is True
    assert _fix_injection_allowed_by_step_budget(2, 2, "consistency") is False
    assert _fix_injection_allowed_by_step_budget(2, 2, "vlm_conflict") is False
    assert _fix_injection_allowed_by_step_budget(2, 2, "hard_failure") is True
