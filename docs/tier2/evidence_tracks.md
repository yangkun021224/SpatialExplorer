> ⚠️ **SUPERSEDED (2026-06-21):** the "7 supers / beats SOTA / 6-9 win" framing anywhere in this doc was RETRACTED after a rigorous cross-check vs the original papers + `data/datasets/targets/`. Honest verdict = **1 nominal beat (cell_type-hypo) + 3 matches (SDD-DLPFC, SDD-STARmap, deconv) + 5 not-super/lag**. The real claim = *blind selection matches SOTA, not beats*. Source of truth: `docs/tier2/benchmark_9_datasets.md` + `findings.md`.

# SpatialExplorer — Evidence Tracks for the NM/NatComms Claim (consolidated)

> Single synthesis of what the project has actually demonstrated, grounded in committed artifacts.
> Companion to `HANDOFF.md` (entry point), `gate_decision.md` (SDD gate), `biology_validation.md`
> (Plan A), `breadth_redline.md` (breadth scorecard), `objective_study_findings.md` (ceiling).
> Updated 2026-06-19 after Plan A close.

## The thesis (the anchor)
SpatialExplorer = an autonomous LLM Agent that runs spatial-transcriptomics analysis **blind**
(no answer/leaderboard peeking): it picks tools, **optimizes algorithms using data + biology
knowledge**, and **judges quality without ground truth + calibrates its own confidence**.
Honest claim = blindly **matches SOTA** across benchmarkable functions, beats where information
allows, and **does not universally beat (a quantified ceiling exists)**. NOT "beat SOTA everywhere"
(own evidence refuted that). Target NatComms/Genome Biology; Nature Methods via new capability +
real-data deployment, not a leaderboard sweep.

## Track 1 — Autonomous algorithm improvement (the Agent makes methods better)
| improvement | result | where |
|---|---|---|
| **Spatial-coord fix** (array-index → pixel coords fed to graph) | DLPFC 151669 ARI **0.48 → 0.68** | f209d3a, `run_agent._prefer_physical_spatial` |
| **Multi-restart + blind PAS pick** (no GT) generalized to graphst/stagate/banksy | STARmap banksy 0.559→0.573; recovers seed variance | 91d3550, `analyst_agent` templates |
| **Plan A: gated biology weak-supervision selection** (literature markers → agreement → pick) | reported metric **+0.0082** over 12 DLPFC (K=7 **+0.0123**), K=5 auto-gated (zero harm); trap-rescue 151507 +0.091 / 151674 +0.039 | ef7940b/6449456/9753329, `agent_runtime/biology_markers.py` |

These are real, blind, leakage-free improvements the Agent applies — the core "optimize via data +
knowledge" capability. Plan A additionally **self-gates** (knows when its biology prior fits, via K).

## Track 2 — Leakage-controlled paradigm (no cheating)
- **Blind selection audited**: SDD candidate pool uses only observable data (platform, n_vars);
  grep-verified no dataset-name/id/"dlpfc"/GT reads in tool selection (gate_decision 13.0.3).
- **Reported metric is blind**: `core8_figures` reports the PAS/biology-selected column, GT only
  *scores* it; oracle-by-ARI surfaced separately, never used (test_core8_sdd_blind_metric_selection).
- **Self-correction of a leak**: F2 — the report once selected by GT-ARI; caught + fixed to blind
  (07b5017), 151676 inflated 0.513 → honest 0.463.
- **Pre-registration discipline**: Plan A decision rule fixed BEFORE 12-slice results
  (`biology_validation_PREREG.md`) — verdict followed the pre-committed rule, no post-hoc tuning.
- Leakage-control delta measured = 0 (blind vs leaky pick identical on the gate set) — no accuracy
  bought by leakage.

## Track 3 — Calibrated honesty (knows what it doesn't know)
- **Blind quality signal tracks accuracy where valid**: PAS vs ARI Spearman −0.771 (n=6 gate).
- **Quantified ceiling** (the honest boundary): generic GT-free signals (PAS/silhouette/marker/
  agreement) do NOT consistently track ARI across slices (sign flips); no blind criterion beats
  pas_min on average; even oracle seed-pick = 3/4 (151507 pool has no >SOTA seed)
  (`objective_study_findings.md`). → "universal beat" is provably unreachable blind.
- **Honest negative reporting**: Plan A's SOTA-best tradeoff recorded (trades 2 lucky beats for
  higher mean/robustness), not hidden. CCI reported BELOW red-line (0.40 vs median 0.464) with the
  recall diagnosis, not forced into parity. Confidence in reports reflects failures/fallbacks as low.

## Honest breadth scorecard (calibration anchor — match SOTA, never below median red-line)
| function | product (blind) | red-line (median) | status |
|---|---|---|---|
| SDD | 0.544 + Plan A gated-bio | 0.557 | ✅ ~match (upper-half) |
| cell_type | 0.834 / 0.829 (2 tissues) | 0.863 | ✅ ~match |
| deconv | — | 0.01–0.07 JSD | 🔴 blocked (GT download) |
| CCI | 0.40 F1 (151507) | 0.464 (S36B) / 0.49 (per-slice) | 🔴 below — recall gap, lever known |
| SVG / QC / pathway / GRN | runs honestly | (no real leaderboard) | coverage/qualitative only |

The thesis stands on SDD + cell_type matching SOTA + **honest disclosure of the deconv/CCI gaps**
— that disclosure IS the Track-3 calibration evidence, not a weakness.

## Open experiments / next levers (for when attended)
1. **CCI recall lever** (direct "Agent optimizes metric" target): 151507 SpaCCI tp7/fp0/fn21 →
   precision 1.0, recall 0.25. Re-run SpaCCI/CellPhoneDB with a **looser significance/q-value gate**
   (or broader LR→pathway mapping); if recall→~0.4 at similar precision, F1→~0.57 (>red-line).
   Needs a ~1h CPU re-run (raw predictions were in deleted outputs/); reboot-safer than GPU work.
2. **deconv**: fetch `Out_cell_ratio_1x.csv` (Google Drive, breadth_redline) → full JSD/RMSE.
3. **Plan A cross-tissue**: validate the biology lever on a second tissue with known markers
   (needs GPU/GraphST → checkpoint per slice; reboots correlate with GPU).
4. **⭐ Deployment "Wow" (NM decider)**: run the full Agent on a real no-GT dataset → a credible
   biological finding validated by orthogonal evidence. This demonstrates the *new capability*,
   not benchmark parity — the strongest NM argument.

## Positioning conclusion
Evidence today supports a solid **NatComms/Genome Biology** claim: autonomous blind multi-function
analysis that **matches SOTA where benchmarkable**, **autonomously improves methods** (Track 1),
**controls leakage** (Track 2), and is **calibrated/honest about its ceiling and gaps** (Track 3).
**Nature Methods** is reachable by adding the deployment "Wow" (#4) — a new capability, not a
leaderboard win.
