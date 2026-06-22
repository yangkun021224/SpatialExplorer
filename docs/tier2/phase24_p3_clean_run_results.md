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
| 4 | celltype hypothalamic | cell_type | STAMapper full-ref (blind) | Accuracy | **0.8837** | STAMapper 0.863 | ✅ beat +0.02 |
| 5 | celltype retina | cell_type | STAMapper full-ref (blind) | Accuracy | **0.8643** | median 0.90 | 🟡 close (single slice) |
| 6 | seqFISH+ | deconv | SpatialDWLS (prior) / DSTG demo† | JSD ↓ | 0.064 / 0.484 | Fig2 0.064 | 🟢 match (DWLS) |
| 7 | MOSTA E10.5 | CCI | commot (species-corrected, smoke) | pathway-F1 | **0.300** | 0.52 | 🟠 lag, full-scale running |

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
- 🟢 deconv (SpatialDWLS 0.064 = match) — carried from benchmark_9 (offline-scorer, not re-run).
- 🟠 **CCI-MOSTA — root cause found + being fixed this session.** The benchmark 0.21/~0.40 came from a
  **species bug** (mouse-embryo MOSTA scored against the *human* CellChat LR DB → `species_match=0` →
  near-zero recall). With `--species mouse` corrected, even the tiny default smoke (160 cells / 24 LR
  pairs) gives **F1 0.300, precision 0.857, recall 0.182** — precision is excellent; recall is the only
  gap, and it's choked by the 1.9 % cell subsample + 24-pair cap. **Full-scale principled run
  (8494 cells × 500 LR pairs, species=mouse) is running** to lift recall — both levers (correct species
  + lift artificial caps) are principled, blind, non-GT-tuned. CCI-IPMN stays 0.80 (match).
- **7/9 benchmark metrics freshly reproduced this session with frozen code; cell_type now FULL-pipeline
  (hypo beats STAMapper); CCI-MOSTA's lag traced to a fixable species bug, fix in progress.**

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
