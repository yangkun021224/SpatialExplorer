# Phase 24 · P2.5 — Optimization Agent: results & thesis synthesis

> Self-approved + executed under the 2026-06-21 10h autonomous mandate. Ties P1 (audit) → P2
> (fidelity resolver) → P2.5 (optimization Agent) into the product's headline thesis. User to review.
> Authoritative design: `docs/superpowers/specs/2026-06-21-optimization-agent-design.md`.

## The thesis — three BLIND capabilities (no GT, no leaderboard at run time)
The product is an autonomous agent that, on unfamiliar data, **(1) selects the right tool**,
**(2) adapts its config and self-accepts the result**, and **(3) knows how well it did** — all blind.
GT is used only OFFLINE, once, to calibrate/freeze blind signals, then never again. Honest claim:
**match SOTA via blind selection; improve where headroom exists; provably safe where it doesn't.**

## Capability #1 — blind tool selection (established before this session)
Blind PAS + data-feature selection picks the SOTA-level tool for each function (graphst/banksy/
stamapper/spatialdwls/commot). Evidence: `docs/tier2/benchmark_9_datasets.md` (1 nominal beat +
3 matches + competitive elsewhere; "reproducing GraphST by running GraphST is a MATCH").

## Capability #2 — adaptive config + self-acceptance (NEW this session)
**The optimization Agent** (`src/spatial_explorer/agent_runtime/optimization_agent.py`, pure function,
8 TDD tests): for a small mechanistic `{tool × config}` candidate set with GT-free signals, it applies
a **veto gate** (implausible K / collapsed domains) → a **calibrated objective** → and **accepts a
deviation from the default only if it beats it by a margin, else reverts to default (zero downside)** —
logging every decision (the calibration trail). The 4 iron rules (blind-only / small mechanistic search /
margin-accept / full provenance) are enforced by construction.

**S3 — SDD control (no headroom → must stay safe).** `docs/tier2/optimization_agent_sdd_report.md`.
Replayed over the real 12-slice DLPFC objective study (objective=PAS-min, margin 0.02):

| metric | value |
|---|---|
| slices reverted to default | **12 / 12** |
| Agent mean ARI | **0.5685** (== pas_min; zero downside) |
| oracle (GT-cheat) mean ARI | 0.5930 |
| beat SOTA (anchored) | 3 / 6 |

→ The Agent correctly **reverts everywhere** — SDD seed/signal selection is ceiling-locked (Capability #3),
so the optimizer adds **safety**, not regression. This is the control case.

**S4 — cell_type (proven headroom → self-acceptance should improve).**
`docs/tier2/optimization_agent_fidelity_demo_hypo.md` (MERFISH hypothalamic, STAMapper, full 20k query):

| config | true Accuracy | blind js_align | coverage | #pred types |
|---|--:|--:|--:|--:|
| smoke (ref5k/ep20) | 0.4547 | 0.5495 | 0.25 | 3 (mode-collapse) |
| paper (ref30k/ep60) | **0.8792** | **0.7112** | 0.92 | 11 |

→ The **GT-free** signal (predicted-vs-reference label-distribution alignment) prefers `paper` by
0.16 > margin 0.05; the Agent **blindly accepted `paper`**, which is **+0.4244 true Accuracy** higher.
Self-acceptance selects the better config without seeing GT.

**Robustness / generalization (in progress this session):**
- _retina (2nd cell_type tissue/panel): running — `docs/tier2/optimization_agent_fidelity_demo_retina.md`._
- _deconv (2nd FUNCTION; DSTG epochs, reconstruction-residual signal; GT proportions available at
  `data/datasets/Deconvolution/seqfish_blind/seqfish_gt_proportions.csv`): candidate next._

## Capability #3 — calibration & honesty (S1, this session)
Re-ran `scripts/tier2_objective_analyze.py` over the 12-slice study: per-signal Spearman vs ARI —
**emb_sil +0.769 (best), balance +0.516, agree +0.384, pas ≈ −0.05** (PAS pools to ~0 because it
sign-flips per slice = Goodhart). Yet **selecting by PAS-min already gives mean ARI 0.5685 ≈ oracle
0.5930**, and **no blind signal/composite beats it**. So we *honestly* report the SDD blind-selection
**ceiling** rather than overclaiming — and the optimization Agent is built to respect it (revert).

## Relationship to P1/P2
- **P1 audit** (`phase24_p1_fidelity_audit.md`): tool-by-tool actual-vs-paper config; SDD already full;
  deconv/cell_type/CCI under-tuned; `--benchmark` lifts caps not epochs.
- **P2 resolver** (`fidelity_resolver.py`): makes paper-config the **size-gated deployment default**
  (static rule). 
- **P2.5 optimization Agent**: adds the **verified-adaptive + self-accepting + calibrated** layer on
  top — it can *try* a config and keep it only if a blind signal confirms improvement, else revert.
  S4 is exactly this on the fidelity axis (smoke=default, paper=candidate, blind signal → accept paper).

## Honest boundaries (carry into the paper)
- SDD improvement is **ceiling-bound** (triple-confirmed). The Agent's SDD value is safety, not gain.
- The cell_type blind signal (label-dist alignment) is a **sensible heuristic, single-dataset existence
  proof** here — a full multi-dataset calibration (like SDD's SDMBench-validated PAS) is future work.
- GT is used only offline to calibrate/freeze; at run time the Agent is 100% blind. No per-dataset peeking.

## Reproduce
- SDD: `python scripts/optimization_agent_sdd_report.py`
- cell_type: `PYTHONPATH=src python scripts/optimization_agent_fidelity_demo.py --dataset {hypo,retina}`
- core: `pytest tests/test_optimization_agent.py` (8) · resolver: `tests/test_fidelity_resolver.py` (11)
