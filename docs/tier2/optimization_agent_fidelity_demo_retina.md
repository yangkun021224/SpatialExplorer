# Optimization Agent — fidelity self-acceptance demo (cell_type / retina)

> STAMapper smoke vs paper; GT-free blind signal (pred-vs-reference label-dist alignment, JS)
> drives the Agent. GT (celltype) only SCORES. Reference types: 11 · query scored: 10842.

| config | true Accuracy | blind js_align | coverage | #pred types |
|---|--:|--:|--:|--:|
| smoke | 0.6282 | 0.7715 | 0.364 | 4 |
| paper | 0.8753 | 0.7406 | 0.818 | 9 |

**Agent:** accepted **smoke** (`reverted_default`); scores={'smoke': 0.7715, 'paper': 0.7406}.
- blind prefers paper: False · true Acc higher for paper: True (paper 0.8753 vs smoke 0.6282, Δ=+0.2471).
- **Self-acceptance NOT validated**.
