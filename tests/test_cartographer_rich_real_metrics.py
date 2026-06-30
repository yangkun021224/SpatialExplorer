"""User goal: the predicted-visualization panels must express the run's REAL reasoning/results
RICHLY and ACCURATELY. Audit showed only ~1/3 of the measured results reached the image. These
tests lock the enrichment: _gather_findings must surface the previously-unused REAL fields, and
the prompts must render them WITH honesty labels (proxy / smoke / confidence) — never fabricated.

Fixture mirrors the real dlpfc151673 run4 report (values traced to its CSVs)."""
import pytest

from spatial_explorer.agent_runtime.core8_visualization import (
    _gather_findings, _run_summary_text, build_overview_prompt, DEFAULT_VIEWS,
)


@pytest.fixture
def dlpfc_report():
    return {
        "dataset_name": "dlpfc151673_visium", "platform_guess": "visium",
        "overall_confidence": "low",
        "functions": [
            {"function": "quality_control", "confidence": "medium",
             "gating_status": "ready", "route": "scanpy_qc_plus_optional_doublet_detection",
             "metrics": {"scored": "3611", "n_total": "3611", "coverage": "1.00",
                         "doublet_rate": "0.006646358349487676", "n_predicted_doublets": "24",
                         "evidence_level": "bounded_bridge_smoke"}},
            {"function": "spatial_domain_detection", "confidence": "high",
             "gating_status": "ready", "route": "sdd_topn_agent_contract", "metrics": {}},
            {"function": "spatial_variable_genes", "confidence": "high",
             "gating_status": "ready", "route": "svg_topn_agent_contract",
             "metrics": {"n_genes": "21804"}},
            {"function": "pathway_enrichment", "confidence": "high", "gating_status": "ready",
             "route": "pathway_from_svg_gene_ranking",
             "metrics": {"prerank": "13", "ora": "39", "prerank_sig": "1", "ora_sig": "11"}},
            {"function": "cell_communication", "confidence": "medium", "gating_status": "proxy",
             "route": "spatial_contact_proxy", "metrics": {"interactions": "50", "genes": "10000"}},
            {"function": "gene_regulatory_network", "confidence": "low", "gating_status": "ready",
             "route": "grn_expression_agent_contract", "metrics": {"n_edges": "200"}},
        ],
        "benchmark_metrics": [
            {"metric": "ARI", "agent_value": 0.6477}, {"metric": "NMI", "agent_value": 0.7404},
            {"metric": "downstream_clustering_ARI", "agent_value": 0.4886},
            {"metric": "pathway_f1", "agent_value": 0.4},
        ],
    }


# ── findings now surface the previously-unused REAL fields ───────────────────
def test_findings_surface_qc_metrics(dlpfc_report):
    f = _gather_findings(dlpfc_report, None)
    assert f.get("n_spots") in (3611, "3611")
    assert f.get("doublet_rate") == pytest.approx(0.66, abs=0.05)   # 0.6646% rounded to %
    assert int(f.get("n_doublets")) == 24


def test_findings_surface_grn_and_cci_counts(dlpfc_report):
    f = _gather_findings(dlpfc_report, None)
    assert int(f.get("n_grn_edges")) == 200
    assert int(f.get("n_cci")) == 50
    assert "proxy" in str(f.get("cci_route", "")).lower()           # honesty: spatial-contact proxy


def test_findings_surface_pathway_significance_and_svg_count(dlpfc_report):
    f = _gather_findings(dlpfc_report, None)
    assert int(f.get("n_pathways_sig")) == 11
    assert int(f.get("n_pathways_tested")) == 39
    assert int(f.get("n_genes_total")) == 21804


def test_findings_surface_confidence_and_extra_scores(dlpfc_report):
    f = _gather_findings(dlpfc_report, None)
    assert f.get("overall_confidence") == "low"
    assert f.get("confidence", {}).get("gene_regulatory_network") == "low"
    assert f.get("sdd_nmi") == pytest.approx(0.7404, abs=1e-3)
    assert f.get("downstream_ari") == pytest.approx(0.4886, abs=1e-3)


# ── the measured-summary text is rich AND carries honesty labels ─────────────
def test_run_summary_text_is_rich_and_honest(dlpfc_report):
    f = _gather_findings(dlpfc_report, None)
    s = _run_summary_text(f).lower()
    assert "3611" in s and "7" in s                    # spots + domains
    assert "0.6477" in s or "0.648" in s               # ARI
    assert "0.7404" in s or "0.74" in s                # NMI
    assert "11" in s and "39" in s                     # pathway significance
    assert "200" in s                                  # GRN edges
    assert "50" in s                                   # CCI contacts
    assert "proxy" in s                                # CCI/GRN proxy honesty label
    assert "confidence" in s and "low" in s            # overall confidence stated


def test_overview_prompt_embeds_the_run_summary(dlpfc_report):
    f = _gather_findings(dlpfc_report, None)
    p = build_overview_prompt(dlpfc_report, f, tissue="human DLPFC cortex")
    assert "3611" in p and "200" in p and "11" in p    # real numbers reach the prompt
    assert "proxy" in p.lower()                         # honesty labels reach the prompt


# ── GRN now has a panel (it ran but had none) ───────────────────────────────
def test_grn_view_exists_and_is_conditional_on_real_edges(dlpfc_report):
    grn = next((v for v in DEFAULT_VIEWS if v.key == "grn"), None)
    assert grn is not None, "GRN ran (200 edges) but had NO panel"
    assert grn.function == "gene_regulatory_network"
    f = _gather_findings(dlpfc_report, None)
    assert grn.condition(f) is True                     # draws when edges exist
    assert grn.condition({"n_grn_edges": 0}) is False   # suppressed when none
    txt = grn.focus(f, 7).lower()
    assert "200" in txt and "proxy" in txt              # real count + co-expression-proxy label


@pytest.fixture
def retina_report():
    # mirrors celltype_merfish_retina run4 (cell-type dataset: cell_type + deconv are primary)
    return {
        "dataset_name": "celltype_merfish_retina", "platform_guess": "merfish",
        "overall_confidence": "low",
        "functions": [
            {"function": "cell_type_annotation", "confidence": "high", "gating_status": "ready",
             "metrics": {"output_col": "celltype_stamapper_labels", "predicted": "10842"}},
            {"function": "deconvolution", "confidence": "high", "gating_status": "ready",
             "metrics": {"mode": "giotto_dwls_direct", "spots": "10842", "reference_items": "12"}},
            {"function": "gene_regulatory_network", "confidence": "high", "gating_status": "ready",
             "metrics": {"edges": "11310", "tfs": "50"}},     # NOTE: key is 'edges', not 'n_edges'
        ],
        "benchmark_metrics": [{"metric": "Accuracy", "agent_value": 0.8721}],
    }


def test_findings_surface_celltype_and_deconv(retina_report):
    f = _gather_findings(retina_report, None)
    assert int(f.get("n_celltyped")) == 10842
    assert f.get("celltype_accuracy") == pytest.approx(0.8721, abs=1e-3)
    assert "stamapper" in str(f.get("celltype_method", "")).lower()
    assert int(f.get("n_deconv_refs")) == 12
    assert "dwls" in str(f.get("deconv_method", "")).lower()


def test_findings_grn_edges_key_variant(retina_report):
    f = _gather_findings(retina_report, None)
    assert int(f.get("n_grn_edges")) == 11310          # read from 'edges' key
    assert int(f.get("n_grn_tfs")) == 50


def test_summary_includes_celltype_and_deconv(retina_report):
    s = _run_summary_text(_gather_findings(retina_report, None)).lower()
    assert "10842" in s and "cell" in s                # cell-typing surfaced
    assert "0.8721" in s                                # accuracy surfaced
    assert "12" in s and ("deconv" in s or "reference" in s)   # deconvolution surfaced
    assert "11310" in s                                 # GRN edges (edges key)


def test_analysis_card_renders_blind_selection_and_real_data(tmp_path):
    # the deterministic reasoning card must surface the BLIND tool selection (innovation) + the real
    # GRN regulators (reliable here, unlike the typo-prone graph) + render to a valid PNG.
    from PIL import Image

    from spatial_explorer.agent_runtime.core8_visualization import (
        _analysis_card_blocks, _render_analysis_card)
    report = {
        "dataset_name": "her2st_f1", "platform_guess": "visium", "overall_confidence": "medium",
        "functions": [
            {"function": "spatial_domain_detection", "tool_used": "graphst",
             "tool_candidates": ["graphst", "banksy", "stagate", "spagcn"], "confidence": "high", "metrics": {}},
            {"function": "gene_regulatory_network", "tool_used": "arboreto_grnboost2",
             "tool_candidates": ["arboreto_grnboost2", "pyscenic", "genie3", "celloracle"],
             "confidence": "high", "metrics": {"edges": "3289", "tfs": "11"}},
        ],
        "benchmark_metrics": [{"metric": "ARI", "agent_value": 0.1793}],
    }
    f = _gather_findings(report, None)
    f["grn_top_edges"] = ["HOXB2→XBP1", "NR2F6→A2M"]
    flat = " | ".join(t for _, t in _analysis_card_blocks(report, f)).lower()
    assert "graphst" in flat and "banksy" in flat and "stagate" in flat   # blind selection shown
    assert "without ground truth" in flat                                 # the innovation framing
    assert "hoxb2→xbp1" in flat                                           # real GRN regulators (text)
    out = tmp_path / "card.png"
    assert _render_analysis_card(report, f, out) is True
    import os
    exp_w = int(os.getenv("SE_IMAGE_SIZE", "2048x2048").split("x")[0])     # card width follows the render size
    assert Image.open(out).size[0] == exp_w and exp_w >= 2048              # native ≥2K card, matches gpt-image panels


def test_grn_panel_is_abstract_no_gene_labels(retina_report, tmp_path):
    # accuracy fix: gpt-image-2 typo'd uncommon gene symbols (Crabp2->Grabp2). The GRN graph must be
    # ABSTRACT (no gene names drawn); the real edges stay in findings for the reliable text channels.
    sub = tmp_path / "csv" / "grn_adapter_bridge" / "arboreto_grnboost2"
    sub.mkdir(parents=True)
    sub.joinpath("grn_edges.v1.csv").write_text(
        "regulator,target,importance\nHnrnpa0,Sirt6,7.9\nSox11,Crabp2,7.5\n")
    f = _gather_findings(retina_report, tmp_path)
    grn = next(v for v in DEFAULT_VIEWS if v.key == "grn")
    focus, ov = grn.focus(f, 6), grn.overview_element(f)
    for name in ("Hnrnpa0", "Sirt6", "Crabp2", "Sox11"):     # NO gene names on the graph
        assert name not in focus and name not in ov
    assert "unlabelled" in focus.lower() and "no gene" in focus.lower()
    assert f.get("grn_top_edges")                            # but still available for text/manifest


def test_grn_reads_arboreto_directional_edges(retina_report, tmp_path):
    # high-conf GRN writes grn_adapter_bridge/<algo>/grn_edges.v1.csv (regulator,target,importance)
    sub = tmp_path / "csv" / "grn_adapter_bridge" / "arboreto_grnboost2"
    sub.mkdir(parents=True)
    sub.joinpath("grn_edges.v1.csv").write_text(
        "regulator,target,importance\n"
        "HOXB2,XBP1,7.93\nNR2F6,A2M,7.86\nSREBF1,TMEM54,7.57\n")
    f = _gather_findings(retina_report, tmp_path)
    edges = f.get("grn_top_edges") or []
    assert edges and edges[0] == "HOXB2→XBP1"          # REAL regulator, directional (GRNBoost2)
    assert any("HOXB2" in e for e in edges)


def test_findings_surface_real_celltype_names(retina_report, tmp_path):
    sub = tmp_path / "csv" / "cell_type_adapter_bridge" / "stamapper"
    sub.mkdir(parents=True)
    sub.joinpath("stamapper_predictions.csv").write_text(
        "spot,predicted_celltype\n" + "\n".join(
            f"s{i},{ct}" for i, ct in enumerate(
                ["retinal rod cell"] * 5 + ["retinal cone cell"] * 3 + ["amacrine cell"] * 2)))
    f = _gather_findings(retina_report, tmp_path)
    cts = f.get("celltypes") or []
    assert "retinal rod cell" in cts                    # REAL type names, not invented / generic
    assert cts[0] == "retinal rod cell"                 # ordered by abundance


def test_no_fabrication_clause_forbids_inventing_gene_names():
    from spatial_explorer.agent_runtime.core8_visualization import _NO_FABRICATION_CLAUSE
    c = _NO_FABRICATION_CLAUSE.lower()
    assert "invent" in c and ("gene" in c or "tf" in c or "name" in c)


def test_findings_extract_real_grn_edges_undirected(dlpfc_report, tmp_path):
    # the real CSV uses gene_a/gene_b/abs_correlation; edges are UNDIRECTED co-expression
    csv = tmp_path / "csv"
    csv.mkdir()
    csv.joinpath("grn_coexpression_proxy_edges.csv").write_text(
        "gene_a,gene_b,abs_correlation,correlation,method\n"
        "MT-CO3,MT-CO2,0.961,0.961,coexpression_proxy_fallback\n"
        "MT-CO3,MT-CO1,0.961,0.961,coexpression_proxy_fallback\n"
        "SNAP25,NRGN,0.80,0.80,coexpression_proxy_fallback\n")
    f = _gather_findings(dlpfc_report, tmp_path)
    edges = f.get("grn_top_edges") or []
    assert edges and edges[0] == "MT-CO3↔MT-CO2"        # sorted by abs_correlation, UNDIRECTED ↔
    assert all("→" not in e for e in edges)             # never a causal arrow for co-expression
