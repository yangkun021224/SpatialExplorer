"""Regression: adapter evidence tokens must be recognized (Phase 3.1).

Each Core8 function prints a base token (X_EVIDENCE) from its template and an
adapter token (X_ADAPTER_EVIDENCE) when a real core5 adapter runs. The
direct-step summary must accept the adapter token, else a successful real-tool
run (SPARK-X, gseapy, spacci, ...) is falsely flagged "evidence not found" and
its confidence is downgraded — and the SVG-consistency check must not demand
SVG evidence from downstream *consumer* steps (pathway/CCI/...).
"""

from __future__ import annotations

from types import SimpleNamespace

from spatial_explorer.agents.orchestrator import Orchestrator


def _summary(category: str, findings: str) -> str:
    step = SimpleNamespace(skill_category=category, selected_tools=[])
    return Orchestrator._local_direct_step_summary(step, findings)


def test_adapter_tokens_recognized_as_present():
    cases = {
        "spatial_variable_genes": "SVG_ADAPTER_EVIDENCE: tool=sparkx n_genes=500",
        "pathway_enrichment": "PATHWAY_ADAPTER_EVIDENCE: tool=gseapy ora=31",
        "cell_communication": "CCI_ADAPTER_EVIDENCE: tool=spacci pairs=12",
        "cell_type_annotation": "CELLTYPE_ADAPTER_EVIDENCE: tool=stamapper acc=0.8",
        "quality_control": "QC_ADAPTER_EVIDENCE: tool=scrublet doublets=30",
    }
    for category, findings in cases.items():
        summary = _summary(category, findings)
        assert "present" in summary and "not found" not in summary, (
            f"{category}: adapter token not recognized -> {summary}"
        )


def test_base_tokens_still_recognized():
    summary = _summary("spatial_variable_genes", "SVG_EVIDENCE: Moran spatial_autocorr")
    assert "present" in summary and "not found" not in summary


def test_missing_evidence_still_flagged():
    summary = _summary("pathway_enrichment", "nothing useful here")
    assert "not found" in summary
