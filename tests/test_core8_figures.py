"""Unit tests for Core8 figure-factory pure logic (notebook assembly + classification).

Deterministic: no matplotlib / kernel / dataset. These guard the per-step notebook
interleave helpers (function mapping, code folding, interpretation cleaning, chaining
notes, validation rendering) that were rewritten in Phase 10/11 with no test coverage.
"""

from __future__ import annotations

from spatial_explorer.agent_runtime.core8_figures import (
    _agent_produced_label_cols,
    _chaining_note,
    _clean_interp,
    _fn_from_step_title,
    _fold_long_code_cells,
    _format_vlm_md,
    _function_of,
    _md_cell,
    _report_fn,
    _sdd_bio_interp,
    _validation_md,
)


# ── classification / mapping ─────────────────────────────────────────

def test_function_of_maps_figure_tokens():
    assert _function_of("step02_spatial_domain_detection") == "spatial_domain_detection"
    assert _function_of("qc_violin.png") == "quality_control"
    assert _function_of("svg_moran_grid.png") == "spatial_variable_genes"
    assert _function_of("cci_heatmap.png") == "cell_communication"
    assert _function_of("nothing_matching_here") is None


def test_fn_from_step_title_uses_human_titles():
    assert _fn_from_step_title("## Step 2: Spatial Domain Detection") == "spatial_domain_detection"
    assert _fn_from_step_title("## Step 5: Cell Communication (proxy)") == "cell_communication"
    assert _fn_from_step_title("## Summary") is None


def test_agent_produced_label_cols_excludes_ground_truth():
    cols = ["banksy_domains", "celltype_stamapper_labels", "ground_truth",
            "original_domain", "region", "x", "y", "total_counts"]
    got = _agent_produced_label_cols(cols)
    assert "banksy_domains" in got
    assert "celltype_stamapper_labels" in got
    # GT / native / non-result columns are never plotted as agent output
    assert "ground_truth" not in got
    assert "original_domain" not in got
    assert "region" not in got
    assert "total_counts" not in got


# ── notebook code folding ────────────────────────────────────────────

def test_fold_long_code_cells_collapses_only_long_cells():
    short: dict = {"cell_type": "code", "source": "a = 1\nb = 2\n"}
    long: dict = {"cell_type": "code", "source": "\n".join(f"x{i} = {i}" for i in range(20))}
    md: dict = {"cell_type": "markdown", "source": "# heading"}
    nb = {"cells": [short, long, md]}
    folded = _fold_long_code_cells(nb)
    assert folded == 1
    assert long["metadata"]["jupyter"]["source_hidden"] is True
    assert long["metadata"]["collapsed"] is True
    assert "metadata" not in short or not short.get("metadata", {}).get("jupyter")


def test_fold_handles_list_source():
    long = {"cell_type": "code", "source": [f"line{i}\n" for i in range(15)]}
    nb = {"cells": [long]}
    assert _fold_long_code_cells(nb) == 1


# ── interpretation cleaning ──────────────────────────────────────────

def test_clean_interp_strips_provenance_boilerplate():
    raw = ("### Interpretation\n\nlocal direct template summary: blah blah provenance\n"
           "## Real Heading\n\nThe actual biological reading.")
    out = _clean_interp(raw)
    assert out.startswith("### Interpretation")
    assert "local direct template summary" not in out
    assert "Real Heading" in out


def test_clean_interp_keeps_genuine_interpretation():
    raw = "### Interpretation\n\nGenes show clear spatial gradients across cortical layers."
    out = _clean_interp(raw)
    assert "spatial gradients" in out
    assert out.startswith("### Interpretation")


# ── chaining note (regression: groupby must reflect the SDD tool that ran) ──

def _report_with_cci(groupby=None, sdd_tool="banksy"):
    funcs = [{"function": "spatial_domain_detection", "tool_used": sdd_tool}]
    cci: dict = {"function": "cell_communication"}
    if groupby is not None:
        cci["metrics"] = {"groupby": groupby}
    funcs.append(cci)
    return {"functions": funcs}


def test_chaining_note_cci_uses_real_groupby_not_hardcoded():
    # regression: MERFISH ran banksy -> groupby = banksy_domains, NOT graphst_domains
    note = _chaining_note("cell_communication", _report_with_cci(groupby="banksy_domains"))
    assert "banksy_domains" in note
    assert "graphst" not in note
    assert "spatial domains" in note


def test_chaining_note_cci_falls_back_to_sdd_tool():
    # no explicit groupby metric -> derive {tool}_domains from the SDD tool that ran
    note = _chaining_note("cell_communication", _report_with_cci(groupby=None, sdd_tool="stagate"))
    assert "stagate_domains" in note


def test_chaining_note_cci_celltype_grouping():
    # when CCI groups by annotated cell types, the note must say so (not "domains")
    note = _chaining_note("cell_communication",
                          _report_with_cci(groupby="celltype_stamapper_labels"))
    assert "celltype_stamapper_labels" in note
    assert "cell type" in note.lower()


def test_chaining_note_pathway_references_svg_route():
    note = _chaining_note("pathway_enrichment", {})
    assert "pathway_from_svg_gene_ranking" in note
    assert _chaining_note("quality_control", {}) is None


# ── validation rendering from real report signals ────────────────────

def _sdd_report():
    return {
        "functions": [{
            "function": "spatial_domain_detection",
            "gating_status": "ready", "route": "direct", "confidence": "high",
            "confidence_reasons": ["validated", "tool ran"],
            "tool_used": "banksy",
            "metrics": {"n_domains": "8"},
            "artifacts": ["/mnt/f/.../adata_sdd.h5ad"],
        }],
        "benchmark_metrics": [
            {"metric": "ARI", "agent_value": 0.377},
            {"metric": "NMI", "agent_value": 0.4985},
        ],
    }


def test_validation_md_surfaces_real_signals_and_accuracy():
    md = _validation_md("spatial_domain_detection", _sdd_report())
    assert "ready" in md
    assert "high" in md
    assert "n_domains=8" in md
    assert "adata_sdd.h5ad" in md
    # ARI 0.377 > 0.3 and NMI 0.4985 > 0.4 -> PASS
    assert "ARI=0.377" in md and "NMI=0.4985" in md
    assert "PASS" in md


def test_validation_md_below_baseline_reads_below():
    rep = _sdd_report()
    rep["benchmark_metrics"] = [{"metric": "ARI", "agent_value": 0.12},
                                {"metric": "NMI", "agent_value": 0.2}]
    md = _validation_md("spatial_domain_detection", rep)
    assert "below" in md


def test_validation_md_missing_function_is_graceful():
    md = _validation_md("deconvolution", {"functions": []})
    assert "Validation" in md


def test_sdd_bio_interp_names_actual_tool_and_metrics():
    txt = _sdd_bio_interp(_sdd_report())
    assert "banksy" in txt
    assert "ARI=0.377" in txt
    assert "NMI=0.4985" in txt


def test_report_fn_lookup():
    rep = _sdd_report()
    assert _report_fn(rep, "spatial_domain_detection")["tool_used"] == "banksy"
    assert _report_fn(rep, "nonexistent") == {}


# ── VLM evidence rendering ───────────────────────────────────────────

class _FakeEvidence:
    def __init__(self, summary="", observations=None, cc="", note="", conf=None, empty=False):
        self.summary = summary
        self.observations = observations or []
        self.consistency_check = cc
        self.consistency_note = note
        self.confidence = conf
        self._empty = empty

    def is_empty(self):
        return self._empty


def test_format_vlm_md_renders_full_evidence():
    ev = _FakeEvidence(summary="Domains are spatially contiguous.",
                       observations=["8 distinct regions", "clear boundaries"],
                       cc="consistent", note="matches ARI", conf=0.82)
    md = _format_vlm_md(ev)
    assert "Visual Evidence (VLM)" in md
    assert "spatially contiguous" in md
    assert "8 distinct regions" in md
    assert "consistent" in md
    assert "0.82" in md


def test_format_vlm_md_none_for_empty():
    assert _format_vlm_md(None) is None
    assert _format_vlm_md(_FakeEvidence(empty=True)) is None


def test_md_cell_shape():
    c = _md_cell("hello")
    assert c["cell_type"] == "markdown"
    assert c["source"] == "hello"


def test_svg_spatial_grid_returns_the_figure_it_draws(tmp_path):
    """The success path used to fall off the end and return None: the grid was saved
    but the run reported 'svg=0' figures."""
    import anndata as ad
    import numpy as np
    import pandas as pd

    from pathlib import Path

    from spatial_explorer.agent_runtime.core8_figures import generate_svg_spatial_grid

    rng = np.random.default_rng(0)
    genes = [f"G{i}" for i in range(6)]
    adata = ad.AnnData(X=rng.random((50, 6)).astype("float32"), var=pd.DataFrame(index=genes))
    adata.obsm["spatial"] = rng.random((50, 2)) * 100
    cache = tmp_path / "adata_cache.h5ad"
    adata.write_h5ad(cache)
    (tmp_path / "csv").mkdir()
    pd.DataFrame({"gene": genes, "score": np.arange(6, 0, -1)}).to_csv(
        tmp_path / "csv" / "spatial_variable_genes.csv", index=False)

    paths = generate_svg_spatial_grid(cache, tmp_path, top_n=4)

    assert isinstance(paths, list) and len(paths) == 1
    assert Path(paths[0]).exists()
