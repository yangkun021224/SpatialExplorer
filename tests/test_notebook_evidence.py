"""main_notebook.ipynb is THE final report — its per-step evidence cell must carry the full
proof: all artifact files, key metrics, AND the literature references (which the report record
holds per-function but the notebook used to drop)."""
from spatial_explorer.agent_runtime.core8_figures import _validation_md, _planning_gating_md


def test_planning_gating_section_lists_ran_and_blocked_with_reasons():
    report = {
        "gating": {"status_counts": {"ready": 4, "proxy": 1, "blocked": 3},
                   "executed_functions": ["quality_control", "spatial_domain_detection"]},
        "blocked": [
            {"function": "cell_type_annotation", "reasons": ["trusted reference h5ad is required"]},
            {"function": "gene_regulatory_network", "reasons": ["TF list is required"]},
        ],
    }
    md = _planning_gating_md(report)
    assert "quality_control" in md and "spatial_domain_detection" in md       # ran
    assert "cell_type_annotation" in md and "reference h5ad" in md            # blocked + reason
    assert "gene_regulatory_network" in md and "TF list" in md
    assert "gat" in md.lower()                                                # framed as gating
    assert "ready" in md and "blocked" in md                                  # summary counts


def _report():
    return {
        "functions": [{
            "function": "spatial_variable_genes",
            "gating_status": "ready", "route": "svg_topn_agent_contract",
            "confidence": "high", "confidence_reasons": ["step completed"],
            "metrics": {"n_genes": 500},
            "artifacts": ["csv/svg/sparkx.csv", "csv/svg/sparkx_result.v1.json"],
            "references": [
                {"title": "A spatially variable gene benchmark", "year": "2026",
                 "source": "PubMed", "url": "https://pubmed.ncbi.nlm.nih.gov/12345/"},
                {"title": "Second relevant paper", "year": "2025", "source": "PubMed"},
            ],
        }],
        "benchmark_metrics": [],
    }


def test_validation_cell_lists_all_proof_files():
    md = _validation_md("spatial_variable_genes", _report())
    assert "csv/svg/sparkx.csv" in md
    assert "csv/svg/sparkx_result.v1.json" in md   # NOT just the first artifact


def test_validation_cell_includes_key_metrics():
    md = _validation_md("spatial_variable_genes", _report())
    assert "n_genes=500" in md


def test_validation_cell_includes_literature_references():
    md = _validation_md("spatial_variable_genes", _report())
    assert "A spatially variable gene benchmark" in md   # literature written into the notebook
    assert "https://pubmed.ncbi.nlm.nih.gov/12345/" in md
    assert "Second relevant paper" in md
    assert "Literature" in md


# ── 16.1: the core innovation — blind tool selection — must be VISIBLE in the notebook ──

def test_validation_cell_shows_blind_tool_selection_with_candidates():
    r = _report()
    r["functions"][0]["tool_used"] = "sparkx"
    r["functions"][0]["tool_candidates"] = ["sparkx", "moran_i", "spanve", "nnsvg"]
    md = _validation_md("spatial_variable_genes", r)
    assert "Tool selection" in md
    assert "sparkx" in md and "moran_i" in md and "nnsvg" in md   # candidates listed
    assert "blind" in md.lower() and "ground truth" in md.lower()  # framed as blind / GT-free


def test_executive_summary_built_from_report():
    from spatial_explorer.agent_runtime.core8_figures import _executive_summary_md
    report = {
        "dataset_name": "dlpfc151673_visium", "platform_guess": "visium",
        "gating": {"executed_functions": ["quality_control", "spatial_domain_detection"]},
        "functions": [
            {"function": "quality_control", "tool_used": "scrublet", "confidence": "medium",
             "metrics": {"doublet_rate": 0.0072}},
            {"function": "spatial_domain_detection", "tool_used": "graphst", "confidence": "high",
             "metrics": {}},
        ],
        "benchmark_metrics": [{"metric": "ARI", "agent_value": 0.633}],
    }
    md = _executive_summary_md(report)
    assert "Executive summary" in md
    assert "dlpfc151673_visium" in md
    assert "scrublet" in md and "graphst" in md          # per-function tools
    assert "2 of 8" in md                                # ran count
    assert "blind" in md.lower()
    assert "Overall confidence: medium" in md            # floor (qc medium < sdd high)
    assert "0.633" in md                                 # ARI shown as benchmark audit


def test_confidence_downgrades_bounded_smoke_to_medium():
    from spatial_explorer.agent_runtime.core8_report import score_function_confidence
    step = {"status": "completed",
            "validation": {"validated": True, "evidence_grounded": True},
            "findings": ("QC_ADAPTER_EVIDENCE: tool=scrublet scored=2500 coverage=0.69 "
                         "evidence_level=bounded_bridge_smoke")}
    out = score_function_confidence(step, gating_status="ready")
    assert out["level"] == "medium"   # a 69%-coverage smoke run is NOT high confidence
    assert any(("bounded" in r.lower() or "smoke" in r.lower() or "partial" in r.lower())
               for r in out["reasons"])


def test_confidence_stays_high_for_full_clean_step():
    from spatial_explorer.agent_runtime.core8_report import score_function_confidence
    step = {"status": "completed",
            "validation": {"validated": True, "evidence_grounded": True},
            "findings": "SVG_ADAPTER_EVIDENCE: n_genes=500 done"}
    out = score_function_confidence(step, gating_status="ready")
    assert out["level"] == "high"


def test_vlm_md_rewords_unclear_no_text_as_independent_reading():
    import types
    from spatial_explorer.agent_runtime.core8_figures import _format_vlm_md
    ev = types.SimpleNamespace(
        summary="figures show domains", observations=["obs1"],
        consistency_check="UNCLEAR",
        consistency_note="No text finding was provided for comparison.",
        confidence=0.82, is_empty=lambda: False)
    md = _format_vlm_md(ev)
    assert "Figure reading (independent)" in md
    assert "Consistency check:** UNCLEAR" not in md   # not framed as a failed/uncertain check
    assert "0.82" in md


def test_vlm_md_keeps_real_consistency_check_when_present():
    import types
    from spatial_explorer.agent_runtime.core8_figures import _format_vlm_md
    ev = types.SimpleNamespace(
        summary="s", observations=[], consistency_check="MATCH",
        consistency_note="text agrees with figures", confidence=0.9, is_empty=lambda: False)
    md = _format_vlm_md(ev)
    assert "Consistency check:** MATCH" in md


def test_blind_validation_leads_with_pas_before_ari():
    from spatial_explorer.agent_runtime.core8_figures import _blind_validation_md
    md = _blind_validation_md(
        [{"column": "graphst_domains", "n_domains": 7, "ari": 0.633, "nmi": 0.732, "pas": 0.0186}])
    assert md.index("PAS") < md.index("ARI")            # blind signal leads, ARI demoted
    assert "0.0186" in md and "0.633" in md             # both present
    assert "no ground truth" in md.lower()
    assert "not used in production" in md.lower()
    assert "spatially coherent" in md                   # PAS 0.0186 < 0.05 -> coherent


def test_blind_validation_no_gt_frames_blind_as_primary():
    from spatial_explorer.agent_runtime.core8_figures import _blind_validation_no_gt_md
    md = _blind_validation_no_gt_md(["graphst_domains"])
    assert "no ground truth" in md.lower()
    assert "PAS" in md and "Biological coherence" in md
    assert "not computable" in md.lower()               # honest about ARI/NMI absence


def test_validation_cell_sdd_shows_blind_pas_criterion_and_oracle_audit():
    r = {
        "functions": [{
            "function": "spatial_domain_detection", "gating_status": "ready",
            "route": "sdd_topn_agent_contract", "confidence": "high",
            "confidence_reasons": ["step completed"], "metrics": {}, "artifacts": [],
            "tool_used": "graphst",
            "tool_candidates": ["graphst", "banksy", "stagate", "spagcn"],
            "references": [],
        }],
        "benchmark_metrics": [
            {"metric": "ARI", "agent_method": "graphst", "selection_basis": "blind_pas",
             "oracle_best_method": "graphst", "agent_value": 0.63},
        ],
    }
    md = _validation_md("spatial_domain_detection", r)
    assert "blind_pas" in md
    assert "graphst" in md and "stagate" in md          # all candidates shown
    assert "PAS" in md or "spatial" in md.lower()        # the blind criterion explained
    assert "matches" in md.lower() or "agree" in md.lower()  # oracle audit (blind == GT-best here)


def test_fig_caption_is_descriptive():
    from spatial_explorer.agent_runtime.core8_figures import _fig_caption
    assert _fig_caption("qc_spatial_doublet_score.png", "quality_control", 1).startswith("Doublet score")
    assert _fig_caption("spatial_overview_graphst_domains.png", "spatial_domain_detection", 2) == "Spatial domain map (graphst)"
    assert _fig_caption("sdd_metric_bars.png", "spatial_domain_detection", 1).startswith("Domain accuracy")
    assert "figure" in _fig_caption("unknown_thing.png", "x", 3).lower()   # fallback
