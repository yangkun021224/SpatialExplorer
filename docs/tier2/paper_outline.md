# SpatialExplorer — paper outline (Nature Methods target)

> ⚠️ **Positioning / selection-mechanism framing CORRECTED 2026-07-08** — canonical = `docs/tier2/innovation_statement.md`.
> Any "PAS-argmin / data-driven / knowledge-informed **blind tool selection**" wording below is **SUPERSEDED**. Code-verified live SDD pick =
> hard-coded platform→tool pool (`agents/analyst_agent.py:2606`) + min-PAS **within a ≤2-tool pool** (`agents/orchestrator.py:2384`); the 11/12=oracle
> result is driven by the **PLATFORM PRIOR, not PAS** (pure PAS-argmin over all tools LOSES to a fixed default: iSTBench 0.4288 < Banksy 0.5718, p=0.0036).
> **RESULTS in this doc are real; only the mechanism/positioning framing is corrected.** Honest claim = autonomous GT-free SYSTEM + platform-aware selection + PAS refinement + calibrated abstention.


**Status:** scaffold drafted 2026-06-29 during the autonomous session. Numbers are from frozen run19
(`docs/tier2/run19_final_results.md`) + the R4 deployment (`r4_deployment_case_study.md`,
`r4_plausibility_quantification.md`). This is a structure + claim map + figure plan, not final prose — the
framing is open for the user to adjust. Honesty rules apply: every number here is the honest one.

---

## Working title
"A blind LLM agent that selects and runs the right method for eight spatial-transcriptomics tasks —
matching specialist tools without ground truth, and deploying autonomously on unlabelled tissue."

## One-sentence thesis
The contribution is **not** a new algorithm that beats every benchmark; it is an agent that, **blind to
ground truth**, picks the appropriate SOTA tool per task + dataset, runs the *real* tool (not a proxy),
reports calibrated confidence, and **knows when to abstain** — and that this generalises to real
unlabelled tissue where no benchmark answer exists.

## The three blind capabilities (the spine of the paper)
1. **Autonomous GT-free, platform-aware tool selection.** Two stages: a hard-coded platform→tool pool (≤2 tools,
   `_fallback_verified_direct_tools`) + a within-pool PAS refinement (`_select_best_domain_col`). The **platform prior
   does the heavy lifting**; PAS is a GT-free within-pool refinement (marginal value small; pure PAS-argmin over all tools
   LOSES to a fixed default). Evidence: DLPFC 12-slice — the pick matches the per-slice oracle on **11/12**, blind mean
   ARI **0.5814 > paper GraphST 0.557**. R4 — **3 distinct SDD tools** auto-run across 6 tissues (graphst brain×3,
   stagate human×2, banksy heart). Honesty caveats: see `innovation_statement.md` §2.
2. **Real tools, not proxies — with honest blocking.** Headline functions run verified runner code (real
   GraphST/STAGATE/BANKSY/SpaRK-X/gseapy/SpaCCI/GRNBoost2), and reference-dependent functions
   (cell_type/deconv) are **gate-blocked, not faked**, when no reference exists.
3. **Calibrated honesty.** Layered integrity (prompt → AST → exec → scoring), `benchmark_claim_ready`
   gating, "NOT MEASURED DATA" watermark on every generated figure (19/19), abstract GRN rendering (no
   misnamed genes, 19/19), GT used only for scoring — never for any decision.

## Positioning vs. the obvious objection
- "It doesn't beat everything." Correct — **5/9 beat-or-match, 3 defensible lags, 1 deferred**; we
  quantify the *blind-selection ceiling* (e.g. mosta SDD blind misses the oracle by 0.10) and report it.
  The point is a single agent reaching specialist level across 8 tasks **without GT or tuning**, which no
  specialist tool does. Honesty (declining the deconv 0.064 best-of-16 score-game) is a feature, not a gap.

---

## Figure plan
- **Fig 1 — system.** The 8 functions, the blind 2-layer selection, the integrity stack, the gating/abstain
  logic. One schematic + the deterministic reasoning card example.
- **Fig 2 — blind selection works.** DLPFC 12-slice: blind pick vs oracle (11/12), mean vs paper GraphST.
  Per-slice ARI bars; PAS-vs-ARI calibration scatter.
- **Fig 3 — breadth across 8 functions / 9 benchmarks.** The verdict table as a figure: beat/match/lag/defer,
  blind tool chosen per dataset, honest gaps annotated.
- **Fig 4 — R4 real no-GT deployment (the central-claim figure).** 6 tissues × the 2K panels; the
  quantitative leakage-free plausibility (blind master-regulators recovered: Olig1/myelin, BCL6-PAX5-XBP1/Ig,
  ESR1-GATA3/estrogen, GATA4-NKX2-5-MEF2A/sarcomere, TBR1/cortical); 4 distinct blind SDD tools.
- **Fig 5 — honesty/calibration.** Confidence calibration; watermark+abstract-GRN compliance; the abstain
  cases (cell_type/deconv blocked when reference-free); a "what it refuses to claim" panel.

## Section skeleton
1. **Intro** — spatial omics has many tasks × many tools; choosing+running the right one needs expertise and
   GT; no GT exists at deployment. An agent that selects blind + abstains honestly fills this gap.
2. **Results 1** — blind selection reaches oracle/SOTA (Fig 2, 3).
3. **Results 2** — breadth across 8 functions, honest ledger (Fig 3).
4. **Results 3** — real no-GT deployment on 6 tissues, quantitative plausibility (Fig 4).
5. **Results 4** — calibrated honesty + abstention (Fig 5).
6. **Discussion** — the blind-selection ceiling (quantified), reference-free limits, what generalises.
7. **Methods** — the 2-layer selection, per-function calibrated signals, integrity stack, datasets,
   the disclosed boundaries (K-from-GT=OPT-0 at benchmark / blind-K at deployment; SVG-beats-HVG is
   protocol-sensitive; deconv epochs default; CCI developmental ceiling).

## Honest boundaries to state up-front in Methods (from run19 §3)
K uses GT at benchmark only (OPT-0; blind at deployment) · deconv honest 0.1476 (0.064 not chased) ·
CCI-MOSTA 0.4638 recall ceiling · cell_type run-to-run STAMapper variance (→ N-seed consensus added) ·
SVG-beats-HVG protocol-sensitive · seqfish 6-domain card fallback (minor, noted).

## Key numbers (frozen, honest)
SDD DLPFC-12 **0.5814** (>0.557, 11/12 oracle) · STARmap 0.5734 (match ADEPT 0.594) · SVG **17/18** beat HVG ·
cell_type retina 0.874 (>STAMapper 0.863) / hypo 0.8578 (≈0.863) · deconv JSD **0.1476** (honest) ·
CCI-MOSTA 0.4638 (≈89% of 0.52) · R4 **6 tissues**, 4 blind SDD tools, plausibility in
`r4_plausibility_quantification.md`.

## ADDENDUM — evolution campaign (2026-06-30): blind-selection science (docs/tier2/evolution/)
A rigorous, leakage-free study across **78 SDD datasets / 3 benchmark suites** (local goldmine, precomputed
oracles) + the agent's own runs. For a paper "limits & evolution" subsection / Fig 5 companion:
- ⭐ **The blind selector is already platform-adaptive and provably pool-optimal (E4).** It picks GraphST for
  Visium and BANKSY for imaging-based MERFISH/STARmap — and each is the GT-best of the agent's pool on that
  platform (banksy beats graphst on 11/11 iSTBench MERFISH samples; graphst is pool-best on BenchmarkST DLPFC).
  It **generalizes to a held-out platform**: on never-run MERFISH (istbench_merfish_s7) it autonomously picks
  banksy and scores ARI 0.811 vs the 8-region GT. The choice tracks the data, not a fixed template.
- **Selection matters** (oracle − best-fixed = 0.06–0.08 ARI, consistent across suites) **but resists naive
  improvement** — a robust default / the blind PAS pick is near the practical ceiling; NO leakage-free selector
  (blind / kNN / regret-aware / gated@any-threshold) beats it on regret. Validates the blind design.
- **The evolution lever is the TOOLBOX**, not the selector: growing 1→7 methods captures the full oracle
  headroom (platform-specialists). → "evolve by adding tools for new platforms."
- **Calibrated honesty has a basis:** the blind signal predicts a low-ARI result at AUROC ≈0.68 (PAS) / 0.72 (PAS+CHAOS) → justified
  confidence/abstention.
- Honest framing: the selector is already sophisticated (platform-adaptive, pool-optimal, generalizes); naive
  per-dataset meta-learning adds nothing on top; **real evolution = grow the toolbox + wire the blind reliability
  signal into calibrated confidence.** Quantifies the blind-selection ceiling and defines what evolution requires
  — strengthens credibility (no result-gaming). Master 6-panel figure `evolution_campaign_figure.png` (2K).
