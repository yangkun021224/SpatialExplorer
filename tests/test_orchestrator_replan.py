"""Unit tests for Orchestrator mid-plan replan branch (Phase 4 Task 4.4-b).

Exercises the injection path in isolation — no real LLM calls, no Jupyter
kernel, no CellVoyager. Uses a minimal fake analyst that always returns
either success-with-missing-column or an exception, and a fake planner
whose inject_fix_step returns a deterministic AnalysisStep.
"""
from __future__ import annotations

from dataclasses import dataclass

import pytest


# ----------------------------------------------------------------------
# Helpers under direct test
# ----------------------------------------------------------------------
def test_should_inject_fix_step_on_failure():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(scale_name="x", skill_name="x", status="failed",
                    error="BANKSY crashed")
    assert Orchestrator._should_inject_fix_step(sr) is True


def test_should_inject_fix_step_on_consistency_issue():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(scale_name="x", skill_name="x", status="completed",
                    consistency_issues=["No adata.obs column found"])
    assert Orchestrator._should_inject_fix_step(sr) is True


def test_should_not_inject_on_clean_completion():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(scale_name="x", skill_name="x", status="completed",
                    findings="all good")
    assert Orchestrator._should_inject_fix_step(sr) is False


def test_fix_reason_prefers_error_text():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(scale_name="x", skill_name="x", status="failed",
                    error="RuntimeError: GPU OOM")
    reason = Orchestrator._fix_reason_from_result(sr)
    assert "GPU OOM" in reason
    assert reason.startswith("step raised")


def test_fix_reason_joins_consistency_issues():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(scale_name="x", skill_name="x", status="completed",
                    consistency_issues=["issue A", "issue B", "issue C"])
    reason = Orchestrator._fix_reason_from_result(sr)
    assert "issue A" in reason
    assert "issue B" in reason
    assert reason.startswith("consistency:")


# ----------------------------------------------------------------------
# Integration — exercises the step loop with fakes
# ----------------------------------------------------------------------
@dataclass
class _FakeExecutor:
    output_dir: str = ""
    analysis_name: str = "fake"
    h5ad_path: str = ""


class _FakeVLM:
    """Stub VLM that always returns empty evidence (no visual_evidence set)."""
    def interpret_figures(self, *a, **kw):
        from spatial_explorer.agents.vlm_interpreter import VisualEvidence
        return VisualEvidence()


class _FakeAnalyst:
    """Analyst that lets us script each step's outcome."""
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)  # each: "ok", "empty", "raise"
        self.calls: list[str] = []
        self.executor = _FakeExecutor()
        self._last_analysis = {"first_step_code": ""}

    def execute_step_direct(self, step, past_analyses, analysis_idx=0,
                            domain_context=None):
        self.calls.append(step.scale_name)
        outcome = self.outcomes.pop(0) if self.outcomes else "ok"
        if outcome == "raise":
            raise RuntimeError("synthetic-step-crash")
        if outcome == "empty":
            # Goal promises a domain column but findings lack any column evidence
            return "Step ran but produced nothing useful."
        return ("adata.obs['banksy_domains'] = labels\n"
                "Saved figure to umap.png\n")

    def review_plan(self, *a, **kw):
        return {"verdict": "approved", "overall_score": 8,
                "reasoning": "ok", "suggestions": []}


class _FakeInterpreter:
    def interpret_results(self, *a, **kw):
        return "interpretation stub"


class _FakeValidator:
    def validate_findings(self, *a, **kw):
        return {"assessment": ""}


class _FakePlanner:
    def __init__(self, fix_step_factory=None):
        self._fix_step_factory = fix_step_factory
        self.inject_calls: list[dict] = []

    def inject_fix_step(self, failed_step, failure_reason, failed_findings,
                        remaining_plan=None, scout_report=None):
        self.inject_calls.append({
            "failed_step": failed_step.scale_name,
            "reason": failure_reason,
            "remaining_plan": remaining_plan,
        })
        if self._fix_step_factory is None:
            return None
        return self._fix_step_factory(failed_step)

    # Minimal surface for run() when user_goal is empty + max_steps:
    def plan(self, *a, **kw):
        return []

    def plan_to_analysis_steps(self, plan):
        return []


def _make_orch(analyst, planner=None, tmp_path=None):
    from spatial_explorer.agents.orchestrator import Orchestrator
    if tmp_path is not None:
        analyst.executor.output_dir = str(tmp_path)
    return Orchestrator(
        planner=planner or _FakePlanner(),
        analyst=analyst,
        interpreter=_FakeInterpreter(),
        validator=_FakeValidator(),
        vlm=_FakeVLM(),       # no-op VLM
        moderator=_FakeVLM(), # never invoked when user_goal is empty
    )


def _make_step(
    name="Domains",
    goal=("Detect spatial domains — produce new adata.obs column "
          "'banksy_domains' and plot figure."),
    cat="spatial_domain_detection",
    tools=("banksy",),
):
    from spatial_explorer.agents.planner_agent import AnalysisStep
    return AnalysisStep(
        scale_name=name, scale_goal=goal,
        skill_name="Spatial Domain Detection",
        skill_category=cat, selected_tools=list(tools),
    )


def _make_fix_step(_parent):
    from spatial_explorer.agents.planner_agent import AnalysisStep
    return AnalysisStep(
        scale_name="[FIX] produce banksy_domains",
        scale_goal="produce adata.obs['banksy_domains']",
        skill_name="Spatial Domain Detection",
        skill_category="spatial_domain_detection",
        selected_tools=["banksy"],
        is_fix_step=True,
    )


def _run_steps(orch, steps, report=None):
    """Invoke the step loop by calling run() with a pre-built plan.

    We bypass debate by not passing user_goal, then monkey-inject our
    steps after the run() fetches its (empty) template plan.
    """
    # Easier: directly drive by constructing report + steps and invoking
    # the internal loop through a thin helper. Since there's no public
    # helper, re-implement the loop's invocation by calling run() with
    # a planner that returns our steps from plan().
    orch.planner.plan = lambda *a, **kw: steps
    orch.planner.plan_to_analysis_steps = lambda p: steps
    return orch.run(plan_type="full_spatial_analysis", direct_mode=True,
                    max_steps=0)


def test_replan_fires_on_consistency_issue(tmp_path):
    analyst = _FakeAnalyst(outcomes=["empty", "ok"])
    # 2nd call handles the injected [FIX] step
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    report = _run_steps(orch, [_make_step()])
    assert len(planner.inject_calls) == 1
    assert report.replan_events
    ev = report.replan_events[0]
    assert ev["fix_step_name"].startswith("[FIX]")
    assert "consistency" in ev["reason"].lower()
    # Original step + injected fix both ran
    assert analyst.calls == ["Domains", "[FIX] produce banksy_domains"]


def test_replan_fires_on_exception(tmp_path):
    analyst = _FakeAnalyst(outcomes=["raise", "ok"])
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    report = _run_steps(orch, [_make_step()])
    assert len(planner.inject_calls) == 1
    assert report.replan_events[0]["reason"].startswith("step raised")


def test_replan_does_not_fire_on_clean_step(tmp_path):
    analyst = _FakeAnalyst(outcomes=["ok"])
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    report = _run_steps(orch, [_make_step()])
    assert planner.inject_calls == []
    assert report.replan_events == []


def test_replan_skipped_if_planner_returns_none(tmp_path):
    analyst = _FakeAnalyst(outcomes=["raise"])
    planner = _FakePlanner(fix_step_factory=None)  # always returns None
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    report = _run_steps(orch, [_make_step()])
    assert len(planner.inject_calls) == 1  # tried
    assert report.replan_events == []       # but nothing injected
    # Only the original (failed) step ran
    assert len(analyst.calls) == 1


def test_replan_capped_at_max_fix_steps_per_run(tmp_path):
    from spatial_explorer.agents.orchestrator import Orchestrator
    assert Orchestrator.MAX_FIX_STEPS_PER_RUN == 2

    # 3 original bad steps → should only produce 2 fix steps
    analyst = _FakeAnalyst(outcomes=["empty", "empty", "empty",
                                      "ok", "ok"])  # fixes run ok
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    steps = [_make_step(name=f"Step{i}") for i in range(3)]
    report = _run_steps(orch, steps)
    assert len(report.replan_events) == 2  # capped
    # planner.inject_fix_step was called only while we still had budget
    assert len(planner.inject_calls) == 2


def test_fix_step_itself_is_not_fixed_again(tmp_path):
    """Prevent infinite fix loops: a fix step's own failure does not trigger another fix."""
    # Outcomes: original step → empty (triggers fix), fix step → empty too
    analyst = _FakeAnalyst(outcomes=["empty", "empty"])
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    report = _run_steps(orch, [_make_step()])
    # Fix injected once for the original. The fix step itself also
    # under-delivers, but is_fix_step=True suppresses recursion.
    assert len(report.replan_events) == 1
    assert len(planner.inject_calls) == 1


def test_replan_serialized_in_report_to_dict(tmp_path):
    analyst = _FakeAnalyst(outcomes=["raise", "ok"])
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)
    report = _run_steps(orch, [_make_step()])

    d = report.to_dict()
    assert "replan_events" in d
    assert len(d["replan_events"]) == 1
    assert d["replan_events"][0]["fix_skill_category"] == "spatial_domain_detection"
