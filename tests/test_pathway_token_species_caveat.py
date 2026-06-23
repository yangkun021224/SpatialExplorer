"""TDD — OPT-20 Part A: the pathway evidence token must surface the cross-species symbol
transform caveat so the report keeps it.

Run-2 (mosta/starmap/hypo, all mouse): mouse data was enriched against the HUMAN Hallmark GMT
(h.all.v7.0.symbols.gmt) via uppercase symbol normalization. pathway_adapters records this in the
result payload (gene_symbol_transform='uppercase' + a "bounded cross-species normalization, not
ortholog validation" warning), but PATHWAY_ADAPTER_EVIDENCE never printed gene_symbol_transform,
so the interpreter dropped the caveat (0 mentions in the report — e.g. starmap claimed KRAS-tumor
pathways for brain tissue with no species disclaimer). Fix: add gene_symbol_transform to the token.
(Part B — a real mouse Hallmark GMT — needs an MSigDB download and is flagged separately.)
"""
from spatial_explorer.agents.analyst_agent import AnalystAgent


def test_pathway_token_includes_gene_symbol_transform():
    code = AnalystAgent._direct_pathway_template("graphst_domains", ["gseapy_prerank_plus_ora"])
    # the PATHWAY_ADAPTER_EVIDENCE line must surface the transform so the interpreter reports it
    assert "PATHWAY_ADAPTER_EVIDENCE" in code
    assert "gene_symbol_transform" in code
    compile(code, "<pathway_template>", "exec")  # generated code stays valid
