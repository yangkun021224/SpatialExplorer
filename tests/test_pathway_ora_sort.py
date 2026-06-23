"""TDD — OPT-8②: ORA results must be sorted by significance before head()/top_ora.

Bug (Run-1): ``gp.enrichr(...).results`` is in input/alphabetical order; the code did
``ora.head(10)`` with NO sort, so ``top_ora_pathways`` / ``top20_overlap`` listed the
alphabetically-first terms and DROPPED the single most-significant hit (e.g.
HALLMARK_OXIDATIVE_PHOSPHORYLATION, adjP=1.12e-18) — which the interpreter then never
named. Fix: sort by adjusted p-value ascending so head() surfaces the real top hits.
"""
import pandas as pd

from spatial_explorer.core5.pathway_adapters import _sort_by_significance


def test_sort_puts_most_significant_first():
    # alphabetical-ish input order; OXPHOS is the #1 hit but is NOT first
    df = pd.DataFrame(
        {
            "Term": ["ADIPOGENESIS", "BILE_ACID", "OXIDATIVE_PHOSPHORYLATION", "ZZZ_LAST"],
            "Adjusted P-value": [0.04, 0.5, 1.12e-18, 0.9],
        }
    )
    out = _sort_by_significance(df, ["Adjusted P-value", "adjusted_p_value", "padj", "FDR"])
    assert out.iloc[0]["Term"] == "OXIDATIVE_PHOSPHORYLATION"
    # head(2) now includes the real top hit (it didn't under alphabetical order)
    assert "OXIDATIVE_PHOSPHORYLATION" in set(out.head(2)["Term"])


def test_sort_is_stable_and_lossless():
    df = pd.DataFrame(
        {"Term": ["A", "B", "C"], "Adjusted P-value": [0.2, 0.2, 0.1]}
    )
    out = _sort_by_significance(df, ["Adjusted P-value"])
    assert out.iloc[0]["Term"] == "C"          # smallest adjP first
    assert list(out["Term"][1:]) == ["A", "B"]  # ties keep original order (stable)
    assert len(out) == 3                         # no rows lost


def test_sort_no_pvalue_column_returns_unchanged():
    df = pd.DataFrame({"Term": ["X", "Y"]})
    out = _sort_by_significance(df, ["Adjusted P-value", "padj"])
    assert list(out["Term"]) == ["X", "Y"]
