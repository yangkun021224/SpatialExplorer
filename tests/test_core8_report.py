"""Unit tests for the Core8 explainable confidence report (Phase 4 / G4).

Deterministic: hand-built report dicts, no LLM / kernel / dataset.
"""

from __future__ import annotations

from spatial_explorer.agent_runtime.core8_report import (
    build_core8_report,
    render_core8_report_markdown,
    score_function_confidence,
)


def _step(cat, *, status="completed", validated=True, evidence_grounded=True,
          consistency=None, fix="", tools=None, interp="ok"):
    return {
        "skill_category": cat,
        "status": status,
        "selected_tools": tools or [f"{cat}_tool1", f"{cat}_tool2"],
        "validation": {"validated": validated, "evidence_grounded": evidence_grounded},
        "consistency_issues": consistency or [],
        "fix_trigger_source": fix,
        "interpretation": interp,
        "elapsed_seconds": 5.0,
        "error": "" if status != "failed" else "boom",
    }


def test_confidence_levels_from_signals():
    assert score_function_confidence(_step("a"), "ready")["level"] == "high"
    assert score_function_confidence(_step("a"), "proxy")["level"] == "medium"
    assert score_function_confidence(_step("a", consistency=["upstream gap"]))["level"] == "medium"
    assert score_function_confidence(_step("a", fix="failed"))["level"] == "medium"
    assert score_function_confidence(_step("a", validated=False))["level"] == "low"
    assert score_function_confidence(_step("a", status="failed"))["level"] == "failed"
    assert score_function_confidence(
        _step("a", interp="evidence token X_EVIDENCE not found in output")
    )["level"] == "medium"


def _report():
    return {
        "plan_type": "core8_pipeline",
        "core8_evidence_summary": {
            "dataset_name": "unit_ds",
            "platform_guess": "visium",
            "status_counts": {"ready": 2, "proxy": 1, "blocked": 1},
            "executed_functions": ["quality_control", "spatial_domain_detection", "cell_communication"],
            "blocked_functions": ["deconvolution"],
            "function_status": {
                "quality_control": "ready",
                "spatial_domain_detection": "ready",
                "cell_communication": "proxy",
                "deconvolution": "blocked",
            },
            "function_routes": {"cell_communication": "spatial_contact_proxy"},
            "blocked_reasons": {"deconvolution": ["trusted reference h5ad is required"]},
        },
        "step_results": [
            _step("quality_control"),
            _step("spatial_domain_detection"),
            _step("cell_communication"),  # proxy -> medium
        ],
    }


def test_build_report_structure_and_overall():
    struct = build_core8_report(_report())
    assert struct["dataset_name"] == "unit_ds"
    funcs = {f["function"]: f for f in struct["functions"]}
    assert funcs["quality_control"]["confidence"] == "high"
    assert funcs["cell_communication"]["confidence"] == "medium"  # proxy
    assert funcs["cell_communication"]["gating_status"] == "proxy"
    # blocked surfaced with reason
    assert struct["blocked"][0]["function"] == "deconvolution"
    assert "reference" in struct["blocked"][0]["reasons"][0]
    # overall = worst executed = medium
    assert struct["overall_confidence"] == "medium"


def test_markdown_renders_key_sections():
    md = render_core8_report_markdown(build_core8_report(_report()))
    assert "# Analysis Report" in md
    assert "Overall confidence" in md
    assert "Not executed (skipped by gating)" in md
    assert "deconvolution" in md
    assert "quality_control" in md


def test_failed_step_marks_function_failed():
    rep = _report()
    rep["step_results"][0] = _step("quality_control", status="failed")
    struct = build_core8_report(rep)
    qc = [f for f in struct["functions"] if f["function"] == "quality_control"][0]
    assert qc["confidence"] == "failed"
    assert struct["overall_confidence"] == "failed"


def test_ready_tool_fallback_is_low_not_high():
    # A 'ready' function whose selected tool fell back/failed must NOT be high.
    step = {
        "skill_category": "cell_type_annotation",
        "status": "completed",
        "validation": {"validated": True, "evidence_grounded": True},
        "findings": "CELLTYPE_ADAPTER_FALLBACK: RuntimeError: STAMapper subprocess failed",
        "interpretation": "evidence token CELLTYPE_EVIDENCE present",
    }
    assert score_function_confidence(step, "ready")["level"] == "low"


def test_proxy_route_with_fallback_marker_stays_medium():
    # A 'proxy'-gated function uses a fallback route BY DESIGN -> medium, not low.
    step = {
        "skill_category": "cell_communication",
        "status": "completed",
        "validation": {"validated": True, "evidence_grounded": True},
        "findings": "CCI spatial_contact proxy COMMUNICATION_EVIDENCE present",
    }
    assert score_function_confidence(step, "proxy")["level"] == "medium"


def test_tool_used_reflects_actual_executed_tool_not_rank1():
    # Report must name the tool that ACTUALLY ran (from 'tool=' in findings),
    # not the rank-1 candidate in selected_tools.
    from spatial_explorer.agent_runtime.core8_report import _primary_tool
    step = {
        "selected_tools": ["rctd", "card"],  # rank-1 candidate
        "findings": "DECONVOLUTION_ADAPTER_EVIDENCE: tool=spatialdwls mode=giotto spots=120",
    }
    assert _primary_tool(step) == "spatialdwls"
    # SDD DIRECT mode: the method that ACTUALLY ran, not the rank-1 candidate.
    # (regression: MERFISH picked banksy though graphst was selected_tools[0])
    assert _primary_tool({
        "selected_tools": ["graphst", "banksy", "stagate"],
        "findings": "DIRECT_TOOL_START: banksy\nREAL_TOOL_IMPORTED: banksy",
    }) == "banksy"
    # no evidence tool -> fall back to rank-1 candidate
    assert _primary_tool({"selected_tools": ["graphst"], "findings": "no tool token"}) == "graphst"
