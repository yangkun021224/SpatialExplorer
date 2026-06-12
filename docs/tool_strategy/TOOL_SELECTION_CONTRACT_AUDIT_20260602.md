# Tool Selection Contract Audit

更新时间：2026-06-02

This audit verifies that real DataProfiler-backed `tool_selection_report` JSON artifacts can be parsed into a small Planner-facing contract. It does not execute tools and does not alter runtime Planner behavior.

| dataset | SDD top1 | SDD top3 | scout-like recommendations |
|---|---|---|---:|
| `sdmbench_09_151673` | `graphst` | `graphst ; banksy ; stagate` | 5 |
| `benchmarkst_mvc` | `banksy` | `banksy ; bass ; graphst` | 5 |
| `istbench_starmap` | `banksy` | `banksy ; bass ; graphst` | 5 |
| `benchmarkst_mhypo_0_04` | `banksy` | `banksy ; adept ; bass` | 5 |

## Planner Summary Preview

```text
ToolSelectionReport
- dataset=sdmbench_09_151673
- schema=tool_selection_report.dry_run.v1
- spatial_domain_detection: ready -> graphst(11.64), banksy(11.48), stagate(10.86)
- svg_detection: ready -> hotspotsc(7), sepal(7), somde(7)
- pathway_enrichment: ready -> clusterprofiler(7), gseapy(7)

ToolSelectionReport
- dataset=benchmarkst_mvc
- schema=tool_selection_report.dry_run.v1
- spatial_domain_detection: ready -> banksy(11.48), bass(10.1828), graphst(9.64)
- svg_detection: ready -> hotspotsc(7), sepal(7), somde(7)
- pathway_enrichment: ready -> clusterprofiler(7), gseapy(7)

ToolSelectionReport
- dataset=istbench_starmap
- schema=tool_selection_report.dry_run.v1
- spatial_domain_detection: ready -> banksy(11.48), bass(10.1828), graphst(9.64)
- svg_detection: ready -> hotspotsc(7), sepal(7), somde(7)
- pathway_enrichment: ready -> clusterprofiler(7), gseapy(7)

ToolSelectionReport
- dataset=benchmarkst_mhypo_0_04
- schema=tool_selection_report.dry_run.v1
- spatial_domain_detection: ready -> banksy(11.48), adept(10.338), bass(10.1828)
- svg_detection: ready -> hotspotsc(7), sepal(7), somde(7)
- pathway_enrichment: ready -> clusterprofiler(7), gseapy(7)
```

## Interpretation

- The contract layer accepts the current dry-run schema version only: `tool_selection_report.dry_run.v1`.
- It exposes top tool IDs and scout-like recommendation dictionaries, but still requires an explicit Planner integration step before runtime use.
- Blocked or review-only function reports are not exported as automatic recommendations.
