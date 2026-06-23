"""TDD — R2-B: the VLM pathway findings must use the ORA-significant set (sorted by adjusted
P-value), not prerank head order.

Run-2 (dlpfc): the VLM pathway panel showed prerank top-3 (COMPLEMENT/ESTROGEN/UV_RESPONSE_UP,
only 1 significant) instead of the ORA-significant set led by OXIDATIVE_PHOSPHORYLATION
(adjP=1.43e-12). Root: _gather_findings did `src = pr or ora` (prefers prerank) + `Term.head(4)`
(no significance sort). The deterministic matplotlib figure already shows ORA correctly; only the
VLM findings source lagged. Fix: prefer ORA sorted by Adjusted P-value (most significant first).
"""
from pathlib import Path

from spatial_explorer.agent_runtime.core8_visualization import _gather_findings


def _write(p: Path, text: str):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def test_pathway_findings_prefer_ora_significant_sorted(tmp_path: Path):
    csv = tmp_path / "csv"
    # ORA listed in ALPHABETICAL order (OXPHOS is NOT first in the file) -> fix must SORT by adjP
    _write(csv / "pathway_adapter_bridge" / "pathway_ora_result.v1.csv",
           "Term,Adjusted P-value\n"
           "HALLMARK_ADIPOGENESIS,4.7e-05\n"
           "HALLMARK_GLYCOLYSIS,3.3e-03\n"
           "HALLMARK_OXIDATIVE_PHOSPHORYLATION,1.43e-12\n"
           "HALLMARK_KRAS_SIGNALING_UP,3.3e-03\n")
    _write(csv / "pathway_adapter_bridge" / "pathway_prerank_result.v1.csv",
           "Term,FDR q-val\nHALLMARK_COMPLEMENT,0.0036\nHALLMARK_ESTROGEN_RESPONSE_LATE,0.26\n")
    f = _gather_findings({}, tmp_path)
    # the true #1 ORA hit must lead, not the prerank head (COMPLEMENT)
    assert f["pathways"], "no pathways extracted"
    assert "OXIDATIVE_PHOSPHORYLATION" in f["pathways"][0]
    assert not any("COMPLEMENT" in p for p in f["pathways"])  # prerank-only term not used


def test_pathway_falls_back_to_prerank_when_no_ora(tmp_path: Path):
    csv = tmp_path / "csv"
    _write(csv / "pathway_adapter_bridge" / "pathway_prerank_result.v1.csv",
           "Term,FDR q-val\nHALLMARK_COMPLEMENT,0.0036\n")
    f = _gather_findings({}, tmp_path)
    assert any("COMPLEMENT" in p for p in f["pathways"])  # falls back to prerank
