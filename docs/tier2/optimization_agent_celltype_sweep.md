# Cell_type config sweep — capability #1/#3 rich on a 2nd function (hypothalamic)

> STAMapper across reference-cap ladder [2000, 5000, 15000, 30000] (epochs=40 fixed). Blind signal selects;
> GT Accuracy scores only. Reference types: 12.

| ref_cap | true Acc | coverage | pred_entropy |
|--:|--:|--:|--:|
| 2000 | 0.5361 | 0.500 | 0.4292 |
| 5000 | 0.5105 | 0.583 | 0.3662 |
| 15000 | 0.6232 | 0.750 | 0.5294 |
| 30000 | 0.8139 | 0.917 | 0.7112 |

**Best config (oracle): ref=30000, Acc=0.8139**

- **coverage**: blind-picks ref=30000 → oracle-recovery **100.0%**, Spearman(signal,Acc)=**+0.80**
- **pred_entropy**: blind-picks ref=30000 → oracle-recovery **100.0%**, Spearman(signal,Acc)=**+1.00**

→ cell_type now has capability-#1 (oracle-recovery) + #3 (Spearman) like SDD, not just binary.
