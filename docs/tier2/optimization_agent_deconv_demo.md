# Optimization Agent — cross-function calibration probe (deconv / seqFISH+ DSTG)

> DSTG smoke(epochs=2) vs paper(epochs=200); blind signal = reconstruction residual (pred_props @ ref_signatures vs observed, GT-free). True metric = per-spot JSD vs GT (lower better).

| config (epochs) | true JSD ↓ | blind recon_residual ↓ |
|---|--:|--:|
| smoke (2) | 0.6642 | 0.5325 |
| paper (200) | 0.4844 | 0.5076 |

**Agent:** accepted **paper** (`blind_objective`); scores={'smoke': -0.5325, 'paper': -0.5076}.
- blind (recon_residual) prefers paper: True · true (JSD) better for paper: True (paper 0.4844 vs smoke 0.6642).
- **Self-acceptance VALIDATED** for the reconstruction-residual signal on deconv (single-dataset probe).
