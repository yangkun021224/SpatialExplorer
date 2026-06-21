# Cell_type blind-signal calibration (capability #3) — which signal generalizes?

> A trustworthy self-acceptance signal must prefer the TRUE-better config (paper, higher
> Accuracy on both: {'hypo': True, 'retina': True}) on BOTH datasets. Default=smoke; Agent accepts paper only if the
> blind signal beats default by margin. GT (Accuracy) defines 'better'; the decision is blind.

| signal | dataset | smoke | paper | Agent pick | prefers true-better? |
|---|---|--:|--:|---|:--:|
| coverage | hypo | 0.2500 | 0.9170 | paper | ✅ |
| coverage | retina | 0.3640 | 0.8180 | paper | ✅ |
| js_align | hypo | 0.5495 | 0.7112 | paper | ✅ |
| js_align | retina | 0.7715 | 0.7406 | smoke | ❌ |
| pred_entropy | hypo | 0.1278 | 0.6893 | paper | ✅ |
| pred_entropy | retina | 0.5072 | 0.6547 | paper | ✅ |

## Verdict
- **coverage**: CALIBRATED (accepts paper on both → trustworthy)
- **js_align**: NOT calibrated (fails on ≥1 dataset → do NOT deploy)
- **pred_entropy**: CALIBRATED (accepts paper on both → trustworthy)

**Recommended cell_type self-acceptance signal(s): ['coverage', 'pred_entropy']**.

Method note: this is the capability-#3 discipline — candidate blind signals are validated
cross-dataset against GT OFFLINE, then frozen; only a calibrated signal is trusted at run time.
`js_align` looked fine on hypo alone but fails retina (Goodhart-style) — exactly why single-
dataset validation is insufficient. The framework stays safe regardless (revert-to-default).
