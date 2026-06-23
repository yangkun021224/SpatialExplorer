"""TDD — R2-C + R2-E: the VLM prompt must forbid image2 from fabricating precise numbers
and anatomy/cell-types beyond the data.

Run-2 (code+image verified):
- R2-C: the pathway panel printed "-log10(FDR q-value)" bars 6.21/4.38/3.27 that match NEITHER
  the prerank FDR nor the ORA adjP — image2 invented precise statistics (the findings carry only
  pathway NAMES, no values). The honesty clause forbade inventing names/arrows but said nothing
  about numbers.
- R2-E: the seqfish+ composition panel drew a whole mouse-brain atlas + 16 cell types for a
  71-spot cortex sample with 6 deconvolved types — image2 fabricated anatomy and cell-type extent
  beyond the data.

Fix: extend _NO_FABRICATION_CLAUSE (applied to BOTH overview + focused prompts) to forbid precise
numeric values / statistics / numbered axes (qualitative magnitude only) and anatomy/tissue extent
beyond the sampled data.
"""
from spatial_explorer.agent_runtime.core8_visualization import (
    DEFAULT_VIEWS,
    build_overview_prompt,
    build_focused_prompt,
    _NO_FABRICATION_CLAUSE,
)

_VIEWS = {v.key: v for v in DEFAULT_VIEWS}
_FINDINGS = {"n_domains": 7, "genes": [f"GENE{i}" for i in range(12)],
             "comm": ["D1-D2"], "pathways": ["HALLMARK_X"]}
_REPORT = {"dataset_name": "demo", "platform_guess": "visium",
           "functions": [{"function": "spatial_domain_detection"},
                         {"function": "spatial_variable_genes"}]}


def test_clause_forbids_fabricated_numeric_values():
    c = _NO_FABRICATION_CLAUSE.lower()
    assert "numeric" in c
    assert "p-value" in c or "fdr" in c or "statistic" in c  # the precise stats image2 invented


def test_clause_forbids_anatomy_beyond_data():
    c = _NO_FABRICATION_CLAUSE.lower()
    assert "beyond" in c
    assert "anatom" in c or "region" in c or "extent" in c


def test_both_prompts_carry_the_strengthened_clause():
    ov = build_overview_prompt(_REPORT, _FINDINGS)
    fc = build_focused_prompt(_REPORT, _FINDINGS, _VIEWS["pathway"])
    for p in (ov, fc):
        assert "numeric" in p.lower()
        assert "beyond" in p.lower()
