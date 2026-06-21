# Optimization Agent — fidelity self-acceptance demo (cell_type / hypo)

> STAMapper smoke vs paper; GT-free blind signal (pred-vs-reference label-dist alignment, JS)
> drives the Agent. GT (celltype) only SCORES. Reference types: 12 · query scored: 20000.

| config | true Accuracy | blind js_align | coverage | #pred types |
|---|--:|--:|--:|--:|
| smoke | 0.4547 | 0.5495 | 0.250 | 3 |
| paper | 0.8792 | 0.7112 | 0.917 | 11 |

**Agent:** accepted **paper** (`blind_objective`); scores={'smoke': 0.5495, 'paper': 0.7112}.
- blind prefers paper: True · true Acc higher for paper: True (paper 0.8792 vs smoke 0.4547, Δ=+0.4244).
- **Self-acceptance VALIDATED**.
