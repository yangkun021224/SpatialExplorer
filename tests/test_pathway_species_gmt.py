"""TDD — OPT-20-B: mouse data must enrich against the mouse Hallmark GMT, not human + uppercase.

Run-2 (mosta/starmap/hypo): mouse pathway enrichment used human h.all.v7.0 + uppercase symbol
normalization (a lossy cross-species hack; OPT-20-A surfaced the caveat). Now that the native
mouse Hallmark (mh.all.v2024.1.Mm) is bundled, select the GMT by which one the ranking's gene
symbols actually overlap — mouse-style symbols (Tgfb1) hit mh.all natively; human (TGFB1) hit
h.all. Overlap-based, no hard-coded species flag.
"""
from pathlib import Path

import pandas as pd

from spatial_explorer.core5.pathway_adapters import (
    DEFAULT_GMT,
    MOUSE_HALLMARK_GMT,
    _select_pathway_gmt,
)


def _genes_from_gmt(p: Path, n: int = 10) -> list[str]:
    genes: list[str] = []
    for line in Path(p).read_text(encoding="utf-8").splitlines():
        parts = line.rstrip("\n").split("\t")[2:]
        genes.extend(g for g in parts if g)
        if len(genes) >= n:
            break
    return genes[:n]


def test_selects_mouse_gmt_for_mouse_style_ranking():
    mouse_genes = _genes_from_gmt(MOUSE_HALLMARK_GMT)  # native mouse symbols (Title-case)
    ranking = pd.DataFrame({"gene": mouse_genes, "score": list(range(len(mouse_genes), 0, -1))})
    assert _select_pathway_gmt(ranking, DEFAULT_GMT, MOUSE_HALLMARK_GMT) == MOUSE_HALLMARK_GMT


def test_selects_human_gmt_for_human_ranking():
    human_genes = _genes_from_gmt(DEFAULT_GMT)  # human UPPER symbols
    ranking = pd.DataFrame({"gene": human_genes, "score": list(range(len(human_genes), 0, -1))})
    assert _select_pathway_gmt(ranking, DEFAULT_GMT, MOUSE_HALLMARK_GMT) == DEFAULT_GMT


def test_falls_back_to_human_when_no_clear_overlap():
    ranking = pd.DataFrame({"gene": ["ZZZ1", "ZZZ2", "ZZZ3"], "score": [3, 2, 1]})
    # neither overlaps -> keep the passed-in default (human), don't crash
    assert _select_pathway_gmt(ranking, DEFAULT_GMT, MOUSE_HALLMARK_GMT) == DEFAULT_GMT
