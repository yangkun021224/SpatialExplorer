"""TDD — OPT-9: QC evidence token must surface the real doublet COUNT + max score.

Bug (Run-1): the QC_ADAPTER_EVIDENCE token printed only ``doublet_rate``, so the
interpreter (which reads the token) reported "all displayed False / max ~0.46" and
missed the real N True doublets (e.g. 24, max 0.835) that live in
``metrics.n_predicted_doublets`` / ``metrics.max_doublet_score``. Combined with the
fix#1a truncation fix, surfacing these in the token lets the interpreter report them.
"""
from spatial_explorer.agents.analyst_agent import AnalystAgent


def test_qc_evidence_token_surfaces_doublet_count_and_max():
    code = AnalystAgent._direct_qc_template()
    assert "QC_ADAPTER_EVIDENCE" in code
    assert "n_predicted_doublets" in code, "evidence token omits the true doublet count (OPT-9)"
    assert "max_doublet_score" in code, "evidence token omits the max doublet score (OPT-9)"
