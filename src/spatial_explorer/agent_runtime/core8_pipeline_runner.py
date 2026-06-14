"""Executable Core8 multi-function pipeline driver (Phase 1 / G3).

The companion ``core8_pipeline_blueprint`` produces a *non-executable* gating
blueprint: for each of the 8 functions it decides ``ready`` / ``proxy`` /
``blocked`` and selects candidate tools. ``preview_core8_pipeline`` only
previews it.

This module turns that blueprint into something the orchestrator can actually
run. Step 1 (this commit) is the pure, deterministic converter
``build_core8_steps``: blueprint -> ordered list of ``AnalysisStep`` covering
exactly the supported (``ready``/``proxy``) functions, in dependency order,
with the blueprint's selected tools attached. ``blocked`` functions are
skipped (the gating decision is respected, not silently run).

Later steps (1.2/1.3) extract the orchestrator step-execution loop and add
``Orchestrator.run_core8_pipeline`` so these steps get executed on real data
and aggregated into a report. Keeping the converter pure here means it is unit
testable without an LLM, a kernel, or a dataset.
"""

from __future__ import annotations

from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
    CORE8_STEP_LABELS,
    Core8PipelineBlueprint,
)
from spatial_explorer.agents.planner_agent import AnalysisStep


def build_core8_steps(blueprint: Core8PipelineBlueprint) -> list[AnalysisStep]:
    """Convert a Core8 blueprint into executable analysis steps.

    Only ``ready`` and ``proxy`` functions are emitted (``blueprint``'s
    ``recommended_order`` already filters out ``blocked`` and returns them in
    Core8 DAG order). Each step carries:

    - ``skill_category`` = the canonical Core8 function name (matches the
      orchestrator's ``_DIRECT_EXECUTION_SKILL_CATEGORIES`` / VLM routing and
      the planner's predefined-plan taxonomy).
    - ``selected_tools`` = the blueprint's per-function tool ids (rank order).
    - ``depends_on`` = comma-joined upstream functions from the blueprint.
    - ``predefined=True`` = these steps come from deterministic gating, not an
      LLM debate.
    - ``prompt_context`` = a short traceability note (gating status + route),
      so a ``proxy`` (fallback-route) run is distinguishable downstream.

    The function is pure: no I/O, no LLM, no kernel — safe to unit test.
    """
    steps: list[AnalysisStep] = []
    for function in blueprint.recommended_order():
        fb = blueprint.functions[function]
        label, goal = CORE8_STEP_LABELS.get(
            function, (function.replace("_", " ").title(), f"Run {function}.")
        )
        selected_tools = [tool.tool_id for tool in fb.selected_tools]
        depends_on = ",".join(fb.depends_on) if fb.depends_on else ""
        context_bits = [f"core8_status={fb.status}", f"route={fb.route}"]
        if fb.status == "proxy":
            context_bits.append(
                "NOTE: proxy/fallback route — required resource absent; "
                "run best-effort and flag reduced confidence."
            )
        steps.append(
            AnalysisStep(
                scale_name=label,
                scale_goal=goal,
                skill_name=label,
                skill_category=function,
                selected_tools=selected_tools,
                prompt_context=" | ".join(context_bits),
                depends_on=depends_on,
                predefined=True,
            )
        )
    return steps
