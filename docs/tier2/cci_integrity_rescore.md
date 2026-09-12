# cci_integrity — IPMN HG1 pathway-F1: real SpaCCI re-score (honesty/correctness fix)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> The headline IPMN HG1 CCI pathway-F1 (≈0.80) was carried from a **stale 2026-06-04 keyword PROXY** (a
> COMMOT smoke run + pathway-name matching, flagged `not_benchmark_method_output`). This re-scores the
> **REAL run19 SpaCCI engine output** through the SAME offline KEGG-enrichment scorer. Honesty fix, NOT a
> score chase — scorer + truth + params are fixed; only the input changes from a proxy to the real engine
> output. GT only scores. Status: DONE (2026-06-28).

## Result
| source | F1 | precision | recall | tp | fp | fn | n_LR_genes | n_enriched |
|---|---|---|---|---|---|---|---|---|
| **real SpaCCI (KEGG enrichment)** | **0.50** | 1.0 | 0.333 | 6 | 0 | 12 | 52 | 32 |
| stale proxy (keyword match, COMMOT smoke) | 0.759 | 1.0 | 0.611 | 11 | 0 | 7 | — | — |

`benchmark_claim_ready = False` · `evidence_level = paper_aligned_kegg_enrichment_pathway_f1`.

## What this means (honest)
- **The real-engine number is LOWER than the proxy (0.50 vs 0.76)** — the direction the diagnosis predicted:
  the keyword proxy was an OVERCLAIM. Keyword name-matching is loose (recall 11/18); the real KEGG enrichment
  requires the SpaCCI ligand-receptor genes to statistically enrich a pathway (recall 6/18). Correcting the
  input moves the number DOWN — this is the opposite of score-gaming.
- **Still a non-equivalent metric.** IPMN Table S1 truth is positives-only (18 rows, 11 unique KEGG ids), so
  precision is structurally 1.0 and F1 = 2R/(1+R) is a *recall-of-literature-pathways* measure — NOT
  comparable to the paper's 0.82 (which has a real positive+negative pathway universe). Plus `hsa01521`
  postdates KEGG_2016 → a permanent FN (max achievable recall 17/18).
- **run19's DEFER decision was CORRECT.** IPMN was never auto-scored in run19 (no tissue silver-standard
  mapping); the only existing number was the proxy. IPMN stays DEFERRED for the head-to-head; the real 0.50
  is reported as plumbing/correctness evidence only (`benchmark_claim_ready=False`).

## Why it is in-bounds (red lines)
- We did NOT touch the scorer, the truth, `adj_pvalue`, `background_size`, or the gene-set toward any target.
- We changed only the INPUT: stale keyword/COMMOT proxy → the real run19 SpaCCI engine output.
- The positives-only / non-equivalence caveat is disclosed; the number is allowed to go down.

## Reproduce
`PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python3 scripts/cci_integrity_rescore.py`
- Input: `outputs/final_19_benchmark/ipmn_hg1_cci/.../spacci/spacci_global_result.v1.csv` (52 LR genes).
- Truth: `data/derived/cell_communication_trials/table_s1_pathway_truth.v1.json` (positives-only).
- Gene-set: bundled offline `resources/pathway/enrichr.KEGG_2016.gmt` (no Enrichr API).
- Outputs: `outputs/cci_integrity/{ipmn_hg1_real_kegg_score.json, ipmn_hg1_real_kegg_pred.csv,
  ipmn_hg1_rescore_summary.json, ipmn_hg1_rescore.md}`.

## Follow-up (deliberately NOT done)
Running SpaCCI at full (unbounded) scale could raise recall — but that only moves a non-equivalent,
positives-only metric, so it is NOT pursued (consistent with the diagnosis: ACHIEVABLE-but-NOT-WORTH). The
integrity-correct action is to replace the inflated proxy with the real engine number and keep IPMN DEFERRED.
