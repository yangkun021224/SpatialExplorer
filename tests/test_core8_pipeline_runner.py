"""Unit tests for the Core8 executable-pipeline step converter (Phase 1 / G3).

Pure/deterministic: builds a blueprint by hand (no LLM, kernel, or dataset)
and checks that ``build_core8_steps`` respects the gating decision.
"""

from __future__ import annotations

from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
    CORE8_DAG_ORDER,
    Core8FunctionBlueprint,
    Core8PipelineBlueprint,
    Core8SelectedTool,
)
from spatial_explorer.agent_runtime.core8_pipeline_runner import build_core8_steps


def _tool(tool_id: str, rank: int) -> Core8SelectedTool:
    return Core8SelectedTool(
        tool_id=tool_id,
        runtime_tool_id=tool_id,
        rank=rank,
        selector_score=7.0 - rank,
        selection_reason="unit-test",
        expected_output_contract="contract",
        selection_source="unit-test",
    )


def _fn(function: str, status: str, tools: list[str], depends_on=None) -> Core8FunctionBlueprint:
    return Core8FunctionBlueprint(
        function=function,
        status=status,
        route=f"{function}_route",
        depends_on=list(depends_on or []),
        input_requirements={},
        selected_tools=[_tool(t, i) for i, t in enumerate(tools)],
    )


def _blueprint(statuses: dict[str, str]) -> Core8PipelineBlueprint:
    """Build a full 8-function blueprint; every function gets a status."""
    functions = {}
    for fn in CORE8_DAG_ORDER:
        status = statuses.get(fn, "blocked")
        tools = [f"{fn}_tool1", f"{fn}_tool2"] if status != "blocked" else []
        functions[fn] = _fn(fn, status, tools)
    return Core8PipelineBlueprint(
        dataset_name="unit_test",
        platform_guess="visium",
        capabilities={},
        functions=functions,
    )


def test_blocked_functions_are_skipped():
    bp = _blueprint(
        {
            "quality_control": "ready",
            "spatial_domain_detection": "ready",
            "spatial_variable_genes": "blocked",
            "cell_type_annotation": "blocked",
        }
    )
    steps = build_core8_steps(bp)
    cats = [s.skill_category for s in steps]
    assert "quality_control" in cats
    assert "spatial_domain_detection" in cats
    assert "spatial_variable_genes" not in cats  # blocked -> skipped
    assert "cell_type_annotation" not in cats


def test_steps_follow_core8_dag_order():
    bp = _blueprint(
        {
            "cell_type_annotation": "ready",
            "quality_control": "ready",
            "spatial_domain_detection": "ready",
        }
    )
    cats = [s.skill_category for s in build_core8_steps(bp)]
    # DAG order: QC before SDD before cell_type
    assert cats == [
        "quality_control",
        "spatial_domain_detection",
        "cell_type_annotation",
    ]


def test_selected_tools_and_skill_category_propagate():
    bp = _blueprint({"spatial_domain_detection": "ready"})
    steps = build_core8_steps(bp)
    assert len(steps) == 1
    step = steps[0]
    assert step.skill_category == "spatial_domain_detection"
    assert step.selected_tools == [
        "spatial_domain_detection_tool1",
        "spatial_domain_detection_tool2",
    ]
    assert step.predefined is True


def test_proxy_status_is_flagged_in_context():
    bp = _blueprint({"pathway_enrichment": "proxy"})
    steps = build_core8_steps(bp)
    assert len(steps) == 1
    assert "core8_status=proxy" in steps[0].prompt_context
    assert "proxy/fallback" in steps[0].prompt_context


def test_all_blocked_yields_no_steps():
    bp = _blueprint({fn: "blocked" for fn in CORE8_DAG_ORDER})
    assert build_core8_steps(bp) == []
