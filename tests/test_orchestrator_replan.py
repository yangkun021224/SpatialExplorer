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


def test_truncation_priority_keeps_explicit_domain_detection_over_sdd_prep():
    from spatial_explorer.agents.orchestrator import _truncation_priority

    prep = _make_step(
        name="Targeted STARmap Data Validation and Minimal Preprocessing",
        goal="Prepare the AnnData object and record metadata.",
        cat="spatial_domain_detection",
        tools=("banksy", "graphst"),
    )
    domain = _make_step(
        name="Spatial Domain Detection with BANKSY + GraphST",
        goal="Run BANKSY and GraphST and produce canonical domain columns.",
        cat="spatial_domain_detection",
        tools=("banksy", "graphst"),
    )

    assert _truncation_priority(domain) > _truncation_priority(prep)


def test_direct_sdd_fast_path_skips_llm_debate(tmp_path):
    class _TrackingInterpreter(_FakeInterpreter):
        def __init__(self):
            self.calls = 0

        def interpret_results(self, *a, **kw):
            self.calls += 1
            return super().interpret_results(*a, **kw)

    class _TrackingValidator(_FakeValidator):
        def __init__(self):
            self.calls = 0

        def validate_findings(self, *a, **kw):
            self.calls += 1
            return super().validate_findings(*a, **kw)

    class _FastPathPlanner(_FakePlanner):
        def generate_plan_llm(self, *args, **kwargs):
            raise AssertionError("LLM planner should not be called")

        def plan_to_analysis_steps(self, plan, scout_report=None):
            self.plan_to_analysis_steps_calls.append({
                "plan": plan,
                "scout_report": scout_report,
            })
            return [_make_step(
                name=plan[0]["name"],
                goal=plan[0]["goal"],
                cat=plan[0]["skill_category"],
                tools=plan[0]["tools"],
            )]

    scout_report = {
        "tool_recommendations": {
            "spatial_domain_detection": [
                {"tool_id": "banksy", "score": 8.2},
                {"tool_id": "graphst", "score": 7.6},
            ]
        }
    }
    analyst = _FakeAnalyst(outcomes=["ok"])
    planner = _FastPathPlanner()
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)
    tracking_interpreter = _TrackingInterpreter()
    tracking_validator = _TrackingValidator()
    orch.interpreter = tracking_interpreter
    orch.validator = tracking_validator

    report = orch.run(
        user_goal=(
            "Detect spatial domains with strongest verified tools. "
            "Do not perform downstream pathway analysis."
        ),
        direct_mode=True,
        max_steps=1,
        scout_report=scout_report,
    )

    assert report.plan_type == "direct_sdd"
    assert len(report.debate_history) == 0
    assert planner.generate_calls == []
    assert analyst.calls == ["Spatial Domain Detection with BANKSY + GRAPHST"]
    assert tracking_interpreter.calls == 0
    assert tracking_validator.calls == 0
    assert report.step_results[0].validation["assessment"] == "direct_sdd_local_validation"


def test_direct_sdd_fast_path_skips_vlm_even_when_figures_exist(tmp_path):
    class _FastPathPlanner(_FakePlanner):
        def generate_plan_llm(self, *args, **kwargs):
            raise AssertionError("LLM planner should not be called")

        def plan_to_analysis_steps(self, plan, scout_report=None):
            return [_make_step(
                name=plan[0]["name"],
                goal=plan[0]["goal"],
                cat=plan[0]["skill_category"],
                tools=plan[0]["tools"],
            )]

    vlm = _ScriptVLM(scripts=[{}])
    analyst = _FakeAnalyst(outcomes=["ok_fig"])
    orch = _make_orch(
        analyst,
        planner=_FastPathPlanner(),
        tmp_path=tmp_path,
        vlm=vlm,
    )

    report = orch.run(
        user_goal=(
            "Detect spatial domains with strongest verified tools. "
            "Do not perform downstream pathway analysis."
        ),
        direct_mode=True,
        max_steps=1,
        scout_report={
            "tool_recommendations": {
                "spatial_domain_detection": [{"tool_id": "banksy"}],
            }
        },
    )

    assert report.plan_type == "direct_sdd"
    assert vlm.calls == 0
    assert report.step_results[0].visual_evidence is None


def test_direct_sdd_fast_path_uses_platform_defaults_without_scout(tmp_path):
    class _FastPathPlanner(_FakePlanner):
        def generate_plan_llm(self, *args, **kwargs):
            raise AssertionError("LLM planner should not be called")

        def plan_to_analysis_steps(self, plan, scout_report=None):
            self.plan_to_analysis_steps_calls.append({
                "plan": plan,
                "scout_report": scout_report,
            })
            return [_make_step(
                name=plan[0]["name"],
                goal=plan[0]["goal"],
                cat=plan[0]["skill_category"],
                tools=plan[0]["tools"],
            )]

    platform_context = type(
        "PlatformContext",
        (),
        {"platform": "benchmarkst_mhypo", "n_vars": 155},
    )()
    analyst = _FakeAnalyst(outcomes=["ok"])
    planner = _FastPathPlanner()
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    report = orch.run(
        user_goal=(
            "Only spatial domain detection. Do not perform downstream analysis."
        ),
        direct_mode=True,
        max_steps=1,
        scout_report=None,
        platform_context=platform_context,
    )

    assert report.plan_type == "direct_sdd"
    assert report.debate_history == []
    assert planner.generate_calls == []
    assert analyst.calls == ["Spatial Domain Detection with BANKSY + NOVAE"]
    assert report.final_plan[0]["tools"] == ["banksy", "novae"]


def test_direct_sdd_fast_path_uses_tool_selection_contract_without_scout(tmp_path):
    class _Contract:
        def top_tool_ids(self, function_name, limit=None):
            assert function_name == "spatial_domain_detection"
            ids = ["banksy", "bass", "graphst"]
            return ids if limit is None else ids[:limit]

    class _FastPathPlanner(_FakePlanner):
        def generate_plan_llm(self, *args, **kwargs):
            raise AssertionError("LLM planner should not be called")

        def plan_to_analysis_steps(
            self,
            plan,
            scout_report=None,
            tool_selection_contract=None,
        ):
            self.plan_to_analysis_steps_calls.append({
                "plan": plan,
                "scout_report": scout_report,
                "tool_selection_contract": tool_selection_contract,
            })
            return [_make_step(
                name=plan[0]["name"],
                goal=plan[0]["goal"],
                cat=plan[0]["skill_category"],
                tools=plan[0]["tools"],
            )]

    analyst = _FakeAnalyst(outcomes=["ok"])
    planner = _FastPathPlanner()
    contract = _Contract()
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    report = orch.run(
        user_goal=(
            "Only spatial domain detection. Do not perform downstream analysis."
        ),
        direct_mode=True,
        max_steps=1,
        scout_report=None,
        tool_selection_contract=contract,
    )

    assert report.plan_type == "direct_sdd"
    assert report.debate_history == []
    assert planner.generate_calls == []
    assert analyst.calls == ["Spatial Domain Detection with BANKSY + BASS"]
    assert report.final_plan[0]["tools"] == ["banksy", "bass", "graphst"]
    assert (
        planner.plan_to_analysis_steps_calls[0]["tool_selection_contract"]
        is contract
    )


def test_contract_tool_ids_prefers_runtime_adapter_ids():
    from spatial_explorer.agents.orchestrator import _contract_tool_ids

    class _Contract:
        def top_tool_ids(self, function_name, limit=None):
            raise AssertionError("runtime IDs should be preferred when available")

        def top_runtime_tool_ids(self, function_name, limit=None):
            assert function_name == "pathway_enrichment"
            ids = ["gseapy_dual", "decoupler_ora", "gseapy_dual"]
            return ids if limit is None else ids[:limit]

    assert _contract_tool_ids(
        _Contract(),
        "pathway_enrichment",
        limit=3,
    ) == ["gseapy_dual", "decoupler_ora"]


def test_template_direct_sdd_step_uses_local_interpretation_and_validation(tmp_path):
    class _TrackingInterpreter(_FakeInterpreter):
        def __init__(self):
            self.calls = 0

        def interpret_results(self, *a, **kw):
            self.calls += 1
            return super().interpret_results(*a, **kw)

    class _TrackingValidator(_FakeValidator):
        def __init__(self):
            self.calls = 0

        def validate_findings(self, *a, **kw):
            self.calls += 1
            return super().validate_findings(*a, **kw)

    analyst = _FakeAnalyst(outcomes=["ok"])
    orch = _make_orch(analyst, tmp_path=tmp_path)
    tracking_interpreter = _TrackingInterpreter()
    tracking_validator = _TrackingValidator()
    orch.interpreter = tracking_interpreter
    orch.validator = tracking_validator

    report = _run_steps_cellvoyager(
        orch,
        [_make_step(name="Domains", cat="spatial_domain_detection")],
    )

    assert report.plan_type == "full_spatial_analysis"
    assert tracking_interpreter.calls == 0
    assert tracking_validator.calls == 0
    assert report.step_results[0].validation["assessment"] == "direct_sdd_local_validation"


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


def test_pathway_goal_referencing_domains_does_not_require_new_obs_column():
    from spatial_explorer.agents.orchestrator import Orchestrator
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="Pathways",
        scale_goal=(
            "Run ORA on the top marker genes for each spatial domain "
            "identified upstream using GO and KEGG."
        ),
        skill_name="Pathway Enrichment",
        skill_category="pathway_enrichment",
        selected_tools=["gseapy"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "Analysis completed with enriched GO terms and saved figure.",
    )

    assert not any("new adata.obs column" in issue for issue in issues)
    assert Orchestrator._goal_requires_new_obs_column(
        "run ora for each spatial domain identified upstream"
    ) is False


def test_batch_integration_goal_requires_integration_evidence():
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="Batch correction",
        scale_goal=(
            "Normalize counts, select HVGs, run PCA, and apply Harmony "
            "batch correction across slices to produce a harmonized embedding."
        ),
        skill_name="Batch Integration",
        skill_category="batch_integration",
        selected_tools=["scanpy", "harmonypy"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "Analysis completed: Moran's I spatial autocorrelation genes plotted.",
    )

    assert any("batch integration/correction" in issue for issue in issues)


def test_spatial_variable_gene_goal_requires_svg_evidence():
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="Spatially Variable Genes",
        scale_goal=(
            "Identify spatially variable genes with Moran's I and FDR control."
        ),
        skill_name="Spatially Variable Genes",
        skill_category="spatial_variable_genes",
        selected_tools=["squidpy", "scanpy"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "Analysis completed: GO enrichment terms and pathway barplot saved.",
    )

    assert any("spatially variable gene" in issue for issue in issues)

    clean = orch._check_plan_execution_consistency(
        step,
        "Computed sq.gr.spatial_autocorr Moran statistics and saved SVG table.",
    )
    assert not any("spatially variable gene" in issue for issue in clean)


def test_pathway_goal_requires_enrichment_evidence():
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="Pathway Enrichment",
        scale_goal="Run GO and KEGG pathway enrichment for domain markers.",
        skill_name="Pathway Enrichment",
        skill_category="pathway_enrichment",
        selected_tools=["gseapy"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "Analysis completed: spatial map and marker violin plot saved.",
    )

    assert any("pathway / functional enrichment" in issue for issue in issues)

    clean = orch._check_plan_execution_consistency(
        step,
        "Ran gseapy enrichr and reported GO:BP / KEGG adjusted p-values.",
    )
    assert not any("pathway / functional enrichment" in issue for issue in clean)


def test_deconvolution_goal_requires_adapter_or_no_reference_evidence():
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="Deconvolution",
        scale_goal="Estimate spot-level cell-type proportions from a reference.",
        skill_name="Deconvolution",
        skill_category="deconvolution",
        selected_tools=["spatialdwls", "rctd"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "Analysis completed: pathway enrichment terms saved.",
    )

    assert any("deconvolution" in issue.lower() for issue in issues)

    clean = orch._check_plan_execution_consistency(
        step,
        "DECONVOLUTION_ADAPTER_EVIDENCE: tool=spatialdwls spots=71 result=ok",
    )
    assert not any("deconvolution" in issue.lower() for issue in clean)

    no_reference = orch._check_plan_execution_consistency(
        step,
        "DECONVOLUTION_NO_REFERENCE: trusted reference required",
    )
    assert not any("deconvolution" in issue.lower() for issue in no_reference)


def test_grn_goal_requires_adapter_or_proxy_evidence():
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="GRN",
        scale_goal="Infer regulator-target gene regulatory network edges.",
        skill_name="Gene Regulatory Network",
        skill_category="gene_regulatory_network",
        selected_tools=["arboreto_grnboost2", "pyscenic_grnboost2"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "Analysis completed: QC metrics and pathway plot saved.",
    )

    assert any("gene regulatory network" in issue.lower() for issue in issues)

    clean = orch._check_plan_execution_consistency(
        step,
        "GRN_ADAPTER_EVIDENCE: tool=arboreto_grnboost2 edges=100 result=ok",
    )
    assert not any("gene regulatory network" in issue.lower() for issue in clean)

    proxy = orch._check_plan_execution_consistency(
        step,
        "GRN_PROXY_EVIDENCE: coexpression proxy edges=50",
    )
    assert not any("gene regulatory network" in issue.lower() for issue in proxy)


def test_pathway_biological_integration_does_not_trigger_batch_gate():
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="Pathway Integration",
        scale_goal="Pathway enrichment and biological integration.",
        skill_name="Pathway Enrichment",
        skill_category="pathway_enrichment",
        selected_tools=["gseapy"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "PATHWAY_EVIDENCE: enrichment marker_enrichment_fallback FDR adjusted_p",
    )

    assert not any("batch integration/correction" in issue for issue in issues)


def test_local_direct_summary_knows_deconvolution_and_grn_tokens():
    from spatial_explorer.agents.orchestrator import Orchestrator

    deconv_summary = Orchestrator._local_direct_step_summary(
        _make_step(
            name="Deconvolution",
            goal="Estimate cell proportions",
            cat="deconvolution",
            tools=("spatialdwls",),
        ),
        "DECONVOLUTION_ADAPTER_EVIDENCE: tool=spatialdwls spots=71",
    )
    grn_summary = Orchestrator._local_direct_step_summary(
        _make_step(
            name="GRN",
            goal="Infer regulator-target edges",
            cat="gene_regulatory_network",
            tools=("arboreto_grnboost2",),
        ),
        "GRN_ADAPTER_EVIDENCE: tool=arboreto_grnboost2 edges=100",
    )

    assert "DECONVOLUTION_ADAPTER_EVIDENCE present" in deconv_summary
    assert "GRN_ADAPTER_EVIDENCE present" in grn_summary


def test_core8_functions_have_direct_template_and_summary_contracts():
    from spatial_explorer.agent_runtime.taxonomy import CORE8_FUNCTIONS
    from spatial_explorer.agents.analyst_agent import AnalystAgent
    from spatial_explorer.agents.orchestrator import (
        Orchestrator,
        _DIRECT_EXECUTION_SKILL_CATEGORIES,
    )

    expected_tokens = {
        "quality_control": "QC_EVIDENCE",
        # 74f62aa made the SDD summary report the columns it actually produced
        # instead of claiming evidence; that phrase is its evidence marker now.
        "spatial_domain_detection": "domain columns actually produced",
        "spatial_variable_genes": "SVG_EVIDENCE",
        "cell_type_annotation": "CELLTYPE_EVIDENCE",
        "deconvolution": "DECONVOLUTION_ADAPTER_EVIDENCE",
        "pathway_enrichment": "PATHWAY_EVIDENCE",
        "cell_communication": "COMMUNICATION_EVIDENCE",
        "gene_regulatory_network": "GRN_ADAPTER_EVIDENCE",
    }

    assert set(CORE8_FUNCTIONS).issubset(_DIRECT_EXECUTION_SKILL_CATEGORIES)
    for function in CORE8_FUNCTIONS:
        step = _make_step(
            name=function,
            goal=f"Run {function}",
            cat=function,
            tools=("arboreto_grnboost2",)
            if function == "gene_regulatory_network"
            else ("spatialdwls",)
            if function == "deconvolution"
            else ("scanpy",),
        )
        if function != "spatial_domain_detection":
            override = AnalystAgent._verified_non_sdd_code_override(step)
            contract = AnalystAgent._direct_non_sdd_contract(function)
            assert override, function
            assert contract, function
        summary = Orchestrator._local_direct_step_summary(
            step,
            expected_tokens[function],
        )
        assert expected_tokens[function] in summary


def test_select_best_domain_col_uses_platform_fallback_without_ari():
    from spatial_explorer.agents.orchestrator import Orchestrator

    cols = ["banksy_domains", "novae_domains"]
    merfish = type("PlatformContext", (), {"platform": "merfish"})()
    assert Orchestrator._select_best_domain_col(
        cols, "", platform_context=merfish,
    ) == "banksy_domains"

    starmap = type("PlatformContext", (), {"platform": "starmap"})()
    assert Orchestrator._select_best_domain_col(
        ["banksy_domains", "graphst_domains"], "", platform_context=starmap,
    ) == "banksy_domains"

    visium = type("PlatformContext", (), {"platform": "visium"})()
    assert Orchestrator._select_best_domain_col(
        ["graphst_domains", "stagate_domains"], "", platform_context=visium,
    ) == "graphst_domains"


def test_negated_downstream_pathway_goal_does_not_require_enrichment():
    from spatial_explorer.agents.orchestrator import Orchestrator
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="Spatial Domain Detection",
        scale_goal=(
            "Detect spatial domains and evaluate ARI/NMI/PAS. "
            "Do not perform downstream pathway analysis."
        ),
        skill_name="Spatial Domain Detection",
        skill_category="spatial_domain_detection",
        selected_tools=["banksy", "graphst"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "Produced columns: ['banksy_domains', 'graphst_domains']; ARI computed.",
    )

    assert Orchestrator._goal_negates_pathway_analysis(
        step.scale_goal.lower()
    ) is True
    assert not any("pathway / functional enrichment" in issue for issue in issues)


def test_preprocessing_goal_requires_qc_evidence():
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="Targeted STARmap Preprocessing",
        scale_goal=(
            "Validate raw counts, run QC, and preserve count layers before "
            "normalization."
        ),
        skill_name="Preprocessing",
        skill_category="preprocessing",
        selected_tools=["scanpy"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "Analysis completed: pathway barplot and UMAP figure saved.",
    )

    assert any("QC / preprocessing" in issue for issue in issues)

    clean = orch._check_plan_execution_consistency(
        step,
        "QC summary: total_counts and n_genes computed; normalize_total/log1p done.",
    )
    assert not any("QC / preprocessing" in issue for issue in clean)


def test_morphology_validation_word_does_not_trigger_qc_gate():
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="Spatial domains",
        scale_goal="Discover spatial domains and validate against morphology.",
        skill_name="Spatial Domain Detection",
        skill_category="spatial_domain_detection",
        selected_tools=["banksy", "graphst"],
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "DIRECT_TOOL_SUCCEEDED_COLUMNS: ['banksy_domains', 'graphst_domains']",
    )

    assert not any("QC / preprocessing" in issue for issue in issues)


def test_fix_step_still_records_goal_drift_without_recursive_replan():
    from spatial_explorer.agents.planner_agent import AnalysisStep

    orch = _make_orch(_FakeAnalyst(outcomes=["ok"]))
    step = AnalysisStep(
        scale_name="[FIX] Apply Harmony Batch Correction",
        scale_goal=(
            "Apply Harmony batch correction across slices and store a "
            "harmonized embedding."
        ),
        skill_name="Batch Integration",
        skill_category="batch_integration",
        selected_tools=["harmonypy", "scanpy"],
        is_fix_step=True,
    )

    issues = orch._check_plan_execution_consistency(
        step,
        "Analysis completed: GO enrichment terms and pathway barplot saved.",
    )

    assert any("batch integration/correction" in issue for issue in issues)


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


class _ScriptVLM:
    """VLM that returns a scripted VisualEvidence per call. Each entry is
    a dict passed to VisualEvidence(**dict); exhausted list → empty evidence."""
    def __init__(self, scripts):
        self._scripts = list(scripts)
        self.calls = 0

    def interpret_figures(self, *a, **kw):
        from spatial_explorer.agents.vlm_interpreter import VisualEvidence
        self.calls += 1
        if not self._scripts:
            return VisualEvidence()
        spec = self._scripts.pop(0)
        return VisualEvidence(**spec) if spec else VisualEvidence()


class _FakeAnalyst:
    """Analyst that lets us script each step's outcome."""
    def __init__(self, outcomes):
        self.outcomes = list(outcomes)  # each: "ok", "empty", "raise"
        self.calls: list[str] = []
        self.executor = _FakeExecutor()
        self._last_analysis = {"first_step_code": ""}

    def execute_step_direct(self, step, past_analyses, analysis_idx=0,
                            domain_context=None, **kwargs):
        self.calls.append(step.scale_name)
        outcome = self.outcomes.pop(0) if self.outcomes else "ok"
        if outcome == "raise":
            raise RuntimeError("synthetic-step-crash")
        if outcome == "empty":
            # Goal promises a domain column but findings lack any column evidence
            return "Step ran but produced nothing useful."
        if outcome == "ok_fig":
            # Successful step that also drops a PNG into figures/ so the
            # orchestrator's VLM branch is entered on the next validation.
            import os
            fig_dir = os.path.join(self.executor.output_dir, "figures")
            os.makedirs(fig_dir, exist_ok=True)
            fname = f"step{len(self.calls)}_{step.scale_name.replace(' ', '_')}.png"
            with open(os.path.join(fig_dir, fname), "wb") as f:
                f.write(b"\x89PNG\r\n\x1a\n")  # PNG magic — enough to be counted
            return ("adata.obs['banksy_domains'] = labels\n"
                    f"Saved figure to {fname}\n")
        return ("adata.obs['banksy_domains'] = labels\n"
                "Saved figure to umap.png\n")

    def execute_step(self, step, past_analyses, analysis_idx=0, **kwargs):
        return self.execute_step_direct(
            step,
            past_analyses,
            analysis_idx=analysis_idx,
            **kwargs,
        )

    def review_plan(self, *a, **kw):
        return {"verdict": "approved", "overall_score": 8,
                "reasoning": "ok", "suggestions": []}


class _ModeTrackingAnalyst(_FakeAnalyst):
    def __init__(self):
        super().__init__(outcomes=["ok", "ok"])
        self.direct_calls: list[str] = []
        self.cellvoyager_calls: list[str] = []

    def execute_step_direct(self, step, past_analyses, analysis_idx=0,
                            domain_context=None, **kwargs):
        self.direct_calls.append(step.scale_name)
        return super().execute_step_direct(
            step,
            past_analyses,
            analysis_idx=analysis_idx,
            domain_context=domain_context,
            **kwargs,
        )

    def execute_step(self, step, past_analyses, analysis_idx=0, **kwargs):
        self.cellvoyager_calls.append(step.scale_name)
        return ("CellVoyager result for "
                f"{step.scale_name}\nSaved figure to cellvoyager.png\n")


class _ContextTrackingAnalyst(_FakeAnalyst):
    def __init__(self):
        super().__init__(outcomes=["ok"])
        self.domain_contexts: list[dict | None] = []

    def execute_step_direct(self, step, past_analyses, analysis_idx=0,
                            domain_context=None, **kwargs):
        self.domain_contexts.append(dict(domain_context or {}))
        return super().execute_step_direct(
            step,
            past_analyses,
            analysis_idx=analysis_idx,
            domain_context=domain_context,
            **kwargs,
        )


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
        self.plan_to_analysis_steps_calls: list[dict] = []
        self.generate_calls: list[dict] = []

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

    def generate_plan_llm(self, user_goal, data_summary, tissue_type,
                          scout_report=None, morphology_summary=None,
                          platform_context=None, tool_selection_contract=None):
        self.generate_calls.append({
            "scout_report": scout_report,
            "tool_selection_contract": tool_selection_contract,
        })
        return [{
            "step_number": 1,
            "name": "Domains",
            "goal": "detect domains",
            "skill_category": "spatial_domain_detection",
            "tools": ["banksy"],
            "rationale": "x",
        }]

    def plan_to_analysis_steps(self, plan, scout_report=None, tool_selection_contract=None):
        self.plan_to_analysis_steps_calls.append({
            "plan": plan,
            "scout_report": scout_report,
            "tool_selection_contract": tool_selection_contract,
        })
        return []


def _make_orch(analyst, planner=None, tmp_path=None, vlm=None):
    from spatial_explorer.agents.orchestrator import Orchestrator
    if tmp_path is not None:
        analyst.executor.output_dir = str(tmp_path)
    return Orchestrator(
        planner=planner or _FakePlanner(),
        analyst=analyst,
        interpreter=_FakeInterpreter(),
        validator=_FakeValidator(),
        vlm=vlm if vlm is not None else _FakeVLM(),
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


def _run_steps_cellvoyager(orch, steps, **run_kwargs):
    """Invoke run() through the notebook-mode branch with fake execution."""
    orch.planner.plan = lambda *a, **kw: steps
    orch.planner.plan_to_analysis_steps = lambda p, scout_report=None: steps
    return orch.run(plan_type="full_spatial_analysis", direct_mode=False,
                    max_steps=0, **run_kwargs)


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


def test_replan_fires_when_cellvoyager_domain_step_does_not_persist_column(tmp_path):
    analyst = _FakeAnalyst(outcomes=["ok", "ok"])
    import anndata as ad
    import pandas as pd
    import numpy as np

    adata = ad.AnnData(X=np.zeros((6, 2), dtype=np.float32))
    adata.obs["original_domain"] = pd.Categorical(["1", "1", "2", "2", "3", "3"])
    adata.obs["slices"] = pd.Categorical(["A", "A", "B", "B", "C", "C"])
    h5ad_path = tmp_path / "adata.h5ad"
    adata.write_h5ad(h5ad_path)
    analyst.executor.h5ad_path = str(h5ad_path)

    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    report = _run_steps_cellvoyager(orch, [_make_step()])

    assert len(planner.inject_calls) == 1
    assert report.replan_events
    assert "consistency" in report.replan_events[0]["reason"].lower()
    assert analyst.calls == ["Domains", "[FIX] produce banksy_domains"]


def test_guarded_steps_use_direct_execution_even_when_global_direct_mode_false(tmp_path):
    analyst = _ModeTrackingAnalyst()
    planner = _FakePlanner()
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    sdd_step = _make_step(name="Domains", cat="spatial_domain_detection")
    svg_step = _make_step(
        name="SVGs",
        goal="Find spatially variable genes.",
        cat="spatial_variable_genes",
        tools=("squidpy",),
    )
    pathway_step = _make_step(
        name="Pathways",
        goal="Run pathway enrichment for domain marker genes.",
        cat="pathway_enrichment",
        tools=("gseapy",),
    )
    celltype_step = _make_step(
        name="Cell Types",
        goal="Annotate cell types within spatial domains.",
        cat="cell_type_annotation",
        tools=("celltypist",),
    )
    de_step = _make_step(
        name="Markers",
        goal="Find marker genes across spatial domains.",
        cat="differential_expression",
        tools=("scanpy",),
    )
    comm_step = _make_step(
        name="Communication",
        goal="Analyze inter-domain communication.",
        cat="cell_communication",
        tools=("cellchat",),
    )

    _run_steps_cellvoyager(
        orch, [sdd_step, celltype_step, svg_step, de_step, pathway_step, comm_step]
    )

    assert "Domains" in analyst.direct_calls
    assert "Domains" not in analyst.cellvoyager_calls
    assert "Cell Types" in analyst.direct_calls
    assert "SVGs" in analyst.direct_calls
    assert "Markers" in analyst.direct_calls
    assert "Pathways" in analyst.direct_calls
    assert "Communication" in analyst.direct_calls
    assert "Communication" not in analyst.cellvoyager_calls


def test_deconvolution_and_grn_use_direct_execution_when_global_direct_mode_false(tmp_path):
    analyst = _ModeTrackingAnalyst()
    planner = _FakePlanner()
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    deconv_step = _make_step(
        name="Deconvolution",
        goal="Estimate spot-level cell-type proportions from a reference.",
        cat="deconvolution",
        tools=("spatialdwls", "rctd"),
    )
    grn_step = _make_step(
        name="GRN",
        goal="Infer a gene regulatory network from expression.",
        cat="gene_regulatory_network",
        tools=("arboreto_grnboost2", "pyscenic_grnboost2"),
    )

    _run_steps_cellvoyager(orch, [deconv_step, grn_step])

    assert "Deconvolution" in analyst.direct_calls
    assert "GRN" in analyst.direct_calls
    assert "Deconvolution" not in analyst.cellvoyager_calls
    assert "GRN" not in analyst.cellvoyager_calls


def test_no_scout_uses_platform_context_n_classes_for_sdd(tmp_path):
    platform_context = type(
        "PlatformContext",
        (),
        {"ground_truth_n_classes": 4},
    )()
    analyst = _ContextTrackingAnalyst()
    planner = _FakePlanner()
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)
    step = _make_step(
        name="STARmap domains",
        goal="Detect spatial domains on STARmap.",
        cat="spatial_domain_detection",
        tools=("banksy", "graphst"),
    )

    _run_steps_cellvoyager(
        orch,
        [step],
        platform_context=platform_context,
    )

    assert analyst.domain_contexts
    assert analyst.domain_contexts[0]["n_classes"] == 4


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


# ----------------------------------------------------------------------
# P0-1: VLM CONFLICT → replan tests
# ----------------------------------------------------------------------
def test_should_inject_fix_step_on_high_conf_vlm_conflict():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(
        scale_name="x", skill_name="x", status="completed",
        findings="domain column produced",
        visual_evidence={
            "consistency_check": "CONFLICT", "confidence": 0.85,
            "summary": "figure shows 2 clusters, text claims 7",
        },
    )
    assert Orchestrator._should_inject_fix_step(sr) is True
    assert Orchestrator._fix_trigger_source(sr) == "vlm_conflict"


def test_should_not_inject_on_low_conf_vlm_conflict():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(
        scale_name="x", skill_name="x", status="completed",
        visual_evidence={
            "consistency_check": "CONFLICT", "confidence": 0.65,
            "summary": "maybe a mismatch",
        },
    )
    # Below VLM_CONFLICT_CONFIDENCE_THRESHOLD (0.70) → treat as noise
    assert Orchestrator._should_inject_fix_step(sr) is False


def test_should_not_inject_on_none_conf_vlm_conflict():
    """Parse-failed confidence (None) must not trigger replan — conservative.

    If the VLM response was unparseable, confidence is None (per P0-1 fix).
    We must treat this as "unknown" and NOT fire a fix step, so a broken
    parser never manufactures a false-positive replan cycle.
    """
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(
        scale_name="x", skill_name="x", status="completed",
        visual_evidence={
            "consistency_check": "CONFLICT", "confidence": None,
            "summary": "unparseable VLM response",
        },
    )
    assert Orchestrator._should_inject_fix_step(sr) is False
    assert Orchestrator._fix_trigger_source(sr) == ""


def test_vlm_match_never_triggers_replan():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(
        scale_name="x", skill_name="x", status="completed",
        visual_evidence={
            "consistency_check": "MATCH", "confidence": 0.98,
            "summary": "figure agrees with text",
        },
    )
    assert Orchestrator._should_inject_fix_step(sr) is False


def test_fix_trigger_source_combines_consistency_and_vlm():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(
        scale_name="x", skill_name="x", status="completed",
        consistency_issues=["no obs column found"],
        visual_evidence={
            "consistency_check": "CONFLICT", "confidence": 0.9,
            "summary": "nothing plotted",
        },
    )
    assert Orchestrator._fix_trigger_source(sr) == "consistency+vlm_conflict"


def test_fix_reason_includes_vlm_verdict():
    from spatial_explorer.agents.orchestrator import Orchestrator, StepResult
    sr = StepResult(
        scale_name="x", skill_name="x", status="completed",
        visual_evidence={
            "consistency_check": "CONFLICT", "confidence": 0.88,
            "summary": "figure shows 2 clusters",
            "consistency_note": "text claims 7 spatial domains",
        },
    )
    reason = Orchestrator._fix_reason_from_result(sr)
    assert "VLM CONFLICT" in reason
    assert "0.88" in reason
    assert "text claims 7" in reason


def test_replan_fires_on_vlm_conflict(tmp_path):
    analyst = _FakeAnalyst(outcomes=["ok_fig", "ok"])
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    vlm = _ScriptVLM(scripts=[{
        "summary": "figure shows 2 clusters but text claims 7",
        "observations": ["only 2 colors visible"],
        "consistency_check": "CONFLICT",
        "consistency_note": "text claims 7 spatial domains, figure shows 2",
        "confidence": 0.88,
    }])
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path, vlm=vlm)

    report = _run_steps(orch, [_make_step()])
    assert vlm.calls == 1
    assert len(planner.inject_calls) == 1
    assert report.replan_events
    ev = report.replan_events[0]
    assert ev["trigger_source"] == "vlm_conflict"
    assert "VLM CONFLICT" in ev["reason"]
    assert report.vlm_triggered_replans == 1
    # Original step's StepResult captures the trigger source
    sr0 = report.step_results[0]
    assert sr0.fix_trigger_source == "vlm_conflict"


def test_replan_skipped_on_vlm_conflict_below_threshold(tmp_path):
    analyst = _FakeAnalyst(outcomes=["ok_fig"])
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    vlm = _ScriptVLM(scripts=[{
        "summary": "low-confidence read",
        "observations": ["blurry"],
        "consistency_check": "CONFLICT",
        "consistency_note": "not confident",
        "confidence": 0.60,  # below 0.70 threshold
    }])
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path, vlm=vlm)

    report = _run_steps(orch, [_make_step()])
    assert vlm.calls == 1
    assert planner.inject_calls == []
    assert report.replan_events == []
    assert report.vlm_triggered_replans == 0


def test_vlm_triggered_replans_capped_at_one(tmp_path):
    from spatial_explorer.agents.orchestrator import Orchestrator
    assert Orchestrator.MAX_VLM_TRIGGERED_REPLANS_PER_RUN == 1

    # Outcome order: S0 fig → FIX no-fig → S1 fig. Both original steps
    # produce figures → VLM runs on both; FIX step has no figure so VLM is skipped.
    # Both CONFLICT verdicts are high-confidence, but only the first should
    # translate into an injected fix step because of the VLM sub-budget.
    analyst = _FakeAnalyst(outcomes=["ok_fig", "ok", "ok_fig"])
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    vlm = _ScriptVLM(scripts=[
        {"summary": "figure mismatch",
         "observations": ["2 clusters"],
         "consistency_check": "CONFLICT",
         "consistency_note": "7 vs 2",
         "confidence": 0.85},
        {"summary": "again mismatch",
         "observations": ["3 clusters"],
         "consistency_check": "CONFLICT",
         "consistency_note": "still wrong",
         "confidence": 0.90},
    ])
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path, vlm=vlm)

    report = _run_steps(
        orch,
        [_make_step(name="S0"), _make_step(name="S1")],
    )
    # VLM ran for both original steps (FIX step carries no new figure)
    assert vlm.calls == 2
    # Only ONE fix step injected because of VLM-only sub-budget
    vlm_events = [e for e in report.replan_events if e["trigger_source"] == "vlm_conflict"]
    assert len(vlm_events) == 1
    assert report.vlm_triggered_replans == 1


def test_report_to_dict_includes_vlm_replan_fields(tmp_path):
    analyst = _FakeAnalyst(outcomes=["ok_fig", "ok"])
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    vlm = _ScriptVLM(scripts=[{
        "summary": "mismatch",
        "observations": ["x"],
        "consistency_check": "CONFLICT",
        "consistency_note": "n",
        "confidence": 0.9,
    }])
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path, vlm=vlm)
    report = _run_steps(orch, [_make_step()])

    d = report.to_dict()
    assert d["vlm_triggered_replans"] == 1
    assert d["replan_events"][0]["trigger_source"] == "vlm_conflict"
    assert d["step_results"][0]["fix_trigger_source"] == "vlm_conflict"


def test_replan_serialized_in_report_to_dict(tmp_path):
    analyst = _FakeAnalyst(outcomes=["raise", "ok"])
    planner = _FakePlanner(fix_step_factory=_make_fix_step)
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)
    report = _run_steps(orch, [_make_step()])

    d = report.to_dict()
    assert "replan_events" in d
    assert len(d["replan_events"]) == 1
    assert d["replan_events"][0]["fix_skill_category"] == "spatial_domain_detection"


def test_run_threads_scout_report_into_plan_to_analysis_steps(tmp_path):
    planner = _FakePlanner()
    analyst = _FakeAnalyst(outcomes=[])
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)
    scout = object()

    report = orch.run(
        user_goal="detect spatial domains",
        adata_summary="synthetic data",
        scout_report=scout,
        direct_mode=True,
    )

    assert report.plan_type == "llm_debate"
    assert planner.plan_to_analysis_steps_calls
    assert planner.plan_to_analysis_steps_calls[0]["scout_report"] is scout


def test_run_threads_tool_selection_contract_into_planner(tmp_path):
    planner = _FakePlanner()
    analyst = _FakeAnalyst(outcomes=[])
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)
    contract = object()

    report = orch.run(
        user_goal="detect spatial domains",
        adata_summary="synthetic data",
        tool_selection_contract=contract,
        direct_mode=True,
    )

    assert report.plan_type == "llm_debate"
    assert planner.generate_calls
    assert planner.generate_calls[0]["tool_selection_contract"] is contract
    assert planner.plan_to_analysis_steps_calls
    assert (
        planner.plan_to_analysis_steps_calls[0]["tool_selection_contract"]
        is contract
    )


def test_preview_core8_pipeline_blueprint_does_not_execute_steps(tmp_path):
    from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
        Core8PipelineResources,
        build_core8_pipeline_blueprint,
    )
    from spatial_explorer.data_scout.data_profile import DataProfile

    reference = tmp_path / "reference.h5ad"
    lr_db = tmp_path / "lr.tsv"
    gmt = tmp_path / "genesets.gmt"
    tf_list = tmp_path / "tfs.txt"
    for path in (reference, lr_db, gmt, tf_list):
        path.write_text("placeholder\n", encoding="utf-8")
    profile = DataProfile(
        n_obs=1500,
        n_vars=6000,
        zero_ratio=0.9,
        median_umi=2800.0,
        spatial_bbox_width=1200.0,
        spatial_bbox_height=900.0,
        spot_density=0.001,
        platform_guess="visium",
        platform_confidence="high",
        morans_I_top20_mean=0.25,
        morans_I_top20_max=0.55,
        morans_I_top20_min=0.07,
        morans_I_top5_genes={"G1": 0.55},
        morans_computation_status="ok",
        has_reference_scrna=True,
        species_guess="human",
        species_confidence="medium",
        scale_bin="medium",
        sparsity_bin="medium",
        dataset_name="preview_unit_dataset",
    )
    blueprint = build_core8_pipeline_blueprint(
        profile,
        Core8PipelineResources(
            reference_h5ad=reference,
            ligand_receptor_resource=lr_db,
            pathway_gmt=gmt,
            tf_list=tf_list,
        ),
        top_n=2,
    )
    analyst = _FakeAnalyst(outcomes=["ok"])
    orch = _make_orch(analyst, tmp_path=tmp_path)

    report = orch.preview_core8_pipeline(blueprint)

    assert analyst.calls == []
    assert report.plan_type == "core8_pipeline_preview"
    assert report.total_steps == 8
    assert report.completed_steps == 0
    assert report.failed_steps == 0
    assert len(report.step_results) == 8
    assert all(step.status == "skipped" for step in report.step_results)
    assert report.step_results[0].skill_category == "quality_control"
    assert report.step_results[-1].selected_tools == [
        "arboreto_grnboost2",
        "pyscenic_grnboost2",
    ]
    assert report.final_plan[0]["skill_category"] == "quality_control"
    assert report.core8_evidence_summary["schema_version"] == (
        "agent_runtime_core8_pipeline_blueprint.v1"
    )


def test_core8_preview_only_steps_are_skipped_if_misrouted_to_run(tmp_path):
    from spatial_explorer.agent_runtime.core8_pipeline_blueprint import (
        Core8PipelineResources,
        build_core8_pipeline_blueprint,
        build_core8_pipeline_steps,
    )
    from spatial_explorer.data_scout.data_profile import DataProfile

    profile = DataProfile(
        n_obs=100,
        n_vars=500,
        zero_ratio=0.8,
        median_umi=1000.0,
        spatial_bbox_width=100.0,
        spatial_bbox_height=100.0,
        spot_density=0.01,
        platform_guess="visium",
        platform_confidence="high",
        morans_I_top20_mean=0.2,
        morans_I_top20_max=0.5,
        morans_I_top20_min=0.01,
        morans_I_top5_genes={"G1": 0.5},
        morans_computation_status="ok",
        has_reference_scrna=False,
        species_guess="human",
        species_confidence="medium",
        scale_bin="small",
        sparsity_bin="medium",
        dataset_name="preview_only_guard",
    )
    tf_list = tmp_path / "tf.txt"
    tf_list.write_text("TF1\n", encoding="utf-8")
    blueprint = build_core8_pipeline_blueprint(
        profile,
        Core8PipelineResources(tf_list=tf_list),
        top_n=1,
    )
    steps = build_core8_pipeline_steps(blueprint)
    analyst = _FakeAnalyst(outcomes=["raise"] * len(steps))
    planner = _FakePlanner()
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)

    report = _run_steps(orch, steps)

    assert analyst.calls == []
    assert report.completed_steps == 0
    assert report.failed_steps == 0
    assert report.total_steps == len(steps)
    assert all(step.status == "skipped" for step in report.step_results)


def test_run_threads_max_rounds_into_debate_plan(tmp_path):
    planner = _FakePlanner()
    analyst = _FakeAnalyst(outcomes=[])
    orch = _make_orch(analyst, planner=planner, tmp_path=tmp_path)
    captured = {}

    def fake_debate_plan(user_goal, data_summary, tissue_type,
                         max_rounds=3, **kwargs):
        captured["max_rounds"] = max_rounds
        return ([], [], [])

    orch.debate_plan = fake_debate_plan

    report = orch.run(
        user_goal="detect spatial domains",
        adata_summary="synthetic data",
        direct_mode=True,
        max_rounds=1,
    )

    assert report.plan_type == "llm_debate"
    assert captured["max_rounds"] == 1
