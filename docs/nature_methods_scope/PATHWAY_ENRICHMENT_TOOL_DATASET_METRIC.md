# Pathway Enrichment: Tools, Resources, Metrics

更新时间：2026-06-02

## Current Project Coverage

Existing tools/resources in `tools.json`:

| tool/resource | status |
|---|---|
| `clusterprofiler` | present |
| `gseapy` | present |
| `decoupler` | present |
| `api_kegg` | present |
| `api_reactome` | present |
| `api_wikipathways` | present |
| `api_string` | present |
| `omnipath` | present |

Current gap: pathway analysis is not just tool execution. It needs standard gene-set resources, input evidence from SVG/DE/domain markers, and stable output contracts.

## Tools / Resources To Collect / Add

| Tool/resource | Priority | Why it matters | Required inputs | Expected output contract |
|---|---|---|---|---|
| `fgsea` | P0 | fast preranked GSEA standard | ranked gene list | pathway NES/FDR table |
| `GSVA` / `ssGSEA` | P0 | sample/domain-level pathway activity | expression matrix, gene sets | pathway score matrix |
| `MSigDB/GSEA official` | P0 | standard gene set source | gene list/ranked genes | pathway table |
| `Enrichr` | P0 | widely used enrichment database/API | gene list | enrichment table |
| `WebGestalt` | P1 | common web/API enrichment route | gene list | enrichment table |
| `PROGENy` | P1 | pathway activity inference | expression/signatures | pathway activity scores |
| `DoRothEA` | P1 | TF activity resource | expression/signatures | TF activity scores |
| `EnrichMap` | P1 | spatial enrichment visualization | enriched pathways + spatial data | enrichment map/figure |
| `simplifyEnrichment` | P1 | enrichment clustering/visualization | enrichment table | grouped pathway terms |

## Papers / Resources To Track

| Source | Link | Use |
|---|---|---|
| decoupler spatial Visium tutorial | https://decoupler.readthedocs.io/en/stable/notebooks/spatial/rna_visium.html | pathway/regulatory activity in spatial data |
| GSEApy documentation | https://gseapy.com/ | Python enrichment/GSEA route |
| EnrichMap repository | https://github.com/secrierlab/EnrichMap | spatial transcriptomics enrichment visualization |
| MSigDB/GSEA | https://www.gsea-msigdb.org/ | standard gene set source |
| Enrichr | https://maayanlab.cloud/Enrichr/ | enrichment resource/API |

## Dataset / Input Types Needed

| Input type | Required evidence | Notes |
|---|---|---|
| SDD domain labels + DE genes | domain labels, marker/DE table | most direct pipeline after SDD |
| SVG ranked genes | ranked SVG table | spatial gene programs |
| known tissue pathway biology | known pathways/markers | biological validation |
| perturbation/spatial disease datasets | condition labels | pathway recovery evidence |

## Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| known pathway recovery | biological evidence | compare expected tissue/disease pathways |
| NES/FDR consistency | statistical evidence | stable across tools/gene sets |
| top-k pathway overlap | benchmark/proxy | compare with paper-reported pathways |
| domain-pathway spatial consistency | non-GT evidence | pathway activity should align with spatial domains |
| resource provenance completeness | audit metric | every pathway result needs gene-set source |

## Agent Contract

Input features required:

- `has_ranked_gene_table=true` or `has_domain_marker_table=true`
- gene set resource available
- organism mapping known

Output contract:

```json
{
  "schema_version": "pathway_enrichment_result.v1",
  "pathways": [
    {
      "term": "string",
      "source": "MSigDB|KEGG|Reactome|WikiPathways|GO|other",
      "score": 0.0,
      "p_value": 0.0,
      "fdr": 0.0,
      "input_gene_set": "svg|domain_de|marker_table",
      "tool_id": "string"
    }
  ]
}
```

Implementation priority:

```text
GSEApy/Enrichr + clusterProfiler/fgsea first; decoupler pathway activity second.
```
