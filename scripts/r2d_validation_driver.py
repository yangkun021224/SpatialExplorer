"""R2-D validation — paper-aligned CCI pathway-F1 via KEGG enrichment.

Benchmarking-CCI (Ku et al., Genome Biology 2026;27:163), Methods + line 456 of the OCR:
"we compiled literature-supported signaling pathways specific to each tissue context as a silver
standard and compared them with the biological processes associated with the inferred CCIs" — i.e.
KEGG pathway-ENRICHMENT of each tool's detected LR interactions vs a fixed KEGG silver-standard
universe (Additional file 2: Tables S1-S3). NOT matching the tool's own (SpaCCI/CellChat) pathway
names to the truth names; line 457 confirms F1=0 is a real outcome when no TP under the standard.

Authoritative case here: MOSTA (mouse). Table S3 is a complete silver-standard universe
(132 KEGG pathways; 33 literature-positive; mmu IDs). The product's SpaCCI run detected 50 LR
interactions (OPT-14 Mouse/CellChat). We dual-report:
  (1) strict name-match baseline — score the tool's own pathway-family names vs KEGG truth -> ~0
      (the vocabulary-layer artifact that made pathway-F1 read 0 despite real recovery)
  (2) paper-aligned KEGG enrichment — score_cci_pathway_f1_via_kegg_enrichment; cross-species
      match by KEGG number (mouse mmuNNNNN == human hsaNNNNN) -> F1, compare to paper SpaCCI 0.52

IPMN is intentionally NOT scored: its silver standard (Table S1) is per-condition (3 IPMN stages,
averaged) and positives-only, so a faithful universe needs the per-condition negative set — out of
scope for this scorer-validation; producing a number from an approximate universe would mislead.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import pandas as pd

from spatial_explorer.core5.cci_metrics import (
    score_cci_pathway_f1_via_kegg_enrichment,
    score_pathway_f1,
)

ROOT = Path(__file__).resolve().parents[1]
TRUTH_S3 = ROOT / "data/derived/_audits/cell_communication_trials/table_s3_pathway_truth.v1.json"
KEGG_GMT = ROOT / "vendor/core5_tools/pathway/GSEApy-master/GSEApy-master/tests/extdata/enrichr.KEGG_2016.gmt"
MOSTA_CCI = ROOT / "outputs/full_run_2/mosta_e105_cci/csv/cell_communication_adapter_bridge/spacci/spacci_global_result.v1.csv"
PAPER_SPACCI_MOSTA_F1 = 0.52  # Fig4C (S37B detail: 0.523)
OUT = ROOT / "outputs/r2d_validation"


def strict_name_match_baseline(cci_csv: Path, truth_json: Path, out_dir: Path) -> dict:
    """Baseline: score the tool's OWN pathway names against KEGG truth descriptions (broken layer)."""
    df = pd.read_csv(cci_csv)
    names = sorted({str(p).strip().lower() for p in df.get("pathway", pd.Series(dtype=str)).dropna()
                    if str(p).strip()})
    truth = json.loads(truth_json.read_text(encoding="utf-8"))
    rows = []
    for p in truth["pathways"]:
        desc = re.sub(r"\s+", " ", str(p.get("description", "")).lower()).strip()
        # generous substring match either direction — still ~0 because KEGG names != CellChat families
        pred = any(n and (n in desc or desc in n) for n in names)
        rows.append({"pathway_id": p.get("pathway_id"), "description": p.get("description"),
                     "predicted_positive": pred})
    pred_csv = out_dir / "mosta_strict_pred.csv"
    pd.DataFrame(rows).to_csv(pred_csv, index=False)
    return score_pathway_f1(prediction_csv=pred_csv, pathway_truth_json=truth_json,
                            out_json=out_dir / "mosta_strict_score.json")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    assert MOSTA_CCI.exists(), f"missing CCI output: {MOSTA_CCI}"
    assert TRUTH_S3.exists() and KEGG_GMT.exists()

    strict = strict_name_match_baseline(MOSTA_CCI, TRUTH_S3, OUT)
    kegg = score_cci_pathway_f1_via_kegg_enrichment(
        cci_csv=MOSTA_CCI, pathway_truth_json=TRUTH_S3, kegg_gmt=KEGG_GMT,
        out_json=OUT / "mosta_kegg_score.json", out_pred_csv=OUT / "mosta_kegg_pred.csv",
        dataset_id="mosta_e105_cci",
    )

    def fmt(s: dict) -> str:
        return (f"TP={s['tp']} FP={s['fp']} FN={s['fn']} TN={s['tn']}  "
                f"P={s['precision']:.3f} R={s['recall']:.3f} F1={s['f1']:.3f}")

    print("=" * 78)
    print("R2-D VALIDATION — MOSTA (mouse) CCI pathway-F1  [Table S3: 132 pathways, 33 positive]")
    print("=" * 78)
    print(f"product SpaCCI interactions: {pd.read_csv(MOSTA_CCI).shape[0]} rows")
    print(f"LR genes enriched:           {kegg['n_lr_genes']}")
    print(f"enriched KEGG pathways:      {kegg['n_enriched_kegg_pathways']}")
    print("-" * 78)
    print(f"(1) strict name-match (broken layer):  {fmt(strict)}")
    print(f"(2) paper-aligned KEGG enrichment:     {fmt(kegg)}")
    print("-" * 78)
    print(f"paper SpaCCI MOSTA F1 (Fig4C):         {PAPER_SPACCI_MOSTA_F1:.3f}")
    print(f"our KEGG-enrichment F1:                {kegg['f1']:.3f}  "
          f"({kegg['f1'] / PAPER_SPACCI_MOSTA_F1 * 100:.0f}% of paper SpaCCI)")
    print(f"benchmark_claim_ready:                 {kegg['benchmark_claim_ready']} "
          f"(method paper-aligned; method-config provenance not asserted here)")
    print("=" * 78)
    summary = {
        "dataset": "mosta_e105_cci", "truth": "table_s3 (mouse, 132 pathways, 33 positive)",
        "n_interactions": int(pd.read_csv(MOSTA_CCI).shape[0]),
        "n_lr_genes": kegg["n_lr_genes"], "n_enriched_kegg_pathways": kegg["n_enriched_kegg_pathways"],
        "strict_name_match_f1": strict["f1"], "kegg_enrichment_f1": kegg["f1"],
        "kegg_precision": kegg["precision"], "kegg_recall": kegg["recall"],
        "paper_spacci_mosta_f1": PAPER_SPACCI_MOSTA_F1,
        "fraction_of_paper": kegg["f1"] / PAPER_SPACCI_MOSTA_F1,
    }
    (OUT / "r2d_validation_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"summary -> {OUT / 'r2d_validation_summary.json'}")


if __name__ == "__main__":
    main()
