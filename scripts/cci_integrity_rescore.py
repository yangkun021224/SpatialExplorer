"""cci_integrity — re-score IPMN HG1 CCI pathway-F1 with the REAL run19 SpaCCI output.

Replaces the stale 2026-06-04 keyword PROXY (a COMMOT smoke run + pathway-name matching, flagged
`not_benchmark_method_output`) with the REAL run19 SpaCCI engine's detected ligand-receptor genes, scored
through the existing OFFLINE KEGG-enrichment scorer. This is an HONESTY/CORRECTNESS fix, NOT a score chase:
the scorer + truth + params are fixed; only the INPUT changes from a proxy to the real engine output, so
the number moves only because the input is now honest.

Disclosures preserved: IPMN Table S1 truth is positives-only (precision ≡ 1.0 → this is a
recall-of-literature-pathways measure, NOT metric-equivalent to the paper's 0.82); `benchmark_claim_ready`
stays False (the SpaCCI run is bounded smoke); run19 keeps IPMN DEFERRED for the head-to-head. GT only scores.

Offline: KEGG_2016 gene-set is a bundled local .gmt (no Enrichr API). See
tests/test_cci_kegg_pathway_f1.py::test_end_to_end_kegg_enrichment_scorer_offline.

Usage: PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python3 scripts/cci_integrity_rescore.py
"""
from __future__ import annotations

import json
from pathlib import Path

from spatial_explorer.core5.cci_metrics import score_cci_pathway_f1_via_kegg_enrichment
from spatial_explorer.core5.pathway_adapters import KEGG_2016_GMT

REPO = Path(__file__).resolve().parent.parent
OUT = REPO / "outputs/cci_integrity"
SPACCI_CSV = (
    REPO
    / "outputs/final_19_benchmark/ipmn_hg1_cci/csv/cell_communication_adapter_bridge/spacci/spacci_global_result.v1.csv"
)
TRUTH = REPO / "data/derived/_audits/cell_communication_trials/table_s1_pathway_truth.v1.json"
PROXY = (
    REPO
    / "data/derived/_audits/cell_communication_trials/proxy_pathway_predictions_20260604_core8_smoke/table_s1_proxy_pathway_f1.v1.json"
)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for p in (SPACCI_CSV, TRUTH, Path(KEGG_2016_GMT)):
        if not Path(p).exists():
            raise SystemExit(f"required input missing: {p}")

    payload = score_cci_pathway_f1_via_kegg_enrichment(
        cci_csv=SPACCI_CSV,
        pathway_truth_json=TRUTH,
        kegg_gmt=Path(KEGG_2016_GMT),
        out_json=OUT / "ipmn_hg1_real_kegg_score.json",
        out_pred_csv=OUT / "ipmn_hg1_real_kegg_pred.csv",
        dataset_id="ipmn_hg1_cci",
        # method_config_present omitted -> stays False -> benchmark_claim_ready False (honest; bounded smoke)
    )
    proxy = json.loads(PROXY.read_text(encoding="utf-8")) if PROXY.exists() else {}

    keys = [
        "f1", "precision", "recall", "tp", "fp", "fn", "tn",
        "n_lr_genes", "n_enriched_kegg_pathways", "n_truth_pathways",
        "benchmark_claim_ready", "not_benchmark_method_output", "evidence_level",
    ]
    summary = {
        "dataset": "ipmn_hg1_cci",
        "real_spacci_kegg": {k: payload.get(k) for k in keys},
        "stale_proxy": {k: proxy.get(k) for k in ["f1", "precision", "recall", "tp", "fp", "fn"]},
        "honest_framing": (
            "Positives-only truth -> precision structurally 1.0; F1 = 2R/(1+R) is a "
            "recall-of-literature-pathways measure, NOT metric-equivalent to the paper's 0.82. This run "
            "replaces a keyword-PROXY (COMMOT smoke) headline with the REAL run19 SpaCCI engine output; "
            "run19 keeps IPMN DEFERRED for the head-to-head and benchmark_claim_ready stays False."
        ),
        "inputs": {
            "spacci_csv": str(SPACCI_CSV.relative_to(REPO)),
            "truth_json": str(TRUTH.relative_to(REPO)),
            "kegg_gmt": str(Path(KEGG_2016_GMT)),
        },
    }
    (OUT / "ipmn_hg1_rescore_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    real = summary["real_spacci_kegg"]
    px = summary["stale_proxy"]
    md = [
        "# cci_integrity — IPMN HG1 pathway-F1: real SpaCCI vs stale proxy",
        "",
        "Honest correctness fix: the headline IPMN pathway-F1 was a stale keyword PROXY (COMMOT smoke). Below",
        "is the REAL run19 SpaCCI engine output scored through the SAME offline KEGG-enrichment scorer.",
        "",
        "| source | F1 | precision | recall | tp | fp | fn | n_LR_genes | n_enriched |",
        "|---|---|---|---|---|---|---|---|---|",
        f"| **real SpaCCI (KEGG)** | **{real['f1']}** | {real['precision']} | {real['recall']} | "
        f"{real['tp']} | {real['fp']} | {real['fn']} | {real['n_lr_genes']} | {real['n_enriched_kegg_pathways']} |",
        f"| stale proxy (keyword) | {px.get('f1')} | {px.get('precision')} | {px.get('recall')} | "
        f"{px.get('tp')} | {px.get('fp')} | {px.get('fn')} | — | — |",
        "",
        f"`benchmark_claim_ready = {real['benchmark_claim_ready']}` · `evidence_level = {real['evidence_level']}`",
        "",
        "**Honest framing:** " + summary["honest_framing"],
        "",
    ]
    (OUT / "ipmn_hg1_rescore.md").write_text("\n".join(md), encoding="utf-8")
    print(json.dumps(summary, indent=2))
    print(f"\nwrote -> {OUT}/ipmn_hg1_rescore.md")


if __name__ == "__main__":
    main()
