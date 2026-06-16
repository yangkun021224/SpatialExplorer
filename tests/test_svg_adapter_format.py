"""Regression: SVG adapter table formatting must be robust to a named index.

Spanve's result_df index is named (gene ids), so reset_index() yields that
name, not 'index' — the old rename({'index': ...}) silently no-op'd and the
next access KeyError'd on 'feature_name'. (Phase 8.5)
"""
from __future__ import annotations

import pandas as pd

from spatial_explorer.core5.svg_adapters import _format_spanve_table


def test_format_spanve_table_handles_named_index():
    # result_df with a NAMED index (as Spanve produces) and an 'ent' score col
    result_df = pd.DataFrame(
        {"ent": [0.9, 0.1, 0.5]},
        index=pd.Index(["GeneA", "GeneB", "GeneC"], name="gene_id"),
    )
    var = pd.DataFrame(index=["GeneA", "GeneB", "GeneC"])
    table = _format_spanve_table(result_df, var)
    assert "feature_name" in table.columns
    assert set(table["feature_name"]) == {"GeneA", "GeneB", "GeneC"}
    # sorted by score descending (GeneA=0.9 first)
    assert table.iloc[0]["feature_name"] == "GeneA"


def test_format_spanve_table_handles_unnamed_index():
    result_df = pd.DataFrame({"ent": [0.2, 0.8]}, index=["G1", "G2"])
    var = pd.DataFrame(index=["G1", "G2"])
    table = _format_spanve_table(result_df, var)
    assert "feature_name" in table.columns
    assert table.iloc[0]["feature_name"] == "G2"  # 0.8 > 0.2
