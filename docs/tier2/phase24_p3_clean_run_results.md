# Phase 24 · P3 — clean full benchmark run (frozen code)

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

## Status
- ✅ run #1 dlpfc151673 — SDD ARI 0.6008 / SVG 0.4886.
- ✅ run #2 starmap — SDD banksy 0.5734 (blind-picked over graphst 0.5611; reproduces prior).
- ✅ run #3 her2st — SVG downstream ARI 0.1301 (beats HVG 0.0916).
- ⏳ run #4 celltype_merfish_hypothalamic (+ref) — cell_type (STAMapper full-ref, ~0.88 expected).
- ⬜ run #5 celltype_merfish_retina (+ref) — cell_type.
- ⬜ deconv seqFISH+ / CCI IPMN / CCI MOSTA — offline-scorer path (not run_agent datasets; separate).

## Notes
- The scout-resilience fix (`a32da8c`) is validated in production: run #2's scout degraded to
  'mixed'/low (gateway down) yet core8 completed; run #3's scout got 'mixed'/medium (gateway up) —
  both proceed. The blind tool selection + metrics reproduce the benchmark_9 verdict with frozen code.
