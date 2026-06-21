# Optimization Agent — fidelity-axis self-acceptance demo (S4, cell_type / MERFISH hypothalamic)

> Two STAMapper configs along the fidelity axis; a GT-free blind signal (predicted-vs-reference
> label-distribution alignment, Jensen-Shannon) drives the optimization Agent. GT (celltype) only
> SCORES the blind decision. Single-dataset existence proof (cell_type signal calibration = future work).

Reference types: 12 · query cells scored: 20000

| config | true Accuracy (scored) | blind js_align | coverage | pred entropy | #pred types |
|---|--:|--:|--:|--:|--:|
| smoke | 0.4547 | 0.5495 | 0.250 | 0.1278 | 3 |
| paper | 0.8792 | 0.7112 | 0.917 | 0.6893 | 11 |

**Agent decision:** accepted **paper** (basis: `blind_objective`, reverted=False); scores={'smoke': 0.5495, 'paper': 0.7112}; vetoed={}.

## Verdict
- Blind signal (js_align) prefers **paper**: True.
- True accuracy higher for **paper**: True (paper 0.8792 vs smoke 0.4547, Δ=+0.4244).
- **Self-acceptance VALIDATED**: the Agent blindly selected the higher-accuracy config.

This is capability #2 (因材施教调参 + 自我验收) demonstrated where headroom exists, complementing
the SDD control case (S3) where the Agent correctly reverts to default (no headroom).
