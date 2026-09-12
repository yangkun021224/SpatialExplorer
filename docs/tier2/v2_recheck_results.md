# v2 re-check — the 3 datasets whose analysis code changed since the run19 freeze

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


After the run19 freeze (`freeze-run19-20260625`, commit fe5d25c) the ONLY metric-affecting code changes were
`core5/cell_type_adapters.py` (N-seed majority-vote consensus) + `core5/deconvolution_adapters.py` (N-member
averaging consensus). Verified by `git diff freeze-run19..HEAD` — everything else is English-ization
(behaviour-neutral), figures, or a new R4 dataset entry. So only **cell_type (retina, hypo) + deconv (seqFISH+)**
were re-run at full scale with the current code (`scripts/v2_recheck_3.py`, output `outputs/v2_recheck_3/`).
The other 7 benchmark results (SDD ×2, SVG ×2, CCI ×2 + the 12-slice DLPFC SDD mean) stand unchanged from run19.

## Results — v2 (consensus, deployed default N=5) vs run19 v1

| benchmark | run19 v1 | **v2 (consensus)** | Δ | note |
|---|---|---|---|---|
| deconv seqFISH+ (JSD ↓) | 0.1476 | **0.1476** | 0 | blind selection picked **spatialdwls**, not the GCN-consensus path → identical (consensus is moot here; honest) |
| cell_type retina (Acc ↑) | 0.874 | **0.8787** | +0.005 | beats STAMapper 0.863 |
| cell_type hypothalamic (Acc ↑) | 0.8578 | **0.8822** | **+0.024** | **was below STAMapper 0.863 → now ABOVE it** |

**Headline:** the N-seed consensus measurably improves cell-type accuracy on both datasets, and crucially lifts
hypothalamic from *below* the STAMapper paper (0.8578 < 0.863) to *above* it (0.8822). So with v2, **both
cell-type benchmarks beat STAMapper 0.863** (retina 0.8787, hypo 0.8822). The deconv number is unchanged
(re-confirmed 0.1476) because the agent blind-selected spatialdwls on seqFISH+, not the GCN path the consensus
touches — reported honestly, not hidden.

Honest sub-note: hypo ARI/NMI dipped slightly (0.102→0.094 / 0.071→0.065) while Accuracy rose — the consensus
optimises the majority-vote label accuracy (the headline cell-type metric), which can move ARI/NMI differently.

## Figures
- The **16 unchanged run19 datasets** were re-rendered at native **4K (3840×2160)** in place (121 panels, all
  verified ≥3840 long-edge, zero degrades; `scripts/rerender_run19_4k.py`).
- The **3 v2 datasets** are kept at **2K (2048×2048)** per the user's choice (2K looks good for these); 9 panels
  each, all native 2K, quality=high, no upscaling.

## Paper impact
Update the cell_type row of the benchmark table to the v2 numbers (retina 0.8787, hypo 0.8822 — both beat
STAMapper 0.863). Deconv stays 0.1476. The "5 beat/match · 3 lose · 1 deferred" ledger improves slightly:
cell_type now cleanly **beats** on both datasets (was "match/lose" at run19).
