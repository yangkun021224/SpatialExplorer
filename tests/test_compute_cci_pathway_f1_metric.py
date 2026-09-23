"""TDD — wire CCI pathway-F1 (paper-aligned KEGG enrichment) into the benchmark_metrics pipeline.

`enrich_outputs_with_figures` assembles `benchmark_metrics` (ARI/NMI/SVG/cell_type) but never had a
CCI entry. `compute_cci_pathway_f1_metric` adds one the paper way (Benchmarking-CCI): KEGG-enrich the
SpaCCI interaction table's LR genes vs the tissue-specific silver standard (Table S3=MOSTA mouse,
S2=DLPFC human). Only datasets WITH a matching tissue silver standard get a metric — others return
([], []) rather than a fabricated number (the silver standard is tissue-specific, line 456 of paper).
"""
import json

import pandas as pd
import pytest

from spatial_explorer.agent_runtime.core8_figures import compute_cci_pathway_f1_metric


def _synth_kegg_gmt(path):
    path.write_text("\n".join([
        "Notch signaling pathway Homo sapiens hsa04330\t\tNOTCH1\tNOTCH2\tDLL1\tJAG1\tTGFB1\tTGFBR1",
        "Wnt signaling pathway Homo sapiens hsa04310\t\tWNT1\tWNT3A\tFZD1\tCTNNB1\tLRP6",
        "Cell cycle Homo sapiens hsa04110\t\tCDK1\tCDK2\tCCNB1\tCCNE1\tRB1",
    ]) + "\n", encoding="utf-8")


def _synth_truth_s3(truth_dir):
    truth = {"schema_version": "cell_communication_pathway_truth.v1", "sheet_name": "Table S3",
             "pathways": [
                 {"pathway_id": "mmu04330", "description": "Notch signaling", "is_positive": True},
                 {"pathway_id": "mmu04310", "description": "Wnt signaling", "is_positive": True},
                 {"pathway_id": "mmu04110", "description": "Cell cycle", "is_positive": False},
             ]}
    (truth_dir / "table_s3_pathway_truth.v1.json").write_text(json.dumps(truth), encoding="utf-8")


# Evaluated but not significant: keeps the enrichment background wider than the query, as a real
# SpaCCI run does (the paper's background is every LR gene the method tested).
_UNTESTED_PAD = [(f"Pad{i}l", f"Pad{i}r") for i in range(13)]


# In the database and in the data but filtered out before testing: part of what the method evaluated.
_CANDIDATE_PAD = [(f"Cand{i}l", f"Cand{i}r") for i in range(13)]


def _write_spacci_interactions(out_dir, ligands, receptors, *, not_significant=_UNTESTED_PAD, raw=True,
                               candidates=True, candidate_pad=_CANDIDATE_PAD):
    """What the SpaCCI adapter leaves behind: the capped common table, the raw tested table, the JSON,
    and the candidate set (its database restricted to the table's genes)."""
    d = out_dir / "csv" / "cell_communication_adapter_bridge" / "spacci"
    d.mkdir(parents=True, exist_ok=True)
    pairs = [(lig, rec, 0.001) for lig, rec in zip(ligands, receptors)]
    pairs += [(lig, rec, 0.5) for lig, rec in not_significant]
    pd.DataFrame({"ligand": [p[0] for p in pairs], "receptor": [p[1] for p in pairs],
                  "significant": [p[2] < 0.05 for p in pairs]}).to_csv(
        d / "spacci_global_result.v1.csv", index=False)
    if not raw:
        return d
    pd.DataFrame({
        "Cell_type_Ligand": "A", "Cell_type_Receptor": "B",
        "interaction_name": [f"{lig}-{rec}" for lig, rec, _ in pairs],
        "pathway_name": "Signaling", "strength": 0.01,
        "PValue": [p for _, _, p in pairs], "adjusted.PValue": [p for _, _, p in pairs],
    }).to_csv(d / "spacci_raw_pvalue_df.csv", index=False)
    (d / "cci_result.v1.json").write_text(json.dumps({"pvalue_threshold": 0.05, "generic_pvalue_exposed": True}),
                                          encoding="utf-8")
    if candidates:
        cand = [(lig, rec) for lig, rec, _ in pairs] + list(candidate_pad)
        pd.DataFrame({"interaction_name": [f"{lig}_{rec}" for lig, rec in cand],
                      "ligand": [lig for lig, _ in cand], "receptor": [rec for _, rec in cand]}).to_csv(
            d / "spacci_lr_candidates.csv", index=False)
    return d


def test_computes_pathway_f1_for_mosta_with_matching_truth(tmp_path):
    pytest.importorskip("gseapy")
    out_dir = tmp_path / "mosta_e105_cci"  # "mosta" -> Table S3 (mouse silver standard)
    # mouse Title-case LR genes; all four live in the Notch set -> Notch enriches (TP)
    _write_spacci_interactions(out_dir, ["Tgfb1", "Notch1"], ["Tgfbr1", "Dll1"])
    truth_dir = tmp_path / "truth"; truth_dir.mkdir(); _synth_truth_s3(truth_dir)
    gmt = tmp_path / "kegg.gmt"; _synth_kegg_gmt(gmt)

    figs, records = compute_cci_pathway_f1_metric(out_dir, truth_dir=truth_dir, kegg_gmt=gmt)

    assert len(records) == 1
    rec = records[0]
    assert rec["function"] == "cell_communication"
    assert rec["metric"] == "pathway_f1"
    assert "kegg_enrichment" in str(rec.get("scoring_method", "")) or "kegg" in str(rec).lower()
    assert 0.0 <= float(rec["agent_value"]) <= 1.0
    assert float(rec["agent_value"]) == pytest.approx(2 / 3, abs=1e-3)  # Notch TP, Wnt FN (rounded 4dp)
    # honesty gate: method paper-aligned, but config not asserted at figures stage -> not a claim
    assert rec.get("benchmark_claim_ready") is False


def test_no_metric_when_tissue_has_no_silver_standard(tmp_path):
    """Interaction table exists, but the tissue (retina) has no matching silver standard -> no number."""
    pytest.importorskip("gseapy")
    out_dir = tmp_path / "celltype_merfish_retina"
    _write_spacci_interactions(out_dir, ["Tgfb1"], ["Tgfbr1"])
    truth_dir = tmp_path / "truth"; truth_dir.mkdir(); _synth_truth_s3(truth_dir)
    gmt = tmp_path / "kegg.gmt"; _synth_kegg_gmt(gmt)

    figs, records = compute_cci_pathway_f1_metric(out_dir, truth_dir=truth_dir, kegg_gmt=gmt)
    assert records == []


def test_no_metric_when_no_interaction_table(tmp_path):
    out_dir = tmp_path / "mosta_e105_cci"
    (out_dir / "csv").mkdir(parents=True)
    truth_dir = tmp_path / "truth"; truth_dir.mkdir(); _synth_truth_s3(truth_dir)
    gmt = tmp_path / "kegg.gmt"; _synth_kegg_gmt(gmt)
    figs, records = compute_cci_pathway_f1_metric(out_dir, truth_dir=truth_dir, kegg_gmt=gmt)
    assert records == []


def test_never_raises_on_bad_inputs(tmp_path):
    out_dir = tmp_path / "mosta_e105_cci"
    _write_spacci_interactions(out_dir, ["Tgfb1"], ["Tgfbr1"])
    truth_dir = tmp_path / "truth"; truth_dir.mkdir(); _synth_truth_s3(truth_dir)
    # kegg_gmt points nowhere -> must degrade to ([], []), never raise
    figs, records = compute_cci_pathway_f1_metric(
        out_dir, truth_dir=truth_dir, kegg_gmt=tmp_path / "does_not_exist.gmt")
    assert figs == [] and records == []


def test_ipmn_sample_uses_its_grade_and_counts_unlisted_enriched_pathways(tmp_path):
    """Table S1 lists supported pathways only; an enriched pathway it does not list is a false positive."""
    pytest.importorskip("gseapy")
    out_dir = tmp_path / "ipmn_lg1_cci"
    # Notch1/Dll1 enrich Notch (listed, supported); Wnt1/Fzd1 enrich Wnt (not listed for this grade)
    _write_spacci_interactions(out_dir, ["Notch1", "Wnt1"], ["Dll1", "Fzd1"])
    truth_dir = tmp_path / "truth"; truth_dir.mkdir()
    truth = {"schema_version": "cell_communication_pathway_truth.v1", "sheet_name": "Table S1",
             "section": "IPMN Low Grade",
             "pathways": [{"pathway_id": "hsa04330", "description": "Notch signaling pathway",
                           "indicator": "YES", "is_positive": True}]}
    (truth_dir / "table_s1_ipmn_low_grade_pathway_truth.v1.json").write_text(json.dumps(truth), encoding="utf-8")
    gmt = tmp_path / "kegg.gmt"; _synth_kegg_gmt(gmt)

    figs, records = compute_cci_pathway_f1_metric(out_dir, truth_dir=truth_dir, kegg_gmt=gmt)

    assert len(records) == 1
    rec = records[0]
    assert rec["truth_table"] == "table_s1_ipmn_low_grade_pathway_truth.v1.json"
    assert (rec["tp"], rec["fp"], rec["fp_unlisted"], rec["fn"]) == (1, 1, 1, 0)
    assert rec["precision"] == pytest.approx(0.5)
    assert float(rec["agent_value"]) == pytest.approx(2 / 3, abs=1e-3)


def test_enrichment_background_is_the_methods_candidate_set(tmp_path):
    """Every candidate gene is significant -> query == background -> nothing can be enriched."""
    pytest.importorskip("gseapy")
    out_dir = tmp_path / "mosta_e105_cci"
    _write_spacci_interactions(out_dir, ["Tgfb1", "Notch1"], ["Tgfbr1", "Dll1"], not_significant=[], candidate_pad=[])
    truth_dir = tmp_path / "truth"; truth_dir.mkdir(); _synth_truth_s3(truth_dir)
    gmt = tmp_path / "kegg.gmt"; _synth_kegg_gmt(gmt)

    figs, records = compute_cci_pathway_f1_metric(out_dir, truth_dir=truth_dir, kegg_gmt=gmt)

    rec = records[0]
    assert rec["enrichment_background"] == "method_lr_candidates"
    assert rec["n_background_genes"] == 4
    assert rec["n_enriched_kegg_pathways"] == 0
    assert rec["tp"] == 0 and float(rec["agent_value"]) == 0.0


def test_non_significant_pairs_never_enter_the_enrichment_input(tmp_path):
    """The capped table pads with non-significant rows; those Wnt genes must not be enriched."""
    pytest.importorskip("gseapy")
    out_dir = tmp_path / "ipmn_lg1_cci"
    _write_spacci_interactions(out_dir, ["Notch1", "Jag1"], ["Dll1", "Notch2"],
                               not_significant=[("Wnt1", "Fzd1"), ("Wnt3a", "Lrp6"), ("Cdk1", "Cdk2")])
    truth_dir = tmp_path / "truth"; truth_dir.mkdir()
    truth = {"sheet_name": "Table S1", "pathways": [
        {"pathway_id": "hsa04330", "description": "Notch signaling pathway", "indicator": "YES", "is_positive": True}]}
    (truth_dir / "table_s1_ipmn_low_grade_pathway_truth.v1.json").write_text(json.dumps(truth), encoding="utf-8")
    gmt = tmp_path / "kegg.gmt"; _synth_kegg_gmt(gmt)

    figs, records = compute_cci_pathway_f1_metric(out_dir, truth_dir=truth_dir, kegg_gmt=gmt)

    rec = records[0]
    assert rec["n_significant_pairs"] == 2 and rec["n_evaluated_pairs"] == 5
    assert (rec["tp"], rec["fp"], rec["fn"]) == (1, 0, 0)


def test_no_metric_without_the_methods_tested_set(tmp_path):
    """No raw tested table (e.g. SpatialDM's bounded smoke) -> no number, not a genome-background one."""
    pytest.importorskip("gseapy")
    out_dir = tmp_path / "mosta_e105_cci"
    _write_spacci_interactions(out_dir, ["Tgfb1", "Notch1"], ["Tgfbr1", "Dll1"], raw=False)
    truth_dir = tmp_path / "truth"; truth_dir.mkdir(); _synth_truth_s3(truth_dir)
    gmt = tmp_path / "kegg.gmt"; _synth_kegg_gmt(gmt)
    assert compute_cci_pathway_f1_metric(out_dir, truth_dir=truth_dir, kegg_gmt=gmt) == ([], [])


def test_candidates_filtered_out_before_testing_still_widen_the_background(tmp_path):
    """Same significant pairs, same tested rows; only the candidate set grows -> Notch now enriches.

    Under the tested-rows reading SpaCCI's expression filter left query == background in every run
    (45/45 genes on MOSTA at Tier-1 scale); the candidate set is what the method evaluated.
    """
    pytest.importorskip("gseapy")
    out_dir = tmp_path / "mosta_e105_cci"
    _write_spacci_interactions(out_dir, ["Tgfb1", "Notch1"], ["Tgfbr1", "Dll1"], not_significant=[])
    truth_dir = tmp_path / "truth"; truth_dir.mkdir(); _synth_truth_s3(truth_dir)
    gmt = tmp_path / "kegg.gmt"; _synth_kegg_gmt(gmt)

    figs, records = compute_cci_pathway_f1_metric(out_dir, truth_dir=truth_dir, kegg_gmt=gmt)

    rec = records[0]
    assert rec["n_evaluated_pairs"] == 2 and rec["n_candidate_pairs"] == 15
    assert rec["n_background_genes"] == 30
    assert rec["tp"] == 1


def test_no_metric_without_the_candidate_set(tmp_path):
    """A run from before the adapter wrote its candidate set gets no number, not a stand-in one."""
    pytest.importorskip("gseapy")
    out_dir = tmp_path / "mosta_e105_cci"
    _write_spacci_interactions(out_dir, ["Tgfb1", "Notch1"], ["Tgfbr1", "Dll1"], candidates=False)
    truth_dir = tmp_path / "truth"; truth_dir.mkdir(); _synth_truth_s3(truth_dir)
    gmt = tmp_path / "kegg.gmt"; _synth_kegg_gmt(gmt)
    assert compute_cci_pathway_f1_metric(out_dir, truth_dir=truth_dir, kegg_gmt=gmt) == ([], [])
