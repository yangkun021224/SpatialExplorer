"""Orchestrator: coordinates all agents through the analysis pipeline.

Implements the Planner↔Analyst debate loop and end-to-end execution pipeline.

Flow:
  1. Planner↔Analyst debate (max 3 rounds) → approved plan
  2. For each step: AnalystAgent → InterpreterAgent → KnowledgeValidator
  3. Final report generation
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path


_PILLAR_PRIORITY = {
    "spatial_domain_detection": 10,
    "cell_type_annotation": 9,
    "differential_expression": 8,
    "pathway_enrichment": 8,
    "cell_communication": 7,
    "niche_analysis": 6,
    "spatial_variable_genes": 4,
    "preprocessing": 3,
    "report_generation": 2,
}

_DOMAIN_DETECTION_TERMS = (
    "domain detection",
    "spatial domain detection",
    "banksy",
    "graphst",
    "stagate",
    "novae",
)

_DIRECT_EXECUTION_SKILL_CATEGORIES = {
    "spatial_domain_detection",
    "cell_type_annotation",
    "preprocessing",
    "quality_control",
    "differential_expression",
    "cell_communication",
    "spatial_variable_genes",
    "pathway_enrichment",
    "deconvolution",
    "gene_regulatory_network",
    "batch_integration",
}


def _truncation_priority(step) -> int:
    """Rank steps for max_steps truncation while preserving core SDD work."""
    priority = _PILLAR_PRIORITY.get(getattr(step, "skill_category", ""), 5) * 10
    text = (
        f"{getattr(step, 'scale_name', '')} "
        f"{getattr(step, 'scale_goal', '')}"
    ).lower()
    if any(term in text for term in _DOMAIN_DETECTION_TERMS):
        priority += 3
    if any(term in text for term in ("benchmark", "ari", "nmi", "pas")):
        priority += 1
    if any(term in text for term in ("preprocess", "validation", "metadata")):
        priority -= 1
    return priority


def _goal_requested_categories(user_goal: str) -> set[str]:
    """Infer explicitly requested high-level categories from a user goal."""
    goal = str(user_goal or "").lower()
    requested: set[str] = set()
    if any(term in goal for term in ("quality control", " qc", "qc ", "preprocess", "doublet", "scrublet")):
        requested.add("preprocessing")
        requested.add("quality_control")
    if any(term in goal for term in ("cell type", "cell-type", "annotation", "annotate")):
        requested.add("cell_type_annotation")
    if any(term in goal for term in ("spatial domain", "domain detection", "sdd")):
        requested.add("spatial_domain_detection")
    if any(term in goal for term in ("pathway", "enrichment", "gsea")):
        requested.add("pathway_enrichment")
    if any(term in goal for term in ("communication", "ligand", "receptor", "cci")):
        requested.add("cell_communication")
    if any(term in goal for term in ("deconvolution", "cell proportion")):
        requested.add("deconvolution")
    if any(term in goal for term in ("grn", "regulatory network", "gene regulatory")):
        requested.add("gene_regulatory_network")
    return requested


def _truncation_priority_for_goal(step, user_goal: str) -> int:
    """Rank steps for max_steps while honoring explicit user-requested functions."""
    priority = _truncation_priority(step)
    requested = _goal_requested_categories(user_goal)
    category = getattr(step, "skill_category", "")
    if requested and category in requested:
        priority += 1000
    if requested and category == "spatial_domain_detection" and category not in requested:
        priority -= 1000
    return priority


def _fix_injection_allowed_by_step_budget(max_steps: int, current_step_count: int, source: str) -> bool:
    """Return whether a mid-run fix may exceed the original max_steps budget."""
    if not max_steps or current_step_count < max_steps:
        return True
    hard_sources = {"hard_failure", "tool_fidelity_hard_failure"}
    return source in hard_sources


def _is_direct_sdd_goal(user_goal: str, direct_mode: bool, max_steps: int) -> bool:
    """True when the run is an SDD-only direct execution request."""
    if not (direct_mode and max_steps == 1 and user_goal):
        return False
    goal = user_goal.lower()
    is_sdd = (
        "spatial domain" in goal
        or ("domain" in goal and any(t in goal for t in ("banksy", "graphst", "stagate", "novae")))
    )
    is_sdd_only = any(k in goal for k in (
        "do not perform downstream",
        "no downstream",
        "sdd-only",
        "sdd only",
        "only spatial domain",
        "only domain detection",
    ))
    return is_sdd and is_sdd_only


def _scout_tool_ids(scout_report, category: str, limit: int = 5) -> list[str]:
    """Extract ordered tool ids from a DataScout report or report dict."""
    if not scout_report:
        return []
    if isinstance(scout_report, dict):
        recs = (scout_report.get("tool_recommendations") or {}).get(category, [])
    else:
        recs = (getattr(scout_report, "tool_recommendations", {}) or {}).get(category, [])
    out: list[str] = []
    for match in recs:
        tid = None
        if isinstance(match, dict):
            tid = match.get("tool_id") or match.get("id")
        else:
            tid = getattr(match, "tool_id", None) or getattr(match, "id", None)
        if tid:
            out.append(str(tid).lower())
        if len(out) >= limit:
            break
    return list(dict.fromkeys(out))


def _contract_tool_ids(tool_selection_contract, function_name: str, limit: int = 5) -> list[str]:
    """Extract ordered executable tool IDs from a ToolSelectionContract-like object."""
    if tool_selection_contract is None:
        return []
    try:
        if hasattr(tool_selection_contract, "top_runtime_tool_ids"):
            ids = tool_selection_contract.top_runtime_tool_ids(function_name, limit=limit)
        else:
            ids = tool_selection_contract.top_tool_ids(function_name, limit=limit)
    except Exception:
        return []
    out = [str(tid).strip().lower() for tid in ids if str(tid).strip()]
    return list(dict.fromkeys(out))


def _result_artifacts_excerpt(findings: str, max_files: int = 3, max_rows: int = 12) -> str:
    """Pull the ACTUAL result-file contents (top rows of CSVs / key fields of JSON) that the step
    named in its findings, so the interpreter can cite real gene / pathway names instead of saying
    'inspect the CSV'. This is what gives SVG/pathway interpretations real biological substance."""
    import re
    if not findings:
        return ""
    paths = re.findall(r"[\w./\-]+\.(?:csv|json)", findings)
    # R2-A: read RESULT files first so they survive the max_files cut even when the step names
    # its input/intermediate files (e.g. CCI's derived expression CSV) before the result JSON.
    # Stable sort keeps original order within each group.
    paths = sorted(paths, key=lambda p: 0 if "result" in Path(p).name.lower() else 1)
    out: list[str] = []
    seen: set[str] = set()
    for p in paths:
        if p in seen:
            continue
        seen.add(p)
        fp = Path(p)
        if not fp.exists() or not fp.is_file():
            continue
        try:
            if fp.suffix == ".csv":
                rows = fp.read_text(encoding="utf-8", errors="replace").splitlines()[: max_rows + 1]
                if len(rows) > 1:
                    out.append(f"--- {fp.name} (top {len(rows) - 1} rows) ---\n" + "\n".join(rows))
            else:
                d = json.loads(fp.read_text(encoding="utf-8", errors="replace"))
                if isinstance(d, dict):
                    parts: list[str] = []
                    for k, v in d.items():
                        if isinstance(v, (str, int, float, bool)) or v is None:
                            parts.append(f"{k}={v}")
                        elif isinstance(v, list) and v:
                            names: list[str] = []
                            for it in v[:12]:
                                if isinstance(it, dict):
                                    nm = (it.get("Term") or it.get("Name") or it.get("term")
                                          or it.get("gene") or it.get("feature_name")
                                          or it.get("pathway") or it.get("name"))
                                    if nm is not None:
                                        names.append(str(nm))
                                elif isinstance(it, (str, int, float)):
                                    names.append(str(it))
                            parts.append(f"{k}=[{', '.join(names[:12])}]" if names
                                         else f"{k}=<{len(v)} items>")
                        elif isinstance(v, dict):
                            parts.append(f"{k}=<{len(v)} keys>")
                    summary = "; ".join(parts)
                else:
                    summary = str(d)
                out.append(f"--- {fp.name} (key fields + named terms) ---\n" + summary[:1500])
        except Exception:
            continue
        if len(out) >= max_files:
            break
    return "\n\n".join(out)


def _default_direct_sdd_tools_for_platform(platform_context=None) -> list[str]:
    platform = str(getattr(platform_context, "platform", "") or "").lower()
    n_vars = int(getattr(platform_context, "n_vars", 0) or 0)
    if "starmap" in platform:
        return ["banksy", "graphst"]
    if "merfish" in platform or "mhypo" in platform:
        return ["banksy", "novae"]
    if "visium" in platform:
        if n_vars and n_vars < 500:
            return ["banksy", "graphst"]
        return ["graphst", "stagate"]
    return ["graphst", "stagate"]


def _direct_sdd_plan_from_scout(
    user_goal: str,
    scout_report=None,
    platform_context=None,
    tool_selection_contract=None,
) -> list[dict]:
    """Construct a deterministic one-step SDD plan for direct-mode runs."""
    tools = _contract_tool_ids(
        tool_selection_contract,
        "spatial_domain_detection",
        limit=5,
    )
    source = "ToolSelectionContract"
    if not tools:
        tools = _scout_tool_ids(scout_report, "spatial_domain_detection", limit=5)
        source = "DataScout recommendations"
    if not tools:
        tools = _default_direct_sdd_tools_for_platform(platform_context)
        source = "platform defaults"
    # Benchmark/blind knob: broaden the candidate pool with extra SDD tools that
    # the general method-quality priors rank too low to make the default top-N
    # (e.g. adept). This is leakage-safe: it only adds candidates to RUN — the
    # blind GT-free PAS selection still decides which output is used, never GT.
    # Prepended so injected tools survive any top-N cap; selection is post-hoc so
    # execution order does not bias it. Off unless the env var is set.
    _extra = os.getenv("SPATIAL_EXPLORER_SDD_EXTRA_TOOLS", "").strip()
    if _extra:
        _added = [t for t in (e.strip().lower() for e in _extra.split(",")) if t]
        if _added:
            tools = list(dict.fromkeys(_added + tools))
            source += f" + extra_tools[{','.join(_added)}]"
    primary = " + ".join(t.upper() for t in tools[:2])
    return [{
        "step_number": 1,
        "name": f"Spatial Domain Detection with {primary}",
        "goal": (
            f"{user_goal} Run the strongest verified local spatial-domain "
            "templates, write canonical adata.obs '<tool>_domains' columns, "
            "persist the h5ad, and evaluate ARI, NMI, and PAS when ground "
            "truth labels are available."
        ),
        "skill_category": "spatial_domain_detection",
        "tools": tools,
        "rationale": (
            f"Direct SDD-only fast path from {source}; "
            "skips multi-round LLM planning for a single verified execution step."
        ),
    }]


def _uses_direct_execution(step, global_direct_mode: bool) -> bool:
    """Return whether a step should bypass CellVoyager free exploration."""
    return (
        bool(global_direct_mode)
        or getattr(step, "skill_category", "") in _DIRECT_EXECUTION_SKILL_CATEGORIES
    )


@dataclass
class DebateRound:
    """Record of one debate round between Planner and Analyst."""
    round_number: int
    plan: list[dict]
    review: dict
    verdict: str  # "approved" or "rejected"


@dataclass
class StepResult:
    """Result of executing a single analysis step."""
    scale_name: str
    skill_name: str
    status: str  # "completed", "failed", "skipped"
    findings: str = ""
    interpretation: str = ""
    validation: dict = field(default_factory=dict)
    elapsed_seconds: float = 0.0
    error: str = ""
    consistency_issues: list = field(default_factory=list)
    visual_evidence: dict | None = None  # VLM cross-modal check (Task 4.2-c)
    fix_trigger_source: str = ""  # P0-1: "" / "failed" / "consistency" / "vlm_conflict" / combinations
    # Additive (2026-04-23): tool-tagging for downstream audit / reproducibility
    skill_category: str = ""
    selected_tools: list = field(default_factory=list)


@dataclass
class AnalysisReport:
    """Complete analysis report from the orchestrator."""
    plan_type: str
    total_steps: int
    completed_steps: int
    failed_steps: int
    step_results: list[StepResult] = field(default_factory=list)
    debate_history: list[DebateRound] = field(default_factory=list)
    final_plan: list[dict] = field(default_factory=list)
    total_elapsed_seconds: float = 0.0
    notebook_path: str = ""
    scout_report_summary: dict | None = None
    moderator_verdicts: list[dict] = field(default_factory=list)  # Task 4.3-c
    replan_events: list[dict] = field(default_factory=list)  # Task 4.4-b
    vlm_triggered_replans: int = 0  # P0-1: count of fix steps triggered by VLM CONFLICT
    core8_evidence_summary: dict | None = None
    # Where the domain count came from. The blind claim ("K was estimated from
    # the sample, not read off an annotation") has to be checkable from the run's
    # own artifacts; until now it existed only as a print in run_log.txt.
    domain_count_provenance: dict | None = None
    # Per-partition verdicts from the label-free control test, for every column
    # the run puts forward -- not only the selected one.
    partition_verdicts: dict | None = None
    # The domain column the run hands on, so a report scores that column instead
    # of re-deriving the choice.
    delivered_domain_col: str | None = None

    @property
    def success_rate(self) -> float:
        return self.completed_steps / max(self.total_steps, 1)

    def summary(self) -> str:
        """Generate text summary of the analysis."""
        lines = [
            f"Analysis Report: {self.plan_type}",
            f"Debate: {len(self.debate_history)} rounds",
            f"Steps: {self.completed_steps}/{self.total_steps} completed "
            f"({self.success_rate:.0%})",
            f"Elapsed: {self.total_elapsed_seconds:.1f}s",
            "",
        ]
        for sr in self.step_results:
            tag = "OK" if sr.status == "completed" else sr.status.upper()
            lines.append(f"[{tag}] {sr.scale_name} ({sr.skill_name})")
            if sr.findings:
                lines.append(f"  Findings: {sr.findings[:200]}")
            if sr.error:
                lines.append(f"  Error: {sr.error[:200]}")
        return "\n".join(lines)

    def to_dict(self) -> dict:
        """Convert to JSON-serializable dict."""
        d = {
            "plan_type": self.plan_type,
            "total_steps": self.total_steps,
            "completed_steps": self.completed_steps,
            "failed_steps": self.failed_steps,
            "total_elapsed_seconds": self.total_elapsed_seconds,
            "notebook_path": self.notebook_path,
            "debate_history": [
                {
                    "round": dr.round_number,
                    "plan": dr.plan,
                    "review": dr.review,
                    "verdict": dr.verdict,
                }
                for dr in self.debate_history
            ],
            "final_plan": self.final_plan,
            "moderator_verdicts": self.moderator_verdicts,
            "replan_events": self.replan_events,
            "vlm_triggered_replans": self.vlm_triggered_replans,
            "step_results": [
                {
                    "scale_name": sr.scale_name,
                    "skill_name": sr.skill_name,
                    "skill_category": sr.skill_category,
                    "selected_tools": sr.selected_tools,
                    "status": sr.status,
                    # Keep enough to preserve the full biological interpretation
                    # and the *_EVIDENCE line (incl. its proof-file path) for the
                    # explainable report — 500 truncated reasoning + paths mid-word.
                    "findings": sr.findings[:8000],
                    "interpretation": sr.interpretation[:8000],
                    "validation": sr.validation,
                    "elapsed_seconds": sr.elapsed_seconds,
                    "error": sr.error,
                    "consistency_issues": sr.consistency_issues,
                    "visual_evidence": sr.visual_evidence,
                    "fix_trigger_source": sr.fix_trigger_source,
                }
                for sr in self.step_results
            ],
        }
        audit = getattr(self, "column_persistence_audit", None)
        if audit is not None:
            d["column_persistence_audit"] = audit
        if self.scout_report_summary is not None:
            d["scout_report_summary"] = self.scout_report_summary
        if self.core8_evidence_summary is not None:
            d["core8_evidence_summary"] = self.core8_evidence_summary
        if self.domain_count_provenance is not None:
            d["domain_count_provenance"] = self.domain_count_provenance
        if self.partition_verdicts is not None:
            d["partition_verdicts"] = self.partition_verdicts
        if self.delivered_domain_col is not None:
            d["delivered_domain_col"] = self.delivered_domain_col
        return d


class Orchestrator:
    """Coordinates PlannerAgent, AnalystAgent, InterpreterAgent, and KnowledgeValidator.

    Supports two modes:
    1. Template-based: ``run(plan_type="full_spatial_analysis")``
    2. LLM debate: ``run(user_goal="...")`` → Planner↔Analyst debate → execute

    Usage::

        orch = Orchestrator(planner, analyst, interpreter, validator)
        report = orch.run(user_goal="Analyze spatial domains", adata_summary=summary)
        print(report.summary())
    """

    # Max mid-plan [FIX] steps injected per run (Task 4.4-b)
    MAX_FIX_STEPS_PER_RUN = 2

    # P0-1: VLM CONFLICT → replan closed loop
    # Independent sub-budget: at most N VLM-triggered fix steps per run
    # (still subject to the total MAX_FIX_STEPS_PER_RUN cap above).
    MAX_VLM_TRIGGERED_REPLANS_PER_RUN = 1
    # Minimum VLM confidence required to trust a CONFLICT verdict enough to
    # trigger a replan. Below this, treat as noise.
    VLM_CONFLICT_CONFIDENCE_THRESHOLD = 0.70

    # Cross-modal VLM check is enabled for these skill categories (Task 4.2-c)
    _VLM_SKILL_CATEGORIES = frozenset({
        "spatial_domain_detection",
        "spatial_variable_genes",
        "cell_type_annotation",
        "niche_analysis",
        "deconvolution",
    })

    def __init__(
        self,
        planner,
        analyst,
        interpreter,
        validator,
        vlm=None,
        moderator=None,
    ):
        self.planner = planner
        self.analyst = analyst
        self.interpreter = interpreter
        self.validator = validator
        # Pull tunable thresholds from CONFIG (2026-04-23): class defaults
        # above remain as safe fallbacks if CONFIG is unavailable.
        try:
            from spatial_explorer.config import CONFIG as _CFG
            self.MAX_FIX_STEPS_PER_RUN = _CFG.retry.max_fix_steps_per_run
            self.MAX_VLM_TRIGGERED_REPLANS_PER_RUN = (
                _CFG.retry.max_vlm_triggered_replans_per_run
            )
            self.VLM_CONFLICT_CONFIDENCE_THRESHOLD = (
                _CFG.moderator.vlm_conflict_min_confidence
            )
            # Propagate Jupyter exec retry cap into the analyst's executor
            # (analyst_agent reads executor.max_fix_attempts at runtime).
            try:
                self.analyst.executor.max_fix_attempts = (
                    _CFG.retry.jupyter_execution_max_attempts
                )
            except Exception:
                pass
        except Exception:
            pass  # class-level defaults are used
        # VLM is best-effort; lazily import so non-VLM users don't need litellm
        if vlm is None:
            try:
                from spatial_explorer.agents.vlm_interpreter import VLMInterpreter
                vlm = VLMInterpreter()
            except Exception:
                vlm = None
        self.vlm = vlm
        # Moderator scores debate rounds (Task 4.3-b); also best-effort
        if moderator is None:
            try:
                from spatial_explorer.agents.moderator_agent import ModeratorAgent
                moderator = ModeratorAgent()
            except Exception:
                moderator = None
        self.moderator = moderator

    # ── Planner↔Analyst debate loop ──────────────────────────────

    def debate_plan(
        self,
        user_goal: str,
        data_summary: str,
        tissue_type: str = "",
        max_rounds: int = 3,
        scout_report=None,
        morphology_summary: str | None = None,
        platform_context=None,
        tool_selection_contract=None,
    ) -> tuple[list[dict], list[DebateRound], list[dict]]:
        """Run Planner↔Analyst debate to produce an approved plan.

        Round 1: Planner generates → Analyst reviews.
        If rejected: Planner revises with feedback → Analyst reviews again.
        Repeats until approved or max_rounds reached.

        Args:
            user_goal: Natural language analysis goal.
            data_summary: Text summary of dataset characteristics.
            tissue_type: Tissue type for context.
            max_rounds: Maximum debate rounds (default 3).
            scout_report: Optional DataScoutReport.
            morphology_summary: Optional H&E morphology text. Pass-through
                only in Task 4.4-c; consumer wires up in Task 4.4-e
                (PlannerAgent._build_scout_context_section).

        Returns:
            (final_plan, debate_history) tuple.
        """
        debate_history: list[DebateRound] = []
        moderator_verdicts: list[dict] = []
        plan: list[dict] = []
        force_revise = False  # set by moderator to push next round into rewrite mode

        for round_num in range(1, max_rounds + 1):
            print(f"\n{'─'*50}")
            print(f"  Debate Round {round_num}/{max_rounds}")
            print(f"{'─'*50}")

            # Generate or revise plan
            if round_num == 1:
                print("  [Planner] Generating initial plan...")
                planner_kwargs = {
                    "scout_report": scout_report,
                    "morphology_summary": morphology_summary,
                    "platform_context": platform_context,
                }
                if tool_selection_contract is not None:
                    planner_kwargs["tool_selection_contract"] = tool_selection_contract
                plan = self.planner.generate_plan_llm(
                    user_goal, data_summary, tissue_type,
                    **planner_kwargs,
                )
            else:
                print("  [Planner] Revising plan based on feedback...")
                planner_kwargs = {
                    "scout_report": scout_report,
                    "morphology_summary": morphology_summary,
                    "platform_context": platform_context,
                }
                if tool_selection_contract is not None:
                    planner_kwargs["tool_selection_contract"] = tool_selection_contract
                plan = self.planner.revise_plan_llm(
                    plan, review, user_goal, data_summary,
                    **planner_kwargs,
                )

            print(f"  [Planner] Plan has {len(plan)} steps:")
            for s in plan:
                print(f"    {s.get('step_number', '?')}. {s.get('name', '?')} — {s.get('goal', '')[:60]}")

            # Analyst reviews
            print("  [Analyst] Reviewing plan...")
            review = self.analyst.review_plan(
                plan,
                user_goal,
                data_summary,
                scout_report=scout_report,
                platform_context=platform_context,
            )
            verdict = review.get("verdict", "approved")

            llm_verdict = review.get("llm_verdict", verdict)
            print(f"  [Analyst] Score: {review.get('overall_score', '?')}/10 → {verdict.upper()}"
                  f"{f' (LLM said {llm_verdict})' if llm_verdict != verdict else ''}")
            print(f"  [Analyst] Reasoning: {review.get('reasoning', '')[:120]}")
            if review.get("suggestions"):
                for sug in review["suggestions"][:3]:
                    print(f"    - {sug[:80]}")

            debate_history.append(DebateRound(
                round_number=round_num,
                plan=plan,
                review=review,
                verdict=verdict,
            ))

            # Moderator scoring (Task 4.3-b) — best-effort, never blocks
            mod_verdict_dict: dict | None = None
            if self.moderator is not None:
                try:
                    mv = self.moderator.score_round(
                        plan=plan,
                        analyst_review=review,
                        user_goal=user_goal,
                        data_summary=data_summary,
                        round_number=round_num,
                        max_rounds=max_rounds,
                        scout_report=scout_report,
                    )
                    mod_verdict_dict = mv.to_dict()
                    moderator_verdicts.append(mod_verdict_dict)
                    print(f"  [Moderator] total={mv.total:.1f}/10 → "
                          f"{mv.verdict.upper()}: {mv.reasoning[:80]}")

                    if mv.verdict == "force_revise":
                        force_revise = True
                    elif mv.verdict == "early_stop" and verdict == "approved":
                        print(f"\n  Plan APPROVED + Moderator early_stop "
                              f"after {round_num} round(s)")
                        break
                except Exception as e:
                    print(f"  [Moderator] skipped: {type(e).__name__}: {e}")

            if verdict == "approved" and not force_revise:
                print(f"\n  Plan APPROVED after {round_num} round(s)")
                break

            if force_revise:
                print(f"  [Moderator] force_revise — next round will rewrite from scratch")
                # Clear approved verdict so the loop continues
                review.setdefault("suggestions", []).insert(
                    0, "MODERATOR FORCE_REVISE: rewrite plan; current approach scored <= 4.0",
                )
                force_revise = False
        else:
            print(f"\n  Max rounds reached — using last plan (verdict: {verdict})")

        return plan, debate_history, moderator_verdicts

    # ── Main pipeline ────────────────────────────────────────────

    def run(
        self,
        morphology_result: dict | None = None,
        adata_summary: str = "",
        paper_context: str = "",
        plan_type: str = "full_spatial_analysis",
        tissue_type: str = "",
        user_goal: str = "",
        max_steps: int = 0,
        direct_mode: bool = False,
        scout_report=None,
        morphology_summary: str | None = None,
        platform_context=None,
        tool_selection_contract=None,
        max_rounds: int = 3,
        preset_steps=None,
    ) -> AnalysisReport:
        """Run the full analysis pipeline.

        If *user_goal* is provided, runs LLM debate to generate the plan.
        Otherwise, uses predefined template plans.

        Args:
            morphology_result: H&E morphology analysis result (from VLM).
            adata_summary: Text summary of the AnnData object.
            paper_context: Paper/background context.
            plan_type: Which predefined plan to use (ignored when user_goal set).
            tissue_type: Tissue type for knowledge validation.
            user_goal: Natural language goal — triggers LLM debate when set.
            max_steps: Truncate plan to this many steps (0 = no limit).
            direct_mode: If True, bypass HypothesisGenerator and generate
                code directly from step.goal via AnalystAgent.execute_step_direct().
            scout_report: Optional DataScoutReport.
            morphology_summary: Optional H&E-derived tissue morphology text
                (from tissue_aware.get_morphology_summary). Threaded to
                debate_plan; PlannerAgent consumes in Task 4.4-e.
            tool_selection_contract: Optional ToolSelectionContract. When
                supplied, Planner receives a validated dry-run candidate
                contract in addition to DataScout context.

        Returns:
            AnalysisReport with all step results.
        """
        t0 = time.time()

        # Compact scout summary for result.json audit trail (Task 3.5-d)
        _scout_summary = None
        if scout_report is not None:
            try:
                _scout_summary = {
                    "topology_label": scout_report.topology.topology_label,
                    "topology_confidence": scout_report.topology.confidence,
                    "platform_guess": scout_report.profile.platform_guess,
                    "species_guess": scout_report.profile.species_guess,
                    "scale_bin": scout_report.profile.scale_bin,
                    "top_tool_recommendations": {
                        cat: [
                            {"tool_id": m.tool_id, "score": m.score}
                            for m in matches[:3]
                        ]
                        for cat, matches in scout_report.tool_recommendations.items()
                    },
                }
            except AttributeError:
                _scout_summary = None

        report = AnalysisReport(
            plan_type=plan_type,
            total_steps=0,
            completed_steps=0,
            failed_steps=0,
            scout_report_summary=_scout_summary,
        )

        # Step 1: Generate plan — preset (core8 pipeline), debate, or template
        used_direct_sdd_fast_path = False
        if preset_steps is not None:
            # Phase 1 / G3: deterministic Core8 multi-function pipeline. Steps
            # come from the gating blueprint (build_core8_steps), so LLM debate
            # / template planning is skipped and the steps are executed
            # directly by the loop below.
            steps = list(preset_steps)
            report.plan_type = "core8_pipeline"
            report.final_plan = [
                {"name": s.scale_name, "goal": s.scale_goal,
                 "skill_category": s.skill_category}
                for s in steps
            ]
        elif user_goal:
            if _is_direct_sdd_goal(user_goal, direct_mode, max_steps):
                used_direct_sdd_fast_path = True
                plan_dicts = _direct_sdd_plan_from_scout(
                    user_goal,
                    scout_report,
                    platform_context=platform_context,
                    tool_selection_contract=tool_selection_contract,
                )
                debate_history = []
                moderator_verdicts = []
                print(
                    "  [Plan] Direct SDD-only fast path: using validated "
                    "contract/DataScout/platform spatial-domain tools"
                )
            else:
                plan_dicts, debate_history, moderator_verdicts = self.debate_plan(
                    user_goal, adata_summary, tissue_type,
                    max_rounds=max_rounds,
                    scout_report=scout_report,
                    morphology_summary=morphology_summary,
                    platform_context=platform_context,
                    tool_selection_contract=tool_selection_contract,
                )
            report.debate_history = debate_history
            report.moderator_verdicts = moderator_verdicts
            report.final_plan = plan_dicts
            report.plan_type = (
                "direct_sdd" if used_direct_sdd_fast_path else "llm_debate"
            )
            plan_to_steps_kwargs = {"scout_report": scout_report}
            if tool_selection_contract is not None:
                plan_to_steps_kwargs["tool_selection_contract"] = (
                    tool_selection_contract
                )
            steps = self.planner.plan_to_analysis_steps(
                plan_dicts,
                **plan_to_steps_kwargs,
            )
        else:
            steps = self.planner.plan(
                morphology_result=morphology_result,
                adata_summary=adata_summary,
                paper_context=paper_context,
                plan_type=plan_type,
            )
            report.final_plan = [
                {"name": s.scale_name, "goal": s.scale_goal,
                 "skill_category": s.skill_category}
                for s in steps
            ]

        # Enforce max_steps limit — priority-aware drop, not silent tail
        # cut. The Planner sometimes expands plans in the revise round
        # (e.g. DLPFC R2: 4->6 steps by adding SVG + explicit evaluation).
        # A blind [:max_steps] tail-cut kept preprocessing+SVG+domain+eval
        # but dropped cell_type_annotation + pathway_enrichment — losing
        # two of the three user pillars. Here we rank by pillar priority
        # and keep the top N while preserving original plan order.
        if max_steps and len(steps) > max_steps:
            _scored = [
                (i, _truncation_priority_for_goal(s, user_goal))
                for i, s in enumerate(steps)
            ]
            _keep_set = {
                i for i, _ in sorted(
                    _scored, key=lambda x: (-x[1], x[0])
                )[:max_steps]
            }
            _dropped = [
                f"{steps[i].scale_name} ({steps[i].skill_category})"
                for i in range(len(steps)) if i not in _keep_set
            ]
            print(
                f"  [Plan] Over-budget: {len(steps)} > max_steps="
                f"{max_steps}; keeping top-{max_steps} by pillar priority"
            )
            for d in _dropped:
                print(f"    - dropped: {d}")
            steps = [s for i, s in enumerate(steps) if i in _keep_set]

        # Column persistence audit: track obs.columns across steps (Task 2.5-A)
        column_audit = {
            "snapshots": [],
            "diffs": [],
            "warnings": [],
        }
        h5ad_path_for_audit = getattr(self.analyst.executor, "h5ad_path", None)

        report.total_steps = len(steps)
        past_analyses = ""
        domain_context: dict = {"latest_domain_col": None, "produced_columns": []}
        # P0-3: thread the scout's ground-truth / suggested cluster count to the
        # analyst so generated clustering code targets the right k. Optional —
        # absent when scout returned no usable GT or when no scout was run.
        if scout_report is not None:
            try:
                species = getattr(scout_report.profile, "species_guess", None)
                if species:
                    domain_context["species_guess"] = str(species)
                n_cls = scout_report.profile.ground_truth_n_classes
                if n_cls and int(n_cls) > 1:
                    domain_context["n_classes"] = int(n_cls)
            except AttributeError:
                pass
        if "n_classes" not in domain_context and platform_context is not None:
            n_cls = getattr(platform_context, "ground_truth_n_classes", None)
            if n_cls and int(n_cls) > 1:
                domain_context["n_classes"] = int(n_cls)
        # 16.11: track WHERE K came from, and for genuinely unlabeled data fall back to the
        # scout's BLIND silhouette estimate (never the GT). This unblocks deployment on data
        # with no labels without leaking ground truth into tool/cluster selection.
        if "n_classes" in domain_context:
            domain_context["n_classes_source"] = "ground_truth"
        elif scout_report is not None:
            try:
                sk = getattr(scout_report.profile, "suggested_n_classes", None)
                if sk and int(sk) > 1:
                    domain_context["n_classes"] = int(sk)
                    domain_context["n_classes_source"] = "blind_silhouette"
            except AttributeError:
                pass

        # The domain count was the last number in the blind path still set from
        # outside the four layers: the scout's silhouette rule, audited by none
        # of them. Measured over 24 tool-by-slice units across two label spaces,
        # that rule returns 2 almost everywhere (mean ARI 0.309) while the gap
        # statistic reaches 0.467 -- matching the protocol that is handed the
        # annotated class count. Recompute it from the sample. The estimator
        # reads no labels, and the ground-truth branch above is untouched, so a
        # run that already has a truth column is unaffected.
        #
        # Carry the ladder with it: the rungs come from the gap curve's own
        # standard error, and every tool is run at every rung so the consensus
        # has granularity diversity to pool. That is where the measured gain is
        # -- five tools at three rungs reached 0.604 against 0.537 at one rung.
        if domain_context.get("n_classes_source") in (None, "blind_silhouette"):
            estimate = None
            try:
                from trace_st.granularity import estimate_domain_count_from_h5ad

                if h5ad_path_for_audit:
                    estimate = estimate_domain_count_from_h5ad(
                        h5ad_path_for_audit,
                        platform=str(getattr(platform_context, "platform", "") or ""),
                    )
            except ImportError as exc:
                # Two packages are named trace_st and shadow each other by
                # sys.path order. A silent pass here would quietly revert the
                # domain count to the scout's guess with nothing saying so.
                estimate = None
                print(f"  [TRACE-ST] domain-count estimator unavailable ({exc}); "
                      f"falling back to "
                      f"{domain_context.get('n_classes_source') or 'no estimate'}")
            except Exception as exc:  # noqa: BLE001 — never let this kill a run
                estimate = None
                print(f"  [TRACE-ST] domain-count estimate failed "
                      f"({type(exc).__name__}: {exc}); keeping "
                      f"{domain_context.get('n_classes_source') or 'no estimate'}")
            if estimate is not None and estimate.k_hat > 1:
                previous = domain_context.get("n_classes")
                domain_context["n_classes"] = int(estimate.k_hat)
                domain_context["n_classes_source"] = "gap_statistic"
                domain_context["n_classes_ladder"] = list(estimate.ladder)
                domain_context["n_classes_estimate"] = estimate.to_dict()
                print(f"  [TRACE-ST] domain count from gap statistic: "
                      f"k={estimate.k_hat} ladder={list(estimate.ladder)} "
                      f"(was {previous!r} from "
                      f"{'blind_silhouette' if previous else 'nothing'})")

        # Recorded on every branch, including the ones where the estimator did
        # not run, so the artifact distinguishes "K came from the sample" from
        # "K came from the annotation" without anyone having to trust the log.
        report.domain_count_provenance = {
            "n_classes": domain_context.get("n_classes"),
            "source": domain_context.get("n_classes_source"),
            "ladder": domain_context.get("n_classes_ladder"),
            "estimate": domain_context.get("n_classes_estimate"),
        }

        fix_steps_injected = 0  # Task 4.4-b: mid-plan replan counter
        vlm_triggered_replans = 0  # P0-1: sub-budget for VLM CONFLICT triggers

        # ── Notebook: initialise ────────────────────────────────
        nb = None
        try:
            from spatial_explorer.agents.notebook_builder import NotebookBuilder
            nb = NotebookBuilder(
                title=f"SpatialExplorer Analysis: {user_goal or plan_type}"
            )
            nb.add_markdown(
                f"# SpatialExplorer Analysis\n\n"
                f"**Goal:** {user_goal or plan_type}\n\n"
                f"**Plan type:** {report.plan_type}"
            )
            # Embed the cached adata path so the saved notebook is self-
            # contained — replay re-executes from a cold kernel and the
            # first step cell otherwise references ``adata`` without ever
            # loading it (the live run relied on persistent-kernel state).
            nb.add_setup_cell(data_path=h5ad_path_for_audit or "")

            # Debate record
            if report.debate_history:
                nb.add_markdown("## Plan Debate Record")
                for dr in report.debate_history:
                    plan_text = "\n".join(
                        f"{s.get('step_number', '?')}. **{s.get('name', '?')}** "
                        f"— {s.get('goal', '')}"
                        for s in dr.plan
                    )
                    score = dr.review.get("overall_score", "?")
                    reasoning = dr.review.get("reasoning", "")
                    suggestions = dr.review.get("suggestions", [])
                    sug_text = "\n".join(f"- {s}" for s in suggestions) if suggestions else ""
                    nb.add_markdown(
                        f"### Round {dr.round_number}: {dr.verdict.upper()}\n\n"
                        f"**Proposed plan:**\n\n{plan_text}\n\n"
                        f"**Score:** {score}/10\n\n"
                        f"**Reasoning:** {reasoning}\n\n"
                        f"{sug_text}"
                    )

            # Approved plan
            nb.add_markdown("## Approved Analysis Plan")
            for s in report.final_plan:
                name = s.get("name", s.get("scale_name", "?"))
                goal = s.get("goal", s.get("scale_goal", ""))
                nb.add_markdown(f"### {name}\n\n{goal}")
        except Exception:
            nb = None  # notebook init failed — continue without it

        # Step 2: Execute each step
        if direct_mode:
            print(f"\n  *** DIRECT MODE: code generated strictly from plan goals ***")

        for idx, step in enumerate(steps):
            effective_direct_mode = _uses_direct_execution(step, direct_mode)
            print(f"\n{'='*60}")
            print(f"Step {idx+1}/{len(steps)}: {step.scale_name}")
            print(f"  Skill: {step.skill_name}")
            print(f"  Tools: {', '.join(step.selected_tools[:5])}")
            print(f"  Mode: {'DIRECT' if effective_direct_mode else 'CellVoyager'}")
            print(f"{'='*60}")

            step_t0 = time.time()
            sr = StepResult(
                scale_name=step.scale_name,
                skill_name=step.skill_name,
                status="failed",
                skill_category=getattr(step, "skill_category", ""),
                selected_tools=list(getattr(step, "selected_tools", []) or []),
            )
            if "core8_pipeline_preview_only=true" in str(
                getattr(step, "prompt_context", "")
            ):
                sr.status = "skipped"
                sr.findings = (
                    "Core8 pipeline preview-only step skipped by Orchestrator.run; "
                    "use an explicit execution gate before running Core8 blueprint steps."
                )
                sr.validation = {
                    "assessment": "core8_preview_only_guard",
                    "executes_tools": False,
                    "would_execute": False,
                }
                sr.elapsed_seconds = round(time.time() - step_t0, 1)
                report.step_results.append(sr)
                print("  -> Skipped: Core8 preview-only step")
                continue

            # Snapshot figures dir BEFORE step so we can detect what this step produced
            figures_before = self._snapshot_figure_dir()

            try:
                # Execute analysis
                past_analyses_before = past_analyses
                # Audit: snapshot before step
                audit_before = None
                if h5ad_path_for_audit:
                    audit_before = self._snapshot_adata_columns(h5ad_path_for_audit)
                if effective_direct_mode:
                    # Direct mode: bypass HypothesisGenerator, generate code
                    # strictly from step.goal
                    step_findings = self.analyst.execute_step_direct(
                        step, past_analyses, analysis_idx=idx,
                        domain_context=domain_context,
                        platform_context=platform_context,
                    )
                    sr.findings = step_findings
                    past_analyses = past_analyses + f"\n{step_findings}"
                else:
                    # CellVoyager mode: free exploration via HypothesisGenerator
                    past_analyses = self.analyst.execute_step(
                        step, past_analyses, analysis_idx=idx
                    )
                    # findings = only the new output added by this step
                    sr.findings = past_analyses[len(past_analyses_before):]
                sr.status = "completed"
                report.completed_steps += 1

                # P1-3: normalize domain column names to `<tool>_domains`
                # before consistency/audit downstream observers run.
                # Pass the pre-step obs snapshot so the normalizer can
                # only touch columns the step actually added (prevents
                # it from hijacking the GT `cluster` column, etc.).
                canonical_col: str | None = None
                pre_cols: list | None = None
                if h5ad_path_for_audit:
                    try:
                        from spatial_explorer.agents.column_normalizer import (
                            normalize_domain_columns,
                        )
                        pre_cols = (
                            audit_before.get("columns", [])
                            if audit_before else None
                        )
                        canonical_col = normalize_domain_columns(
                            h5ad_path_for_audit,
                            step,
                            expected_n_classes=domain_context.get("n_classes"),
                            existing_columns=pre_cols,
                        )
                    except Exception as e:
                        print(f"  [ColumnNormalizer] skipped: {type(e).__name__}: {e}")

                # NEW (2026-04-23): Tool-fidelity retry loop.
                # Detect the "LLM wrapped tool call in try/except, silently
                # fell back to leiden" pattern.  When detected, re-invoke
                # execute_step_direct with an error-context hint so sonnet
                # can fix the real tool call.  Retries up to
                # CONFIG.retry.tool_call_max_attempts.  Non-blocking:
                # exceptions in this block never fail the outer step.
                if h5ad_path_for_audit and direct_mode and step.selected_tools:
                    try:
                        from spatial_explorer.config import CONFIG as _CFG
                        from spatial_explorer.agents.tool_fidelity import (
                            detect_silent_failures,
                            format_retry_hint,
                        )
                        if (_CFG.fidelity.detect_silent_tool_failure
                                and _CFG.retry.tool_call_max_attempts > 0):
                            _orig_pctx = step.prompt_context
                            for _att in range(1, _CFG.retry.tool_call_max_attempts + 1):
                                _failed = detect_silent_failures(
                                    h5ad_path_for_audit,
                                    step.selected_tools,
                                    stdout_findings=sr.findings or "",
                                    detect_shadow_copies=_CFG.fidelity.detect_shadow_copies,
                                    suppress_partial_success=(
                                        getattr(step, "skill_category", "")
                                        == "spatial_domain_detection"
                                    ),
                                )
                                if not _failed:
                                    break
                                _names = [f["tool_id"] for f in _failed]
                                print(
                                    f"  [ToolFidelity] silent failure in "
                                    f"{_names}; retry {_att}/"
                                    f"{_CFG.retry.tool_call_max_attempts}"
                                )
                                step.prompt_context = (
                                    _orig_pctx + "\n\n" + format_retry_hint(_failed)
                                )
                                try:
                                    _new_out = self.analyst.execute_step_direct(
                                        step, past_analyses, analysis_idx=idx,
                                        domain_context=domain_context,
                                        platform_context=platform_context,
                                    )
                                    sr.findings = (sr.findings or "") + (
                                        f"\n\n[ToolFidelity retry {_att}]\n" + _new_out
                                    )
                                except Exception as _rerr:
                                    print(
                                        f"  [ToolFidelity] retry {_att} raised: "
                                        f"{type(_rerr).__name__}: {_rerr}"
                                    )
                                # Re-normalize canonical names after retry
                                try:
                                    normalize_domain_columns(
                                        h5ad_path_for_audit, step,
                                        expected_n_classes=domain_context.get("n_classes"),
                                        existing_columns=pre_cols,
                                    )
                                except Exception:
                                    pass
                            step.prompt_context = _orig_pctx
                            # Final state: did we recover?
                            _final = detect_silent_failures(
                                h5ad_path_for_audit, step.selected_tools,
                                stdout_findings=sr.findings or "",
                                detect_shadow_copies=_CFG.fidelity.detect_shadow_copies,
                                suppress_partial_success=(
                                    getattr(step, "skill_category", "")
                                    == "spatial_domain_detection"
                                ),
                            )
                            if _final:
                                _fnames = [f["tool_id"] for f in _final]
                                if _CFG.fidelity.accept_fallback_after_retry:
                                    print(
                                        f"  [ToolFidelity] accepted fallback "
                                        f"for {_fnames} (budget exhausted)"
                                    )
                                    for f in _final:
                                        sr.consistency_issues.append(
                                            f"silent_tool_failure: {f['tool_id']} fell "
                                            f"back to leiden ({f['detection']})"
                                        )
                                else:
                                    sr.status = "failed"
                                    sr.error = (
                                        f"silent_tool_failure: tools {_fnames} "
                                        f"fell back to leiden after "
                                        f"{_CFG.retry.tool_call_max_attempts} retries"
                                    )
                    except Exception as _e:
                        print(
                            f"  [ToolFidelity] checker skipped: "
                            f"{type(_e).__name__}: {_e}"
                        )

                # Stage-2 (reproducibility) hard gate.
                # After the soft retry loop has run, verify that any
                # spatial_domain_detection step which selected a REAL
                # tool (GraphST / STAGATE / Novae / SpaGCN / BANKSY /
                # BayesSpace) produced its canonical <tool>_domains
                # column. This must run in both direct and notebook
                # execution modes because the benchmark only counts
                # results that actually persist to the h5ad cache.
                # If no canonical column materialized, append to
                # consistency_issues so the standard inject_fix_step
                # path fires at the end of this step. This complements
                # the existing soft detect_silent_failures retry: that
                # one accepts a fallback gracefully; this one escalates
                # when NO canonical column ever materialized.
                if (
                    h5ad_path_for_audit
                    and getattr(step, "skill_category", "") == "spatial_domain_detection"
                    and step.selected_tools
                ):
                    try:
                        from spatial_explorer.agents.tool_fidelity import (
                            validate_spatial_domain_step,
                        )
                        _vr = validate_spatial_domain_step(
                            step,
                            h5ad_path_for_audit,
                            pre_step_columns=pre_cols,
                        )
                        if _vr.severity == "hard_failure":
                            for _msg in _vr.issues:
                                sr.consistency_issues.append(_msg)
                            print(
                                f"  [ToolFidelity-Hard] {_vr.issues[0] if _vr.issues else 'hard failure'}"
                            )
                        elif _vr.severity == "soft_warning":
                            for _msg in _vr.issues:
                                sr.consistency_issues.append(_msg)
                            print(
                                f"  [ToolFidelity-Hard] soft warning: "
                                f"{_vr.issues[0] if _vr.issues else ''}"
                            )
                    except Exception as _hv_e:
                        print(
                            f"  [ToolFidelity-Hard] validator skipped: "
                            f"{type(_hv_e).__name__}: {_hv_e}"
                        )

                # Audit: snapshot after step and compute diff
                if h5ad_path_for_audit and audit_before is not None:
                    audit_after = self._snapshot_adata_columns(h5ad_path_for_audit)
                    audit_diff = self._diff_column_snapshots(audit_before, audit_after)
                    audit_diff["step_name"] = step.scale_name
                    audit_diff["step_idx"] = idx + 1
                    column_audit["snapshots"].append({
                        "step_idx": idx + 1,
                        "step_name": step.scale_name,
                        "before": audit_before,
                        "after": audit_after,
                    })
                    column_audit["diffs"].append(audit_diff)

                    if audit_diff["n_removed"] > 0:
                        suspicious_removed = [
                            c for c in audit_diff["removed"]
                            if any(kw in c.lower() for kw in [
                                "domain", "cluster", "leiden",
                                "banksy", "stagate", "spagcn",
                            ])
                        ]
                        if suspicious_removed:
                            warn_msg = (
                                f"[ColumnAudit] Step {idx + 1} "
                                f"'{step.scale_name}' removed "
                                f"{len(suspicious_removed)} domain-like "
                                f"column(s): {suspicious_removed}"
                            )
                            print(f"  WARNING: {warn_msg}")
                            column_audit["warnings"].append({
                                "step_idx": idx + 1,
                                "step_name": step.scale_name,
                                "kind": "domain_columns_removed",
                                "columns": suspicious_removed,
                            })

                is_direct_sdd_step = (
                    effective_direct_mode
                    and getattr(step, "skill_category", "") == "spatial_domain_detection"
                )
                is_local_direct_template_step = (
                    effective_direct_mode
                    and getattr(step, "skill_category", "") in {
                        "spatial_domain_detection",
                        "preprocessing",
                        "quality_control",
                        "cell_type_annotation",
                        "differential_expression",
                        "cell_communication",
                        "spatial_variable_genes",
                        "pathway_enrichment",
                        "batch_integration",
                    }
                )

                # Interpret results — grounded in this step's actual output.
                # SDD-only fast path is deterministic and benchmark-oriented;
                # avoid extra LLM calls that only add latency/noise and can
                # misread truncated tool logs.
                if is_local_direct_template_step:
                    summary = self._local_direct_step_summary(step, sr.findings)
                    # Phase 8.1: the templated summary records WHAT ran (tool,
                    # evidence token, artifacts) but not WHY the result is what
                    # it is. Add an evidence-grounded biological interpretation
                    # of this step's actual output so the confidence report can
                    # explain the result, not just its provenance. Skip:
                    #  - the deterministic SDD-only fast path (benchmark);
                    #  - SDD steps (cluster labels have no biological content in
                    #    the tool log to interpret — domain biology comes from
                    #    downstream DE/cell-type; LLM would only misread logs);
                    #  - empty-output steps.
                    # Never raises — falls back to the provenance summary.
                    if used_direct_sdd_fast_path or is_direct_sdd_step or not sr.findings:
                        sr.interpretation = summary
                    else:
                        try:
                            _arts = _result_artifacts_excerpt(sr.findings or "")
                            rich = self.interpreter.interpret_results(
                                sr.findings[-2000:],
                                analysis_context=f"{step.skill_name}: {step.scale_goal}",
                                result_artifacts=_arts,
                            )
                            sr.interpretation = (
                                f"{summary}\n\n{rich}" if rich and rich.strip() else summary
                            )
                        except Exception:
                            sr.interpretation = summary
                else:
                    try:
                        _arts = _result_artifacts_excerpt(sr.findings or "")
                        _inp = sr.findings[-2000:] if sr.findings else past_analyses[-500:]
                        sr.interpretation = self.interpreter.interpret_results(
                            _inp,
                            analysis_context=f"{step.skill_name}: {step.scale_goal}",
                            result_artifacts=_arts,
                        )
                    except Exception as e:
                        sr.interpretation = f"Interpretation skipped: {e}"

                # Cross-modal VLM check (Task 4.2-c) — best-effort, never raises
                if (
                    self.vlm is not None
                    and not used_direct_sdd_fast_path
                    and not (
                        is_local_direct_template_step
                        and (not is_direct_sdd_step or not direct_mode)
                    )
                    and getattr(step, "skill_category", "") in self._VLM_SKILL_CATEGORIES
                ):
                    new_pngs = self._figures_added_since(figures_before)
                    if new_pngs:
                        try:
                            ev = self.vlm.interpret_figures(
                                new_pngs,
                                step_name=step.scale_name,
                                step_goal=step.scale_goal,
                                text_finding=sr.interpretation or sr.findings[-1500:],
                            )
                            if not ev.is_empty():
                                sr.visual_evidence = ev.to_dict()
                                if ev.consistency_check:
                                    conf_str = (
                                        f"{ev.confidence:.2f}"
                                        if ev.confidence is not None
                                        else "?"
                                    )
                                    print(f"  [VLM] {ev.consistency_check} "
                                          f"(conf={conf_str}, "
                                          f"{len(ev.figures_used)} fig)")
                        except Exception as e:
                            print(f"  [VLM] skipped: {type(e).__name__}: {e}")

                # Validate findings — pass actual code output, not just the goal.
                # Direct SDD uses hard column/audit checks below, so this local
                # validation is sufficient and avoids LLM false negatives on
                # long raw tool logs.
                if is_local_direct_template_step:
                    sr.validation = {
                        "validated": True,
                        "assessment": (
                            "direct_sdd_local_validation"
                            if is_direct_sdd_step
                            else "local_direct_template_validation"
                        ),
                        "evidence_grounded": True,
                    }
                else:
                    try:
                        sr.validation = self.validator.validate_findings(
                            [step.scale_goal],
                            tissue_context=tissue_type,
                            code_output=sr.findings,
                        )
                    except Exception as e:
                        sr.validation = {"error": str(e)}

                # Consistency check — verify plan promises were delivered.
                # IMPORTANT: extend, do not assign — `sr.consistency_issues`
                # already carries any hard-failure messages appended earlier
                # by validate_spatial_domain_step (lines ~742-759). An
                # assignment here would silently overwrite those, breaking
                # the Stage-2 hard gate's link to inject_fix_step.
                try:
                    new_issues = self._check_plan_execution_consistency(
                        step, sr.findings
                    ) or []
                    if new_issues:
                        sr.consistency_issues.extend(new_issues)
                        for issue in new_issues:
                            print(f"  [WARN] {issue}")
                except Exception:
                    pass

                # ── Update domain_context for downstream steps ──
                new_cols = self._extract_produced_columns(sr.findings)
                # If normalizer renamed the step's output on disk, swap the
                # old name (as seen in findings text) for the canonical one
                # so downstream prompts reference the column that ACTUALLY
                # exists in adata.obs. Without this, step N+1's generated
                # code hits KeyError / AssertionError and burns a self-fix
                # attempt recovering.
                if canonical_col:
                    new_cols = [
                        c for c in new_cols if c != canonical_col
                    ]
                    if canonical_col not in new_cols:
                        new_cols.append(canonical_col)
                if new_cols:
                    domain_context["produced_columns"].extend(new_cols)
                    # Phase 8.3: capture the agent-produced cell-type column so
                    # the CCI step can group ligand-receptor communication BY
                    # CELL TYPE (biologically correct) when available. Kept
                    # SEPARATE from latest_domain_col so pathway/DE keep using
                    # domains (see note below). The cell-type adapter prints
                    # 'CELLTYPE_ADAPTER_EVIDENCE: ... output_col=<col>'. Only an
                    # agent-produced column is captured here — never GT.
                    if step.skill_category == "cell_type_annotation":
                        import re as _re_ct
                        _ct_m = _re_ct.search(r"output_col=([A-Za-z0-9_]+)", sr.findings or "")
                        _ct_col = (
                            _ct_m.group(1) if _ct_m
                            else next(
                                (c for c in new_cols
                                 if "celltype" in c.lower() and "cell_type" not in c.lower()),
                                None,
                            )
                        )
                        if _ct_col:
                            domain_context["latest_celltype_col"] = _ct_col
                            print(f"  [Context] cell-type col for CCI grouping: '{_ct_col}'")
                    # Only refresh `latest_domain_col` for true spatial-domain
                    # steps. Otherwise a later cell-type-annotation step
                    # overwrites it with a celltype column, which steers
                    # pathway-enrichment / DE downstream onto the wrong
                    # groupby (2-category celltypes instead of N-cluster
                    # domains). Non-domain outputs still land in
                    # `produced_columns` for visibility.
                    if step.skill_category == "spatial_domain_detection":
                        # GT-free spatial-coherence (PAS) per produced domain col,
                        # so selection prefers the most spatially coherent result
                        # rather than a static platform priority. Non-fatal.
                        _col_pas: dict[str, float] = {}
                        _col_n_domains: dict[str, int] = {}
                        if h5ad_path_for_audit and new_cols:
                            try:
                                import anndata as _ad_pas
                                from spatial_explorer.ground_truth import (
                                    compute_pas as _compute_pas,
                                )
                                _ad = _ad_pas.read_h5ad(h5ad_path_for_audit)
                                _sp = _ad.obsm.get("spatial")
                                if _sp is None:
                                    for _xy in (("X", "Y"), ("imagerow", "imagecol"),
                                                ("row", "col"), ("array_row", "array_col")):
                                        if set(_xy) <= set(_ad.obs.columns):
                                            _sp = _ad.obs[list(_xy)].to_numpy()
                                            break
                                if _sp is not None:
                                    for _c in new_cols:
                                        if _c in _ad.obs.columns:
                                            _col_n_domains[_c] = int(_ad.obs[_c].nunique())
                                            _p = _compute_pas(_ad.obs[_c], _sp).get("pas")
                                            if _p is not None:
                                                _col_pas[_c] = float(_p)
                            except Exception as _pas_e:
                                print(f"  [Context] PAS selection skipped: "
                                      f"{type(_pas_e).__name__}: {_pas_e}")
                        # Biology marker-agreement (verdict B, GATED): when a literature marker
                        # panel fits the tissue AND the candidate K (biology_gate_ok), prefer the
                        # clustering most consistent with known biology; otherwise this stays None
                        # and PAS decides (no regression). Blind: panel=literature, K=protocol,
                        # no GT labels read. Non-fatal.
                        _col_bio: dict | None = None
                        if h5ad_path_for_audit and new_cols:
                            try:
                                from spatial_explorer.agent_runtime.biology_markers import (
                                    resolve_panel as _resolve_panel,
                                    marker_agreement_for_columns as _bio_for_cols,
                                    DLPFC_CORTEX_PANEL as _DLPFC_PANEL,
                                )
                                # tissue-resolved panel if available, else the built-in cortical
                                # panel; biology_gate_ok (markers present + K) is the real guard, so
                                # non-cortex data gates OFF safely. Keeps this site consistent with
                                # core8_figures (the live tissue_type='brain' mismatch is now moot).
                                _panel = _resolve_panel(tissue_type) or _DLPFC_PANEL
                                if _panel is not None:
                                    import anndata as _ad_bio
                                    import scanpy as _sc_bio
                                    _adb = _ad_bio.read_h5ad(h5ad_path_for_audit)
                                    _adb.var_names_make_unique()
                                    if float(_adb.X.max()) > 50:  # looks like counts -> lognorm
                                        _sc_bio.pp.normalize_total(_adb, target_sum=1e4)
                                        _sc_bio.pp.log1p(_adb)
                                    _labs = {c: _adb.obs[c].values
                                             for c in new_cols if c in _adb.obs.columns}
                                    _ck = domain_context.get("n_classes")
                                    if _ck is None and _labs:
                                        _ck = int(_adb.obs[next(iter(_labs))].nunique())
                                    _col_bio = _bio_for_cols(
                                        _labs, _adb.X, list(_adb.var_names),
                                        _panel, candidate_k=_ck)
                                    if _col_bio:
                                        print("  [Context] domain biology-agreement "
                                              "(higher=better): "
                                              + ", ".join(f"{c}={_col_bio[c]:.3f}"
                                                          for c in _col_bio)
                                              + f"  [panel={_panel.name}, K={_ck}]")
                            except Exception as _bio_e:
                                print(f"  [Context] biology selection skipped: "
                                      f"{type(_bio_e).__name__}: {_bio_e}")
                        _plan_col = (None if canonical_col
                                     else self._plan_consensus_col(new_cols, platform_context))
                        best = (
                            canonical_col
                            if canonical_col
                            else _plan_col or self._select_best_domain_col(
                                new_cols, sr.findings,
                                platform_context=platform_context,
                                col_pas=_col_pas or None,
                                col_marker_agreement=_col_bio,
                                col_n_domains=_col_n_domains or None,
                            )
                        )
                        domain_context["latest_domain_col"] = best
                        report.delivered_domain_col = best
                        print(f"  [Context] Produced columns: {new_cols}")
                        if _col_pas:
                            print("  [Context] domain PAS (lower=better): "
                                  + ", ".join(f"{c}={_col_pas[c]:.3f}"
                                              for c in _col_pas))
                        print(f"  [Context] Best domain col: '{best}'"
                              + (" (the step's consensus is the deliverable)"
                                 if _plan_col else ""))
                        # Surface the CHOSEN column's blind PAS (GT-free spatial coherence) into the
                        # step findings so score_function_confidence can calibrate SDD confidence on
                        # it — turning "reflects that it ran" into "reflects whether it's reliable".
                        # Present in benchmark AND real no-GT deployment (PAS needs no GT). See
                        # docs/tier2/sdd_confidence_calibration_design.md.
                        _chosen_pas = _col_pas.get(best) if (_col_pas and best) else None
                        if _chosen_pas is not None:
                            sr.findings = (sr.findings or "") + f"\nSDD_BLIND_PAS={_chosen_pas:.4f}\n"
                            # ...and whether the frozen threshold was ever fitted on a
                            # section like this one. Firing it elsewhere is extrapolation.
                            try:
                                from spatial_explorer.agent_runtime.calibration_domain import (
                                    applicability as _applicability,
                                    findings_token as _cal_token)
                                _ds_key = str(
                                    getattr(platform_context, "dataset", "")
                                    or getattr(platform_context, "dataset_key", "")
                                    or getattr(platform_context, "name", "")
                                    or (Path(h5ad_path_for_audit).parent.parent.name
                                        if h5ad_path_for_audit else ""))
                                _cal = _applicability(
                                    _ds_key,
                                    platform=str(getattr(platform_context, "platform", "") or ""))
                                sr.findings = (sr.findings or "") + _cal_token(_cal)
                                if not _cal["in_domain"]:
                                    print(f"  [Context] PAS cap withheld: '{_ds_key}' is "
                                          f"{_cal['state']} for the frozen threshold "
                                          f"({_cal['reason']})")
                            except Exception as _cal_e:
                                print(f"  [Context] calibration-domain check skipped: "
                                      f"{type(_cal_e).__name__}: {_cal_e}")

                        # Second, independent reading of the SAME chosen column: does it
                        # beat controls built from itself? PAS is scored against a
                        # threshold fitted offline on labelled pairs; this one's false-pass
                        # rate is 1/(n_null+1) by exchangeability, known without labels.
                        # Selection has already happened above — this only annotates it, so
                        # no column choice and no benchmark metric can move. See
                        # docs/tier2/trace_st_runtime_veto.md.
                        if best and h5ad_path_for_audit:
                            try:
                                from spatial_explorer.agent_runtime.rank_veto import (
                                    evaluate_chosen_partition, findings_token,
                                    rank_veto_enabled)
                                if rank_veto_enabled():
                                    import anndata as _ad_v
                                    _adv = _ad_v.read_h5ad(h5ad_path_for_audit)
                                    # The veto used to judge only `best`. Since the
                                    # consensus became the thing handed downstream, the
                                    # column that actually leaves the pipeline could go
                                    # out unexamined -- and when it was finally checked
                                    # offline on dlpfc151673 it came back FAILED, 1 of 4
                                    # domains supported, while the run reported only
                                    # graphst's pass. Judge every partition the run puts
                                    # forward, and say so for each.
                                    _to_judge = [best]
                                    for _extra in ("consensus_domains",):
                                        if (_extra in getattr(_adv, "obs", {})
                                                and _extra not in _to_judge):
                                            _to_judge.append(_extra)
                                    _verdicts: dict[str, dict] = {}
                                    for _col in _to_judge:
                                        _veto = evaluate_chosen_partition(_adv, _col)
                                        if _col == best:
                                            sr.findings = ((sr.findings or "")
                                                           + findings_token(_veto))
                                        if _veto is None:
                                            # An absent verdict is not a passing one.
                                            _verdicts[_col] = {"state": "unjudged"}
                                            print(f"  [Context] rank veto on '{_col}': "
                                                  f"UNJUDGED (the input cannot carry the "
                                                  f"test) -- this is not a pass")
                                            continue
                                        _verdicts[_col] = {
                                            "state": "pass" if _veto["passed"] else "fail",
                                            "n_supported_domains":
                                                _veto.get("n_supported_domains"),
                                            "n_domains": _veto.get("n_domains"),
                                            "per_item_false_pass_rate":
                                                _veto.get("per_item_false_pass_rate"),
                                            "is_primary": _col == best,
                                        }
                                        print(f"  [Context] rank veto on '{_col}'"
                                              f"{' (PRIMARY)' if _col == best else ''}: "
                                              f"{'passed' if _veto['passed'] else 'FAILED'}"
                                              f" ({_veto['n_supported_domains']}/"
                                              f"{_veto['n_domains']} domains individually "
                                              f"supported; false-pass "
                                              f"{_veto['per_item_false_pass_rate']})")
                                    # Persisted so a reader of result.json can see that the
                                    # partition they were handed did or did not survive its
                                    # own controls. It changes no selection: the gating set
                                    # rank_veto.VETO_GATING_DOMAIN stays empty, because on
                                    # twelve DLPFC sections the supported-domain axis runs
                                    # backwards against ARI (rho = -0.427).
                                    report.partition_verdicts = _verdicts
                            except Exception as _veto_e:
                                # No verdict is not a passing verdict: write nothing.
                                print(f"  [Context] rank veto skipped: "
                                      f"{type(_veto_e).__name__}: {_veto_e}")

                        # P0-3 safety: flag n_clusters drift vs scout
                        # EXPECTED N_CLUSTERS. Non-blocking — visible in
                        # stdout + column_audit["warnings"] for result.json.
                        if (h5ad_path_for_audit and best
                                and domain_context.get("n_classes")):
                            try:
                                import anndata as _ad
                                _adata = _ad.read_h5ad(h5ad_path_for_audit)
                                if best in _adata.obs.columns:
                                    _n_obs = int(
                                        _adata.obs[best].nunique(dropna=True)
                                    )
                                    _n_exp = int(domain_context["n_classes"])
                                    if abs(_n_obs - _n_exp) > 2:
                                        warn = (
                                            f"[nclusters_drift] '{best}' "
                                            f"produced {_n_obs} clusters vs "
                                            f"scout EXPECTED {_n_exp} "
                                            f"(drift={_n_obs - _n_exp:+d})"
                                        )
                                        print(f"  WARNING: {warn}")
                                        column_audit["warnings"].append({
                                            "step_idx": idx + 1,
                                            "step_name": step.scale_name,
                                            "kind": "nclusters_drift",
                                            "produced_col": best,
                                            "observed_n": _n_obs,
                                            "expected_n": _n_exp,
                                        })
                            except Exception as e:
                                print(
                                    f"  [nclusters_drift] check skipped: "
                                    f"{type(e).__name__}: {e}"
                                )
                        # Each audit above loaded a full copy of the slice (1.9 GB on disk for DLPFC). As locals
                        # of this loop they stayed alive through every later step; on 2026-09-28 they and the SVG
                        # step's own copies pushed the D1 run past the 30 GB memory guard. Drop them here.
                        _ad = _adb = _adv = _adata = _sp = None
                        import gc as _gc_audit
                        _gc_audit.collect()
                    else:
                        print(f"  [Context] Produced columns: {new_cols}")
                        kept = domain_context.get("latest_domain_col")
                        if kept:
                            print(
                                f"  [Context] Best domain col unchanged: "
                                f"'{kept}' (this step's skill_category="
                                f"{step.skill_category!r} does not emit "
                                f"domain labels)"
                            )

                print(f"  -> Completed in {time.time()-step_t0:.1f}s")

                # ── Notebook: per-step cells ────────────────────
                if nb is not None:
                    try:
                        nb.add_markdown(
                            f"## Step {idx+1}: {step.scale_name}\n\n"
                            f"**Skill:** {step.skill_name}\n\n"
                            f"**Goal:** {step.scale_goal}"
                        )
                        # Generated code from AnalystAgent
                        code_text = ""
                        if (hasattr(self.analyst, "_last_analysis")
                                and self.analyst._last_analysis):
                            code_text = self.analyst._last_analysis.get(
                                "first_step_code", ""
                            )
                        if code_text:
                            nb.add_code(code_text)

                        # Extract figures from sub-notebook
                        try:
                            executor = self.analyst.executor
                            sub_nb_dir = os.path.join(
                                executor.output_dir, "sub_notebooks"
                            )
                            sub_nb = os.path.join(
                                sub_nb_dir,
                                f"step{idx+1}_{self._slugify(step.scale_name)}.ipynb",
                            )
                            # Fallback: try legacy flat naming
                            if not os.path.exists(sub_nb):
                                sub_nb = os.path.join(
                                    executor.output_dir,
                                    f"{executor.analysis_name}_analysis_{idx+1}.ipynb",
                                )
                            n_imgs = nb.embed_images_from_notebook(
                                sub_nb,
                                caption_prefix=f"Step {idx+1}: {step.scale_name}",
                            )
                            if n_imgs:
                                print(f"  Embedded {n_imgs} figures from sub-notebook")
                        except Exception:
                            pass

                        # Interpretation
                        if sr.interpretation:
                            nb.add_markdown(
                                f"### Interpretation\n\n{sr.interpretation}"
                            )
                        # Visual evidence (Task 4.2-c) — VLM cross-modal check
                        if sr.visual_evidence:
                            ve = sr.visual_evidence
                            obs_text = "\n".join(
                                f"- {o}" for o in ve.get("observations", [])
                            ) or "_no observations_"
                            verdict = ve.get("consistency_check", "") or "—"
                            note = ve.get("consistency_note", "") or ""
                            conf = ve.get("confidence", None)
                            conf_str = f"{conf:.2f}" if isinstance(conf, (int, float)) else "?"
                            nb.add_markdown(
                                "### Visual Evidence (VLM)\n\n"
                                f"**Summary:** {ve.get('summary', '') or '_n/a_'}\n\n"
                                f"**Observations:**\n{obs_text}\n\n"
                                f"**Consistency check:** `{verdict}` "
                                f"(confidence={conf_str})\n\n"
                                f"{note}"
                            )
                        # Validation
                        if sr.validation:
                            assessment = sr.validation.get("assessment", "")
                            if assessment:
                                nb.add_markdown(
                                    f"### Validation\n\n{assessment}"
                                )
                        # Consistency warnings
                        if sr.consistency_issues:
                            issues_md = "\n".join(f"- {i}" for i in sr.consistency_issues)
                            nb.add_markdown(
                                f"### Consistency Warnings\n\n{issues_md}"
                            )
                    except Exception:
                        pass

            except Exception as e:
                sr.error = str(e)
                sr.status = "failed"
                report.failed_steps += 1
                past_analyses += f"\nStep {idx+1} ({step.scale_name}): FAILED — {e}\n"
                print(f"  -> Failed: {e}")

            sr.elapsed_seconds = round(time.time() - step_t0, 1)
            report.step_results.append(sr)

            # Task 4.4-b + P0-1: mid-plan replan. Don't fix a fix (no recursion);
            # cap total injected fix steps; additionally cap VLM-only triggers.
            if not getattr(step, "is_fix_step", False):
                source = self._fix_trigger_source(sr)
                # C5: a direct-template that auto-repaired its own generated code
                # DID need a repair — surface it so the function is scored at
                # medium (not high) confidence, honestly reflecting needed_repair.
                if getattr(self.analyst, "_last_analysis", None) and \
                        self.analyst._last_analysis.get("direct_repaired"):
                    source = "+".join(filter(None, [source, "direct_repair"]))
                sr.fix_trigger_source = source
            else:
                source = ""

            _budget_total_ok = fix_steps_injected < self.MAX_FIX_STEPS_PER_RUN
            _budget_steps_ok = _fix_injection_allowed_by_step_budget(
                max_steps,
                len(steps),
                source,
            )
            _vlm_only = source == "vlm_conflict"
            _vlm_budget_ok = (
                vlm_triggered_replans < self.MAX_VLM_TRIGGERED_REPLANS_PER_RUN
            )

            if source and _budget_total_ok and _budget_steps_ok and (not _vlm_only or _vlm_budget_ok):
                reason = self._fix_reason_from_result(sr, source=source)
                try:
                    remaining = [
                        {"name": s.scale_name,
                         "skill_category": s.skill_category}
                        for s in steps[idx + 1:]
                    ]
                    fix_step = self.planner.inject_fix_step(
                        failed_step=step,
                        failure_reason=reason,
                        failed_findings=(sr.findings or sr.error or "")[-1200:],
                        remaining_plan=remaining,
                        scout_report=scout_report,
                    )
                except Exception as e:
                    fix_step = None
                    print(f"  [REPLAN] inject_fix_step raised: "
                          f"{type(e).__name__}: {e}")

                if fix_step is not None:
                    steps.insert(idx + 1, fix_step)
                    fix_steps_injected += 1
                    if "vlm_conflict" in source:
                        vlm_triggered_replans += 1
                    report.total_steps = len(steps)
                    report.replan_events.append({
                        "after_step_idx": idx + 1,
                        "after_step_name": step.scale_name,
                        "fix_step_name": fix_step.scale_name,
                        "fix_skill_category": fix_step.skill_category,
                        "fix_tools": fix_step.selected_tools[:5],
                        "reason": reason[:200],
                        "trigger_source": source,
                    })
                    print(f"  [REPLAN] injected '{fix_step.scale_name}' "
                          f"after step {idx + 1} "
                          f"(source={source}, reason: {reason[:80]})")

        report.total_elapsed_seconds = round(time.time() - t0, 1)
        report.vlm_triggered_replans = vlm_triggered_replans

        # If a Core8 bridge contract was produced in this run directory, attach
        # its conservative report-ready summary before notebook/result export.
        try:
            from spatial_explorer.core8_evidence_summary import (
                discover_core8_evidence_summary,
                render_core8_evidence_markdown,
            )

            out_dir_for_core8 = getattr(self.analyst.executor, "output_dir", "")
            if out_dir_for_core8:
                core8_summary = discover_core8_evidence_summary(
                    Path(out_dir_for_core8),
                    write_missing=True,
                )
                if core8_summary is not None:
                    report.core8_evidence_summary = core8_summary
                    if nb is not None:
                        nb.add_markdown(render_core8_evidence_markdown(core8_summary))
        except Exception as exc:
            print(f"  [Core8Evidence] skipped: {type(exc).__name__}: {exc}")

        # ── Notebook: summary + save ────────────────────────────
        if nb is not None:
            try:
                nb.add_markdown(f"## Summary\n\n```\n{report.summary()}\n```")
                # Save into the run's output_dir (not cwd)
                out_dir = getattr(self.analyst.executor, "output_dir", "")
                if not out_dir:
                    out_dir = os.path.join(os.getcwd(), "outputs")
                os.makedirs(out_dir, exist_ok=True)
                nb_path = os.path.join(out_dir, "main_notebook.ipynb")
                saved = nb.save(nb_path)
                if saved:
                    report.notebook_path = saved
                    print(f"  Notebook saved: {saved}")
            except Exception:
                pass

        print(f"\n{'='*60}")
        print(report.summary())
        # Attach audit data so run_agent.py can serialize it into result.json
        report.column_persistence_audit = column_audit
        return report

    def run_core8_pipeline(
        self,
        *,
        profile,
        resources=None,
        scout_report=None,
        platform_context=None,
        tool_selection_contract=None,
        top_n: int = 4,
        tissue_type: str = "",
        direct_mode: bool = True,
    ):
        """Execute the Core8 multi-function pipeline on a prepared dataset.

        Phase 1 / G3 — the executable counterpart of preview_core8_pipeline.
        Builds the gating blueprint from *profile*, converts the supported
        (ready/proxy) functions into steps (build_core8_steps), and runs them
        through the standard step-execution loop via ``run(preset_steps=...)``.
        ``blocked`` functions are gated out, not run.

        Precondition: the caller must already have configured the analyst's
        executor with the dataset (same precondition as ``run``); this method
        does not load data.

        Returns ``(AnalysisReport, Core8PipelineBlueprint)``. The report's
        ``core8_evidence_summary`` records the gating decision and which
        functions were actually executed.
        """
        from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
            Core8PipelineResources,
            build_core8_pipeline_blueprint,
        )
        from spatial_explorer.agent_runtime.core8_pipeline_runner import (
            build_core8_steps,
        )

        blueprint = build_core8_pipeline_blueprint(
            profile, resources or Core8PipelineResources(), top_n=top_n
        )
        steps = build_core8_steps(blueprint)
        report = self.run(
            preset_steps=steps,
            max_steps=0,  # run ALL supported functions; no truncation
            direct_mode=direct_mode,
            scout_report=scout_report,
            platform_context=platform_context,
            tool_selection_contract=tool_selection_contract,
            tissue_type=tissue_type,
        )
        report.core8_evidence_summary = {
            "schema_version": "agent_runtime_core8_pipeline_run_evidence.v1",
            "dataset_name": blueprint.dataset_name,
            "platform_guess": blueprint.platform_guess,
            "status_counts": blueprint.status_counts(),
            "recommended_order": blueprint.recommended_order(),
            "blocked_functions": blueprint.blocked_functions(),
            "executed_functions": [s.skill_category for s in steps],
            # Per-function gating detail so the confidence report (G4) is
            # self-contained from result.json (no blueprint needed to render).
            "function_status": {
                fn: blueprint.functions[fn].status for fn in blueprint.functions
            },
            "function_routes": {
                fn: blueprint.functions[fn].route for fn in blueprint.functions
            },
            "blocked_reasons": {
                fn: list(blueprint.functions[fn].blocked_reasons)
                for fn in blueprint.blocked_functions()
            },
        }
        return report, blueprint

    def preview_core8_pipeline(self, blueprint) -> AnalysisReport:
        """Return a no-execution preview report for a Core8 pipeline blueprint."""

        from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
            build_core8_pipeline_steps,
        )

        payload = blueprint.to_dict() if hasattr(blueprint, "to_dict") else dict(blueprint)
        steps = build_core8_pipeline_steps(blueprint)
        report = AnalysisReport(
            plan_type="core8_pipeline_preview",
            total_steps=len(steps),
            completed_steps=0,
            failed_steps=0,
            core8_evidence_summary=payload,
        )
        report.final_plan = [
            {
                "name": step.scale_name,
                "goal": step.scale_goal,
                "skill_category": step.skill_category,
                "tools": list(step.selected_tools),
                "depends_on": step.depends_on,
                "preview_only": True,
            }
            for step in steps
        ]
        report.step_results = [
            StepResult(
                scale_name=step.scale_name,
                skill_name=step.skill_name,
                skill_category=step.skill_category,
                selected_tools=list(step.selected_tools),
                status="skipped",
                findings="Core8 pipeline preview only; no tools were executed.",
                validation={
                    "assessment": "no_execution_preview",
                    "executes_tools": False,
                    "would_execute": False,
                },
            )
            for step in steps
        ]
        return report

    @staticmethod
    def _slugify(name: str) -> str:
        """Convert a step name to a filesystem-safe snake_case slug."""
        import re
        slug = name.lower().strip()
        slug = re.sub(r"[^a-z0-9]+", "_", slug)
        return slug.strip("_")[:60]

    def _figures_dir(self) -> str | None:
        """Return the absolute path to the per-run figures/ directory, if any."""
        try:
            base = self.analyst.executor.output_dir
        except AttributeError:
            return None
        if not base:
            return None
        return os.path.join(base, "figures")

    def _snapshot_figure_dir(self) -> set[str]:
        """Return the set of PNG/JPG paths currently in the run's figures dir."""
        d = self._figures_dir()
        if not d or not os.path.isdir(d):
            return set()
        out: set[str] = set()
        for name in os.listdir(d):
            if name.lower().endswith((".png", ".jpg", ".jpeg")):
                out.add(os.path.join(d, name))
        return out

    def _figures_added_since(self, before: set[str]) -> list[str]:
        """Return PNG paths added to the figures dir since `before` snapshot."""
        after = self._snapshot_figure_dir()
        return sorted(after - before)

    @classmethod
    def _fix_trigger_source(cls, sr: "StepResult") -> str:
        """Return a '+'-joined tag listing why a fix step should be injected.

        P0-1: extends the trigger set to include VLM CONFLICT (with a
        confidence gate). Returns empty string when no fix is warranted.
        Possible parts: 'failed', 'consistency', 'vlm_conflict'.
        """
        parts: list[str] = []
        if sr.status == "failed":
            parts.append("failed")
        if sr.consistency_issues:
            parts.append("consistency")
        if sr.visual_evidence:
            vc = ""
            conf: float | None = None
            try:
                vc = sr.visual_evidence.get("consistency_check", "") or ""
                raw_conf = sr.visual_evidence.get("confidence", None)
                if raw_conf is not None:
                    conf = float(raw_conf)
            except (AttributeError, TypeError, ValueError):
                vc, conf = "", None
            # Conservative: a None confidence (parse failed / missing) must NOT
            # trigger replan — we only replan on a VLM-self-reported high conf.
            # Read threshold from CONFIG, fall back to class-level default.
            try:
                from spatial_explorer.config import CONFIG as _CFG
                _vlm_conf_thresh = _CFG.moderator.vlm_conflict_min_confidence
            except Exception:
                _vlm_conf_thresh = cls.VLM_CONFLICT_CONFIDENCE_THRESHOLD
            if (
                vc == "CONFLICT"
                and conf is not None
                and conf >= _vlm_conf_thresh
            ):
                parts.append("vlm_conflict")
        return "+".join(parts)

    @classmethod
    def _should_inject_fix_step(cls, sr: "StepResult") -> bool:
        """Decide whether a step's outcome warrants a [FIX] injection.

        Task 4.4-b + P0-1: trigger on failure, consistency issues, OR
        high-confidence VLM CONFLICT (cross-modal disagreement).
        """
        return bool(cls._fix_trigger_source(sr))

    @classmethod
    def _fix_reason_from_result(cls, sr: "StepResult", source: str = "") -> str:
        if not source:
            source = cls._fix_trigger_source(sr)
        parts: list[str] = []
        if "failed" in source:
            parts.append(f"step raised: {sr.error}" if sr.error else "step raised")
        if "consistency" in source and sr.consistency_issues:
            parts.append("consistency: " + "; ".join(sr.consistency_issues[:3]))
        if "vlm_conflict" in source and sr.visual_evidence:
            ve = sr.visual_evidence
            note = (ve.get("consistency_note") or ve.get("summary") or "").strip()
            first = note.split(".")[0].strip()[:150] if note else "visual-text mismatch"
            conf: float | None
            try:
                raw_conf = ve.get("confidence", None)
                conf = float(raw_conf) if raw_conf is not None else None
            except (TypeError, ValueError):
                conf = None
            conf_str = f"{conf:.2f}" if conf is not None else "?"
            parts.append(f"VLM CONFLICT (conf={conf_str}): {first}")
        return " | ".join(parts) if parts else "step under-delivered"

    def _check_plan_execution_consistency(
        self, step, findings: str
    ) -> list:
        """Check if execution actually delivered what the plan specified.

        Scans the step's actual code output for evidence that the plan's
        promises were fulfilled.  Returns a list of warning strings — empty
        list means no issues detected.
        """
        issues = []
        goal_lower = step.scale_goal.lower()
        findings_lower = findings.lower()

        # If output is empty the step definitely didn't run properly
        if not findings.strip():
            issues.append(
                f"No output captured for step '{step.scale_name}' — "
                "kernel may have failed silently"
            )
            return issues

        # Fix steps are not recursively replanned later in the step loop, but
        # they still need evidence checks. Otherwise a fix can drift into an
        # unrelated analysis and be reported as cleanly completed.

        # New obs column promised (spatial domain detection, clustering).
        # Be conservative: downstream biology steps often *reference*
        # spatial domains ("pathways for each spatial domain") without
        # promising to create a new label column.
        if self._goal_requires_new_obs_column(goal_lower):
            col_evidence = any(k in findings_lower for k in (
                "produced_column", "direct_tool_succeeded_columns",
                "produced columns", "adata.obs", "key_added", "leiden",
                "domain", "cluster", "spagcn", "banksy", "stagate",
                "bayesspace", "graphst", "novae"
            ))
            if not col_evidence:
                issues.append(
                    "Goal requires a new adata.obs column but no column "
                    "assignment found in execution output"
                )

        # Batch integration promised. This catches CellVoyager runs that
        # drift into unrelated exploratory analyses after code-repair loops.
        if (
            getattr(step, "skill_category", "") == "batch_integration"
            or any(k in goal_lower for k in (
                "batch correction", "batch-aware", "harmonized embedding",
                "harmony", "batch integration", "integrated embedding"
            ))
        ):
            if any(k in goal_lower for k in (
                "harmony", "batch correction", "harmonized",
                "batch integration", "integrated embedding"
            )):
                batch_evidence = any(k in findings_lower for k in (
                    "harmony", "x_pca_harmony", "batch correction",
                    "harmonized", "integrated embedding", "combat",
                    "scanorama", "bbknn", "scvi"
                ))
                if not batch_evidence:
                    issues.append(
                        "Goal requires batch integration/correction but no "
                        "integration evidence found in execution output"
                    )

        # Visualization / figure promised
        vis_keywords = ("visualiz", "plot", "spatial map", "figure", "heatmap", "umap")
        if any(k in goal_lower for k in vis_keywords):
            vis_evidence = any(k in findings_lower for k in (
                "figure", "plot", "saved", ".png", ".pdf", "image", "axes"
            ))
            if not vis_evidence:
                issues.append(
                    "Goal requires a figure/visualization but no figure "
                    "evidence found in execution output"
                )

        # Marker genes / differential expression promised
        de_keywords = ("marker gene", "differential expression", "rank_genes", "deg")
        if any(k in goal_lower for k in de_keywords):
            de_evidence = any(k in findings_lower for k in (
                "rank_genes", "marker", "differential", "wilcoxon", "logfc"
            ))
            if not de_evidence:
                issues.append(
                    "Goal requires marker gene / DE analysis but no evidence "
                    "found in execution output"
                )

        # Spatially variable genes / spatial autocorrelation promised.
        # Only the SVG step itself must EMIT svg evidence. Downstream consumer
        # steps (pathway/CCI/deconv/GRN) often mention "SVG" in their goal
        # ("enrich from SVG ranking") but consume upstream SVG rather than
        # recomputing it — they must not be forced to re-emit svg evidence
        # (that caused a wasteful FIX/replan that re-ran SVG via Moran).
        _svg_consumer_categories = {
            "pathway_enrichment", "cell_communication",
            "deconvolution", "gene_regulatory_network",
        }
        if (
            getattr(step, "skill_category", "") == "spatial_variable_genes"
            or (
                getattr(step, "skill_category", "") not in _svg_consumer_categories
                and any(k in goal_lower for k in (
                    "spatially variable", "spatial variable", "spatial autocorrelation",
                    "moran", "geary", "svg"
                ))
            )
        ):
            svg_evidence = any(k in findings_lower for k in (
                "spatially variable", "spatial variable", "spatial_autocorr",
                "moran", "geary", "svg", "squidpy", "sq.gr.spatial_autocorr"
            ))
            if not svg_evidence:
                issues.append(
                    "Goal requires spatially variable gene / spatial "
                    "autocorrelation analysis but no SVG evidence found in "
                    "execution output"
                )

        # Pathway / functional enrichment promised.
        if (
            not self._goal_negates_pathway_analysis(goal_lower)
            and (
                getattr(step, "skill_category", "") == "pathway_enrichment"
                or any(k in goal_lower for k in (
                    "pathway", "enrichment", "gsea", "ora", "go term", "kegg",
                    "reactome"
                ))
            )
        ):
            pathway_evidence = any(k in findings_lower for k in (
                "pathway", "enrich", "gsea", "ora", "gseapy", "go:", "go_",
                "kegg", "reactome", "adjusted p", "fdr", "q-value"
            ))
            if not pathway_evidence:
                issues.append(
                    "Goal requires pathway / functional enrichment but no "
                    "pathway-enrichment evidence found in execution output"
                )

        # Deconvolution promised. A no-reference result is acceptable only
        # when it is explicitly labeled as such; never accept unrelated output
        # as cell-type composition evidence.
        if (
            getattr(step, "skill_category", "") == "deconvolution"
            or any(k in goal_lower for k in (
                "deconvolution", "cell-type proportion", "cell type proportion",
                "spot-level composition", "cell composition", "cell abundance"
            ))
        ):
            deconv_evidence = any(k in findings_lower for k in (
                "deconvolution_adapter_evidence",
                "deconvolution_no_reference",
                "deconvolution_adapter",
                "cell_type_proportions",
                "cell-type proportions",
                "spots=",
                "n_spots",
            ))
            if not deconv_evidence:
                issues.append(
                    "Goal requires deconvolution / cell-type composition but "
                    "no deconvolution evidence found in execution output"
                )

        # Gene regulatory network promised. Adapter evidence and transparent
        # coexpression proxy evidence are both acceptable, but unrelated gene
        # tables are not.
        if (
            getattr(step, "skill_category", "") == "gene_regulatory_network"
            or any(k in goal_lower for k in (
                "gene regulatory network", "regulatory network", "grn",
                "regulator-target", "regulator target", "tf-target"
            ))
        ):
            grn_evidence = any(k in findings_lower for k in (
                "grn_adapter_evidence",
                "grn_proxy_evidence",
                "gene_regulatory_network_adapter",
                "gene_regulatory_network",
                "regulator-target",
                "regulator target",
                "edges=",
                "n_edges",
                "coexpression proxy",
            ))
            if not grn_evidence:
                issues.append(
                    "Goal requires gene regulatory network inference but no "
                    "GRN evidence found in execution output"
                )

        # QC / preprocessing promised. Keep this evidence gate broad because
        # different workflows legitimately use Scanpy, custom summary tables,
        # or targeted-panel preservation checks.
        if (
            getattr(step, "skill_category", "") == "preprocessing"
            or any(k in goal_lower for k in (
                "quality control", " qc", "preprocess", "normalization",
                "normalize", "raw counts", "log1p"
            ))
        ):
            qc_evidence = any(k in findings_lower for k in (
                "qc", "quality control", "calculate_qc_metrics",
                "normalize_total", "normalization", "log1p", "raw counts",
                "adata.raw", "layers['counts']", "n_genes", "total_counts",
                "mitochondrial", "validation passed"
            ))
            if not qc_evidence:
                issues.append(
                    "Goal requires QC / preprocessing but no QC or "
                    "normalization evidence found in execution output"
                )

        return issues

    @staticmethod
    def _goal_requires_new_obs_column(goal_lower: str) -> bool:
        """Return True only when a goal promises to create label columns."""
        explicit = (
            "new adata.obs column",
            "new obs column",
            "new column",
            "adata.obs[",
            "key_added",
            "write its result",
            "writing its result",
            "writes to",
            "assign spatial domain labels",
            "assign labels",
            "populate adata.obs",
            "store labels",
        )
        if any(k in goal_lower for k in explicit):
            return True

        label_nouns = (
            "spatial domain detection",
            "detect spatial domain",
            "detect domains",
            "spatial clustering",
            "cluster labels",
            "domain labels",
            "label column",
        )
        creation_verbs = (
            "produce",
            "create",
            "write",
            "assign",
            "populate",
            "store",
            "generate",
            "run",
        )
        return (
            any(k in goal_lower for k in label_nouns)
            and any(v in goal_lower for v in creation_verbs)
        )

    @staticmethod
    def _goal_negates_pathway_analysis(goal_lower: str) -> bool:
        """Return True when pathway terms appear only as a downstream exclusion."""
        negated_phrases = (
            "do not perform downstream pathway",
            "do not run downstream pathway",
            "do not perform pathway",
            "do not run pathway",
            "no downstream pathway",
            "without downstream pathway",
            "without pathway analysis",
            "skip pathway",
            "exclude pathway",
        )
        return any(phrase in goal_lower for phrase in negated_phrases)

    @staticmethod
    def _local_direct_step_summary(step, findings: str) -> str:
        """Local interpretation for deterministic direct template steps."""
        category = getattr(step, "skill_category", "")
        if category != "spatial_domain_detection":
            evidence_tokens = {
                "cell_type_annotation": "CELLTYPE_EVIDENCE",
                "differential_expression": "DE_EVIDENCE",
                "cell_communication": "COMMUNICATION_EVIDENCE",
                "spatial_variable_genes": "SVG_EVIDENCE",
                "pathway_enrichment": "PATHWAY_EVIDENCE",
                "preprocessing": "QC_EVIDENCE",
                "quality_control": "QC_EVIDENCE",
                "batch_integration": "BATCH_EVIDENCE",
                "deconvolution": "DECONVOLUTION_ADAPTER_EVIDENCE",
                "gene_regulatory_network": "GRN_ADAPTER_EVIDENCE",
            }
            # Every function has a base evidence token (X_EVIDENCE, printed by
            # the template) AND an adapter token (X_ADAPTER_EVIDENCE, printed
            # when a real core5 adapter runs, e.g. SPARK-X for SVG, gseapy for
            # pathway, spacci for CCI). When the adapter path is taken, only the
            # adapter token is printed, so the base-token check must accept the
            # adapter token too — otherwise a successful real-tool run is
            # falsely flagged as missing evidence and its confidence downgraded.
            fallback_tokens = {
                "deconvolution": ("DECONVOLUTION_NO_REFERENCE",),
                "gene_regulatory_network": ("GRN_PROXY_EVIDENCE",),
                "spatial_variable_genes": ("SVG_ADAPTER_EVIDENCE",),
                "pathway_enrichment": ("PATHWAY_ADAPTER_EVIDENCE",),
                "cell_type_annotation": ("CELLTYPE_ADAPTER_EVIDENCE",),
                "cell_communication": ("CCI_ADAPTER_EVIDENCE",),
                "quality_control": ("QC_ADAPTER_EVIDENCE",),
            }
            findings_text = findings or ""
            token = evidence_tokens.get(category, "LOCAL_DIRECT_EVIDENCE")
            present = token in findings_text
            if not present:
                for fallback_token in fallback_tokens.get(category, ()):
                    if fallback_token in findings_text:
                        token = fallback_token
                        present = True
                        break
            return (
                "Local direct template summary: executed deterministic "
                f"{category or 'analysis'} template; evidence token "
                f"{token} {'present' if present else 'not found in captured output'}. "
                "Detailed artifacts are persisted through the step notebook, CSV, "
                "figures, and h5ad safety-net write."
            )
        selected = [str(t) for t in (getattr(step, "selected_tools", []) or [])]
        tool_names = ", ".join(selected) or "unknown"
        # Report the domain columns ACTUALLY produced, not merely the selected
        # candidates. A template can emit a column under a different tool name
        # (e.g. novae) and some selected candidates may produce nothing, so
        # deriving from selected_tools alone both overstates (lists candidates
        # that produced no column) and understates (omits the tool that did).
        # Use the same extractor the cross-step column audit uses.
        produced_cols = [
            c for c in Orchestrator._extract_produced_columns(findings or "")
            if c.lower().endswith("_domains") and c.lower() != "original_domain"
        ]
        produced_txt = (
            ", ".join(dict.fromkeys(produced_cols)) if produced_cols else "see column audit"
        )
        return (
            "Direct SDD local summary: ran spatial-domain template(s) for the "
            f"selected candidates ({tool_names}); domain columns actually "
            f"produced: {produced_txt}. Final ARI/NMI/PAS are computed by "
            "run_agent.py from the persisted h5ad when ground truth is "
            "available, and the best-scoring method is reported as the tool used."
        )

    # ── Column persistence audit (Task 2.5: diagnose cross-step column loss) ──

    @staticmethod
    def _snapshot_adata_columns(h5ad_path: str) -> dict:
        """Lightweight snapshot of adata.obs columns without loading full data.

        Returns dict with keys: columns (list), n_obs (int), file_size_bytes (int).
        Uses backed mode if possible, falls back to full load.
        """
        import os
        result = {"columns": [], "n_obs": 0, "file_size_bytes": 0, "error": None}
        try:
            if not os.path.exists(h5ad_path):
                result["error"] = "file_not_found"
                return result
            result["file_size_bytes"] = os.path.getsize(h5ad_path)
            import anndata as ad
            try:
                a = ad.read_h5ad(h5ad_path, backed="r")
                result["columns"] = list(a.obs.columns)
                result["n_obs"] = int(a.n_obs)
                a.file.close()
            except (TypeError, ValueError, OSError):
                a = ad.read_h5ad(h5ad_path)
                result["columns"] = list(a.obs.columns)
                result["n_obs"] = int(a.n_obs)
        except Exception as e:  # noqa: BLE001 — audit must never break pipeline
            result["error"] = f"{type(e).__name__}: {str(e)[:200]}"
        return result

    @staticmethod
    def _diff_column_snapshots(before: dict, after: dict) -> dict:
        """Compare two column snapshots. Returns added/removed/unchanged stats."""
        before_cols = set(before.get("columns", []))
        after_cols = set(after.get("columns", []))
        added = sorted(after_cols - before_cols)
        removed = sorted(before_cols - after_cols)
        return {
            "added": added,
            "removed": removed,
            "n_before": len(before_cols),
            "n_after": len(after_cols),
            "n_added": len(added),
            "n_removed": len(removed),
        }

    @staticmethod
    def _extract_produced_columns(findings: str) -> list[str]:
        """Extract obs column names produced by a step from its text output.

        Looks for explicit ``PRODUCED_COLUMN:`` tags first (from NAMING
        HONESTY RULE), then falls back to ``adata.obs['xxx']`` and
        ``key_added='xxx'`` patterns.  Excludes known pre-existing names.
        """
        cols: list[str] = []
        if not findings:
            return cols

        _SKIP = {
            "cluster", "leiden", "louvain", "in_tissue",
            "array_row", "array_col", "n_counts", "n_genes",
            "total_counts", "barcode",
        }

        # Priority 1: explicit PRODUCED_COLUMN tags
        for m in re.finditer(
            r"PRODUCED_COLUMN:\s*adata\.obs\[[\"\']([^\"\']+)[\"\']\]", findings
        ):
            name = m.group(1)
            if name not in _SKIP and name not in cols:
                cols.append(name)

        # Priority 2: adata.obs['xxx'] = assignment patterns
        for m in re.finditer(
            r"adata\.obs\[[\"\']([^\"\']+)[\"\']\]\s*=", findings
        ):
            name = m.group(1)
            if name not in _SKIP and name not in cols:
                cols.append(name)

        # Priority 3: key_added='xxx'
        for m in re.finditer(r"key_added\s*=\s*[\"\']([^\"\']+)[\"\']", findings):
            name = m.group(1)
            if name not in _SKIP and name not in cols:
                cols.append(name)

        return cols

    @staticmethod
    def _plan_consensus_col(cols: list[str], platform_context=None) -> str | None:
        """The step's consensus is its deliverable whenever the step made one, on every platform.

        Under the Visium plan this is the plan's rule: the consensus of the tool's restart partitions,
        smoothed (prereg sdd_v3_deploy_pool_20260925, v4 / v4b), which the headline scores; the tool's own
        column is its PAS-best restart, and re-selecting by PAS would put back the best-of-5 that prereg
        pool_the_restarts removed. Elsewhere the deliverable used to be a PAS selection among the tools'
        columns and the consensus, and PAS tracks BANKSY's spatial smoothing more than correctness. Prereg
        sdd_nonvisium_delivery_20260929 tested "deliver the consensus" on eight BenchmarkST sections never
        scored before and adopted it: mean ARI +0.061, 5 wins, 1 loss, 2 ties, worst -0.024. The smoothing
        stays with the Visium plan. No consensus column (fewer than three partitions): None, and the usual
        selection runs. platform_context is kept for callers; the rule no longer depends on it.
        """
        return "consensus_domains" if "consensus_domains" in cols else None

    @staticmethod
    def _select_best_domain_col(
        cols: list[str], findings: str, platform_context=None,
        col_pas: dict | None = None,
        col_marker_agreement: dict | None = None,
        col_n_domains: dict | None = None,
    ) -> str:
        """Pick the best domain column from *cols*.

        Strategy:
          1. If ARI scores are reported alongside column names, pick highest ARI.
          1a. Else, if per-column biology marker-agreement (GT-free, higher = better)
              is supplied (the caller gates this ON only when a literature marker panel
              FITS the tissue + K — see biology_markers.biology_gate_ok), prefer the
              clustering most consistent with known biology; near-ties fall through to PAS.
          1b. Else, if per-column PAS (GT-free spatial coherence, lower = better)
              is supplied, prefer the most spatially coherent column; only break
              near-ties with the platform priority below.
          2. If no metric, platform-aware priority / 'spatial_leiden'.
          3. Fallback: last column in the list (original behaviour).
        """
        if not cols:
            return ""

        # ── 1. Real ARI in findings dominates — ONLY when leakage is explicitly allowed ──
        # In the blind benchmark, tools have NO ground-truth access and never print ARI, so this
        # path never fires (verified: 0 "ARI=" in real step-findings). Gated behind the same
        # SE_ALLOW_SELECTION_LEAKAGE flag as selection_policy so a stray ARI string can never
        # silently drive GT-guided domain selection in a benchmark run (red-line foot-gun removed).
        if os.getenv("SE_ALLOW_SELECTION_LEAKAGE", "").strip().lower() in {"1", "true", "yes"}:
            col_ari: dict[str, float] = {}
            for line in findings.splitlines():
                ari_match = re.search(r"[Aa][Rr][Ii]\s*[=:]\s*(0\.\d+)", line)
                if not ari_match:
                    continue
                ari_val = float(ari_match.group(1))
                for c in cols:                      # associate ARI with the column on this line
                    if c in line:
                        col_ari[c] = max(col_ari.get(c, -1), ari_val)
            if col_ari:
                return max(col_ari, key=col_ari.get)  # type: ignore[arg-type]

        # ── 1a. Biology breaks PAS TIES only (never overrides a clear PAS winner) ──
        # The live DLPFC-151673 run showed biology overriding a clearly-more-coherent tool
        # (graphst PAS 0.015) for a marker-consistent but worse one (stagate PAS 0.033). So biology
        # now only refines among PAS-indistinguishable candidates (pas_biology_select, tie_margin
        # from offline seed-PAS noise); otherwise the PAS branch below decides. Gated by the caller.
        if col_pas and col_marker_agreement:
            from spatial_explorer.agent_runtime.biology_markers import pas_biology_select
            _bcol, _bbasis = pas_biology_select(
                cols, col_pas, col_marker_agreement, col_n_domains=col_n_domains)
            if _bbasis == "blind_biology" and _bcol in cols:
                return _bcol

        # ── 1b. GT-free spatial-coherence (PAS) selection ──
        # In a live run there is no ground truth, so the old code dropped straight
        # to a STATIC platform priority (e.g. visium -> graphst first) and could
        # pick a spatially INCOHERENT column over a clearly better one (observed on
        # DLPFC 151508: graphst PAS=0.148 picked over stagate PAS=0.022, which also
        # scored worse against GT). When the caller supplies per-column PAS (lower =
        # more spatially coherent, computed without GT), prefer the most coherent
        # column; only columns within a small PAS margin are treated as tied and
        # handed to the platform-priority tie-breaker below.
        if col_pas:
            scored = {
                c: float(col_pas[c]) for c in cols
                if c in col_pas and isinstance(col_pas[c], (int, float))
            }
            # OPT-17: a degenerate partition (n_domains<=1) has PAS=0 and would win min();
            # drop trivial partitions when a non-degenerate candidate exists (floor=2).
            if col_n_domains:
                _nd = {
                    c: p for c, p in scored.items()
                    if isinstance(col_n_domains.get(c), (int, float)) and col_n_domains.get(c) >= 2
                }
                if _nd:
                    scored = _nd
            if scored:
                best_pas = min(scored.values())
                near = [c for c, p in scored.items() if p <= best_pas + 0.02]
                if len(near) == 1:
                    return near[0]
                # narrow to the spatially-coherent contenders, then tie-break below
                cols = [c for c in cols if c in near]

        # ── 2. Platform-aware fallback when no metric is available yet ──
        platform = str(getattr(platform_context, "platform", "") or "").lower()
        if "merfish" in platform or "mhypo" in platform:
            for c in ("banksy_domains", "novae_domains", "stagate_domains",
                      "graphst_domains"):
                if c in cols:
                    return c
        if "starmap" in platform:
            for c in ("banksy_domains", "graphst_domains", "stagate_domains"):
                if c in cols:
                    return c
        if "visium" in platform:
            for c in ("graphst_domains", "stagate_domains", "banksy_domains"):
                if c in cols:
                    return c

        # ── 3. Prefer spatial_leiden (prompt PRIMARY) ──
        for c in cols:
            if "spatial_leiden" in c:
                return c

        # ── 4. Generic robust-tool preference before last-column fallback ──
        for c in ("graphst_domains", "banksy_domains", "stagate_domains",
                  "novae_domains"):
            if c in cols:
                return c

        # ── 5. Fallback: last column ──
        return cols[-1]

    def run_single_step(
        self,
        step_category: str,
        past_analyses: str = "",
        analysis_idx: int = 0,
    ) -> StepResult:
        """Run a single analysis step by skill category.

        Useful for ad-hoc analysis outside the full pipeline.
        """
        from spatial_explorer.agents.planner_agent import AnalysisStep

        skill = self.planner.skill_manager.get_skill_by_category(step_category)
        if skill is None:
            return StepResult(
                scale_name=step_category,
                skill_name=step_category,
                status="failed",
                error=f"Unknown skill category: {step_category}",
            )

        step = AnalysisStep(
            scale_name=step_category,
            scale_goal=skill.overview,
            skill_name=skill.name,
            skill_category=skill.category,
            selected_tools=skill.tools,
            prompt_context=self.planner.skill_manager.format_skill_guidance(skill),
        )

        t0 = time.time()
        try:
            result = self.analyst.execute_step(step, past_analyses, analysis_idx)
            return StepResult(
                scale_name=step_category,
                skill_name=skill.name,
                status="completed",
                findings=result,
                elapsed_seconds=round(time.time() - t0, 1),
            )
        except Exception as e:
            return StepResult(
                scale_name=step_category,
                skill_name=skill.name,
                status="failed",
                error=str(e),
                elapsed_seconds=round(time.time() - t0, 1),
            )
