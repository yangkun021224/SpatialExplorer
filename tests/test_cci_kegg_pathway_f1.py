"""TDD — R2-D: paper-aligned CCI pathway-F1 via KEGG enrichment (Ku et al., Genome Biology 2026;27:163).

The paper scores real-data pathway-F1 by KEGG **pathway-enrichment** of each tool's detected
interactions, compared to a fixed KEGG silver-standard universe (Table S1-S3; is_positive=Yes are
literature-supported), at the pathway level (precision/recall/F1). NOT by matching the tool's own
(CellChat) pathway names to the truth names — that layer mismatch is why the raw scorer gave F1=0
while the engine had genuinely recovered (spike: mosta 0->0.464 ~ paper 0.52).

These cover the pure pieces: LR-gene extraction, KEGG-number parsing, and building per-truth
predicted_positive from the enriched KEGG terms (matched by KEGG number so human hsaNNNNN aligns
to mouse mmuNNNNN). A final integration test runs the real gseapy ORA offline on a synthetic KEGG
GMT to prove the end-to-end scorer + honesty gate.
"""
import json

import pandas as pd
import pytest

from spatial_explorer.core5.cci_metrics import (
    _extract_lr_genes,
    _kegg_number,
    _kegg_predictions_from_enriched,
    score_cci_pathway_f1_via_kegg_enrichment,
)


def test_extract_lr_genes_splits_complexes_and_dedupes():
    df = pd.DataFrame({"ligand": ["TGFB1", "ITGA1_ITGB1", "Igf2"],
                       "receptor": ["TGFBR1", "CD74", None]})
    genes = set(_extract_lr_genes(df, uppercase=True))
    assert {"TGFB1", "TGFBR1", "ITGA1", "ITGB1", "CD74", "IGF2"} <= genes


def test_kegg_number_extracts_5_digit_across_species():
    assert _kegg_number("Notch signaling pathway Homo sapiens hsa04330") == "04330"
    assert _kegg_number("mmu04330") == "04330"
    assert _kegg_number("no kegg number here") is None


def test_predictions_match_by_kegg_number_cross_species():
    # enriched HUMAN hsaNNNNN must mark the MOUSE truth mmuNNNNN positive (same pathway)
    enriched = ["Notch signaling pathway Homo sapiens hsa04330",
                "Wnt signaling pathway Homo sapiens hsa04310"]
    truth = [
        {"pathway_id": "mmu04330", "description": "Notch signaling", "is_positive": True},
        {"pathway_id": "mmu04310", "description": "Wnt signaling", "is_positive": True},
        {"pathway_id": "mmu05200", "description": "Pathways in cancer", "is_positive": False},
    ]
    preds = _kegg_predictions_from_enriched(enriched, truth)
    by_id = {p["pathway_id"]: bool(p["predicted_positive"]) for p in preds}
    assert by_id["mmu04330"] is True and by_id["mmu04310"] is True
    assert by_id["mmu05200"] is False  # not enriched -> not predicted
    # the rows are scorer-ready (score_pathway_f1 consumes pathway_id + predicted_positive)
    assert all({"pathway_id", "description", "predicted_positive"} <= set(p) for p in preds)


def _write_synth_kegg_gmt(path):
    """Synthetic KEGG-style GMT (name carries hsaNNNNN, like enrichr's KEGG_2016)."""
    lines = [
        "Notch signaling pathway Homo sapiens hsa04330\t\tNOTCH1\tNOTCH2\tDLL1\tJAG1\tTGFB1\tTGFBR1",
        "Wnt signaling pathway Homo sapiens hsa04310\t\tWNT1\tWNT3A\tFZD1\tCTNNB1\tLRP6",
        "Cell cycle Homo sapiens hsa04110\t\tCDK1\tCDK2\tCCNB1\tCCNE1\tRB1",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _write_truth(path):
    truth = {
        "schema_version": "cell_communication_pathway_truth.v1",
        "sheet_name": "synthetic",
        "pathways": [
            {"pathway_id": "mmu04330", "description": "Notch signaling", "is_positive": True},
            {"pathway_id": "mmu04310", "description": "Wnt signaling", "is_positive": True},
            {"pathway_id": "mmu04110", "description": "Cell cycle", "is_positive": False},
        ],
    }
    path.write_text(json.dumps(truth), encoding="utf-8")


def test_end_to_end_kegg_enrichment_scorer_offline(tmp_path):
    """Real gseapy ORA (offline, local GMT) → enriched KEGG → paper-aligned pathway-F1.

    LR genes {TGFB1,TGFBR1,NOTCH1,DLL1} all live in the Notch set → Notch enriches (TP);
    Wnt truth-positive but not enriched (FN); Cell-cycle truth-negative not enriched (TN).
    Cross-species: human hsa04330 enrichment marks mouse mmu04330 truth positive.
    """
    pytest.importorskip("gseapy")
    gmt = tmp_path / "kegg.gmt"; _write_synth_kegg_gmt(gmt)
    truth = tmp_path / "truth.json"; _write_truth(truth)
    cci = tmp_path / "cci.csv"
    pd.DataFrame({"ligand": ["TGFB1", "NOTCH1"], "receptor": ["TGFBR1", "DLL1"]}).to_csv(cci, index=False)

    payload = score_cci_pathway_f1_via_kegg_enrichment(
        cci_csv=cci, pathway_truth_json=truth, kegg_gmt=gmt,
        out_json=tmp_path / "score.json", out_pred_csv=tmp_path / "pred.csv",
    )

    assert payload["scoring_method"] == "kegg_enrichment_pathway_f1"
    assert payload["n_lr_genes"] == 4
    assert payload["n_enriched_kegg_pathways"] >= 1
    assert payload["tp"] == 1 and payload["fp"] == 0 and payload["fn"] == 1
    assert payload["f1"] == pytest.approx(2 / 3, abs=1e-6)  # P=1.0, R=0.5
    # the Notch truth row (mouse) was matched & predicted positive via the human enrichment
    notch = next(r for r in payload["pathway_evidence"] if r["pathway_id"] == "mmu04330")
    assert notch["predicted_positive"] is True and notch["matched"] is True
    # honesty gate: method is paper-aligned, but no dataset/config asserted -> not leaderboard-ready
    assert payload["paper_aligned"] is True
    assert payload["benchmark_claim_ready"] is False
    assert (tmp_path / "score.json").exists()


def test_benchmark_claim_gate_opens_with_dataset_and_config(tmp_path):
    """Asserting dataset_id + paper method config flips benchmark_claim_ready to True."""
    pytest.importorskip("gseapy")
    gmt = tmp_path / "kegg.gmt"; _write_synth_kegg_gmt(gmt)
    truth = tmp_path / "truth.json"; _write_truth(truth)
    cci = tmp_path / "cci.csv"
    pd.DataFrame({"ligand": ["TGFB1"], "receptor": ["TGFBR1"]}).to_csv(cci, index=False)

    payload = score_cci_pathway_f1_via_kegg_enrichment(
        cci_csv=cci, pathway_truth_json=truth, kegg_gmt=gmt,
        dataset_id="mosta_e105_cci", method_config_present=True,
    )
    assert payload["benchmark_claim_ready"] is True
    assert payload["dataset_id"] == "mosta_e105_cci"
