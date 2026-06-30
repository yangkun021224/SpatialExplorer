# Evolution campaign — summary: "from automation to evolution" (rigorous, honest)

We tested the thesis that a blind agent can EVOLVE — improve its own tool selection / calibration from
accumulated no-GT experience, without GT ever deciding. Five experiments, leakage-free (GT only ever SCORES).
All on the local SDD benchmark goldmine (`data/datasets/SDD/{iSTBench,BenchmarkST,NAR2025,SDMBench}`, 271 h5ad
+ precomputed per-method ARI) plus the agent's own run19 runs — so most of it is fast, reproducible analysis.

## The four findings (and the honest verdict on "evolution")

### 1. Selection genuinely MATTERS — but the headroom is modest (E1+E2, 82 datasets, 3 suites)
Per-dataset oracle (pick the best method each time) beats the best single fixed method by a **consistent
0.06–0.08 ARI** across iSTBench (0.060), BenchmarkST (0.079), NAR2025 (0.070). No method wins everywhere.

### 2. ...but naive blind / experience selection does NOT capture it (E1)
On iSTBench (18 datasets × 12 methods), with the per-dataset oracle as the bar (mean ARI-regret):

| strategy | regret ↓ | note |
|---|---|---|
| **static** (robust default Banksy) | **0.060** | best |
| blind PAS (min-PAS, pure no-GT) | 0.204 | a single blind signal is weak |
| evolved kNN (fingerprint → neighbour's winner) | 0.135 | overfits noisy winners |
| evolved regret-aware (predict each method's ARI) | 0.097 | better accuracy (0.28 vs 0.22) but still loses on regret |
| evolved gated (override default only when confident) | 0.060 | **== static at every threshold** — can't justify overriding |

And on the agent's own run19 runs, the fully-blind PAS pick (0.818 acc) already beats a naive meta-selector
(0.727). **A robust default + the blind signal is near the practical ceiling; naive "evolution" is refuted.**
This validates the agent's existing blind design rather than replacing it.

### 3. The REAL evolution lever is the TOOLBOX, not the selector (E1)
Greedily growing the candidate pool: **1 → 7 methods captures the entire 0.06 ARI oracle headroom** (iSTBench;
holds in every suite). Winners are platform-specialists (MENDER→BaristaSeq, NicheCompass/Spado/CellCharter→
MERFISH/STARmap, GraphST/STAligner→DLPFC). So an evolving agent should **ADD platform-specialist tools as it
meets new platforms** — concrete, leakage-free, positive.

### 4. The agent can sense its own reliability BLIND → calibrated abstention (E3)
The blind PAS/CHAOS signal predicts a low-ARI ("bad") result at **AUROC 0.69** (above chance). So the
confidence labels have a real basis: the agent can't always pick the best tool, but it can KNOW when to lower
confidence / abstain.

### 5. Generalization to a new platform (E4 — MERFISH, in progress)
Running the agent's blind SDD on held-out MERFISH brain sections (not in run19) to test whether blind selection
generalizes beyond DLPFC/Visium. (Results appended on completion.)

## The honest "evolution" verdict
**Evolution = a growing TOOLBOX + calibrated robust selection — NOT naive per-dataset meta-learning.** The
selection problem resists naive improvement (a robust default is near-optimal), but (a) selection matters, (b)
the toolbox is the actionable lever (+0.06 ARI to oracle), and (c) the blind signal supports calibrated
honesty (AUROC 0.69). Reported with no result-gaming — the negative (naive evolution fails) and the positives
(toolbox + calibration) together strengthen the paper's credibility and define what real evolution requires.

Artifacts: `outputs/evolution_campaign/`, `scripts/evolution/`, docs `E1_evolution.md` / `E3_calibration.md`.
