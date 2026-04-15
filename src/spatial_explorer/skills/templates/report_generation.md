---
name: Report Generation
category: report_generation
tools: [scanpy, matplotlib]
---
## Overview
Generate a comprehensive analysis report summarizing all findings, figures, and biological interpretations from the spatial transcriptomics analysis.

## Workflow
1. **Collect findings** — Gather all analysis results, figures, and interpretations from previous steps
2. **Executive summary** — Write 1-paragraph overview of key findings
3. **Methods section** — Document tools used, parameters, and data processing steps
4. **Results compilation** — Organize findings by analysis scale (domains → characterization → communication → integration)
5. **Figure panel** — Create composite figure panels for publication
6. **Biological narrative** — Synthesize findings into coherent biological story

## Key Considerations
- Follow the 4-scale structure: domain discovery → characterization → communication → integration
- Include both positive findings and negative results
- Reference specific genes, cell types, and spatial patterns
- Highlight novel or unexpected findings

## Output Files
| File | Description |
|------|-------------|
| report.html | Full HTML report with embedded figures |
| summary.json | Machine-readable findings summary |
| figure_panel.png | Composite publication-ready figure |
