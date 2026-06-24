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


def _write_spacci_interactions(out_dir, ligands, receptors):
    d = out_dir / "csv" / "cell_communication_adapter_bridge" / "spacci"
    d.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"ligand": ligands, "receptor": receptors}).to_csv(
        d / "spacci_global_result.v1.csv", index=False)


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
