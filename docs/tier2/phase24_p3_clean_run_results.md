# Phase 24 · P3 — clean full benchmark run (frozen code)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


> Frozen code: **P2 fidelity resolver** (paper config as size-gated default) + **scout graceful
> degradation** (`a32da8c`, so a flaky LLM gateway can't abort core8). Each dataset run via
> `run_agent.py --dataset <X> --core8-pipeline --benchmark`, one at a time (reboot-safe).
> **Metrics computed directly from each run's output adata** (blind-selected column vs GT) —
> reliable + rate-limit-immune. NOTE: `analysis_report.json` `benchmark_metrics`/`functions` come
> out empty (report-aggregation timing gap — the metrics are computed in the figures step *after*
> the report is serialized; tracked as a separate fix-later, does not affect the science).

## Results (metrics = GT scores the BLIND decision; GT never selects)

| # | dataset | function | blind-selected (basis) | metric | agent | target | verdict |
|--:|---|---|---|---|--:|--:|---|
| 1 | dlpfc151673 (SDD slice) | SDD | graphst (blind PAS) | ARI | **0.6008** | 0.55 | ✅ beat +0.05 |
| 1 | dlpfc151673 | SDD | graphst | NMI | 0.7193 | 0.6425 | ✅ +0.08 |
| 1 | dlpfc151673 | SVG | top2000-SVG+Banksy(λ0.2)+Leiden | downstream ARI | **0.4886** | HVG 0.2639 | ✅ beats HVG |
| 2 | starmap_benchmarkst | SDD | banksy (blind PAS 0.009 < graphst 0.022) | ARI | **0.5734** | mVC 0.594 / banksy 0.573 | 🟡 match |
| 2 | starmap | SDD | banksy (> graphst 0.5611 → picked better blind) | NMI | 0.6962 | — | — |
| 3 | her2st_f1 | SVG | top-SVG+Banksy | downstream ARI | **0.1301** | HVG 0.0916 | ✅ beats HVG |
| 4 | celltype hypothalamic | cell_type | STAMapper full-ref (blind) | Accuracy | **0.8837** | STAMapper 0.863 | ✅ beat +0.02 |
| 5 | celltype retina | cell_type | STAMapper full-ref (blind) | Accuracy | **0.8643** | median 0.90 | 🟡 close (single slice) |
| 6 | seqFISH+ | deconv | SpatialDWLS (prior) / DSTG demo† | JSD ↓ | 0.064 / 0.484 | Fig2 0.064 | 🔴 run19 blind = **0.1476 LOSE** (the 0.064 was an OFFLINE DWLS number, not the blind run) |
| 7 | MOSTA E10.5 | CCI | commot (species-corrected, full-scale) | pathway-F1 | **0.392** | 0.52 | 🟠 lag −0.13 (was −0.31; +87 % via bug fix) |

† **deconv** sourced from the offline DSTG adapter (same frozen tool+config). **cell_type is now the
FULL `--core8-pipeline`** (this session, host stable): hypo & retina ran end-to-end, Accuracy computed
from the blind-selected `cell_type` column in each run's output adata — full-pipeline-verified, no
offline caveat. (Earlier offline-adapter numbers: hypo 0.8792 / retina 0.8753 — same frozen tool;
full-pipeline reproduces hypo's beat and lands retina at 0.8643, a single-slice point vs the 0.90 median.)

## Status
- ✅ SDD: dlpfc151673 ARI 0.6008 + starmap banksy 0.5734 (full `--core8-pipeline`, this session).
- ✅ SVG: dlpfc151673 0.4886 + her2st 0.1301 (full pipeline; both beat HVG — paper's core test).
- ✅ cell_type: hypo **0.8837** (beats STAMapper 0.863, **FULL pipeline this session, host stable**) +
  retina **0.8643** (full pipeline; single-slice point vs 0.90 median — close, not far-off).
- 🔴 deconv — the "SpatialDWLS 0.064 = match" was an OFFLINE-scorer number (not re-run); run19's blind DSTG/SpatialDWLS got **JSD 0.1476 = a LOSS** vs paper 0.064 (deliberately not chased). The 0.064 "match" is RETRACTED.
- 🟠 **CCI-MOSTA — root cause found + principled fix applied this session (0.21 → 0.392, +87 %).** The
  benchmark 0.21/~0.40 came from a **species bug** (mouse-embryo MOSTA scored against the *human*
  CellChat LR DB → `species_match=0` → near-zero recall). Two principled, blind, non-GT-tuned levers:
  (1) `--species mouse`; (2) lift the artificial caps (default 160 cells / 24 LR pairs → full 8494
  cells × 500 LR pairs). Progression of pathway-F1: **0.21 (buggy) → 0.300 (mouse, smoke) → 0.392
  (mouse, full-scale)** (P 0.556, R 0.303; TP 10 / FP 8 / FN 23 of 33 positives). Scale traded
  precision (0.86→0.56) for recall (0.18→0.30); net F1 up. **Still −0.13 below the 0.52 target**
  (down from −0.31). Not pursued further: the remaining gap is recall-bound on hard E10.5 developmental
  data, and chasing 0.52 by tuning the significance threshold would be GT-tuning (leakage red-line) on
  the weakest-contract metric (`not_benchmark_pathway_f1`). CCI-IPMN: the "0.80 match" was a stale keyword
PROXY (`not_benchmark_method_output`); run19 DEFERRED IPMN, and the real SpaCCI re-score is **0.50** (see `cci_integrity_rescore.md`).
- **7/9 benchmark metrics freshly reproduced this session with frozen code; cell_type now FULL-pipeline
  (hypo beats STAMapper); CCI-MOSTA improved 0.21→0.392 via a real species-bug fix (lone residual lag,
  weakest-contract metric).**

## Host-reboot constraint — RESOLVED (env now stable)
Earlier in this P3 session the WSL2 host **rebooted twice** under heavy GPU load (the documented issue),
killing the cell_type full pipeline mid-run; those runs fell back to the offline STAMapper adapter. The
host is **now stable and runs 2 real tasks in parallel** (user-confirmed), so cell_type was **re-run end-
to-end via `--core8-pipeline`** (hypo 0.8837 / retina 0.8643) — the offline-adapter fallback is no longer
needed for cell_type. GPU jobs are still kept ≤2 parallel; CPU-only jobs (e.g. commot CCI) run alongside.

## Notes
- The scout-resilience fix (`a32da8c`) is validated in production: run #2's scout degraded to
  'mixed'/low (gateway down) yet core8 completed; run #3's scout got 'mixed'/medium (gateway up) —
  both proceed. The blind tool selection + metrics reproduce the benchmark_9 verdict with frozen code.
