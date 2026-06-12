# Cell Communication: Tools, Datasets, Metrics

更新时间：2026-06-02

## Current Project Coverage

Existing tools in `tools.json`:

| tool | status |
|---|---|
| `cellchat` | present |
| `cellphonedb` | present |
| `commot` | present |
| `instant` | present |
| `liana` | present |
| `nichenetr` | present |
| `spatialdm` | present |
| `mistyr` | supporting spatial interaction |
| `cellnest` | present as deep learning/spatial interaction-adjacent tool |

Current gap: several recent spatial CCI benchmark tools are missing.

## Tools to Collect / Add

| Tool | Priority | Why it matters | Required inputs | Expected output contract |
|---|---|---|---|---|
| `SpaTalk` | P0 | spatial CCI benchmark tool | expression, cell type/domain labels, coordinates | LR interaction table |
| `SpaCCI` | P0 | benchmarked spatial CCI tool | expression, cell labels, coordinates | interaction table/network |
| `SCOTIA` | P0 | benchmarked spatial CCI tool | expression, spatial/cell labels | interaction table |
| `NicheDE` | P0 | differential niche interaction method | expression, cell labels, neighborhoods | niche/interaction evidence |
| `NATMI` | P1 | established LR communication baseline | expression, cell type labels | LR pair table |
| `ICELLNET` | P1 | established communication database/tool | expression, cell type labels | interaction scores |
| `stMLnet` | P1 | spatial LR/network tool | expression, spatial labels | LR/network table |
| `CellPhoneDB v5` | P1 | updated version of existing CellPhoneDB route | expression, cell labels | LR table |

## Papers / Benchmarks To Track

| Source | Link | Use |
|---|---|---|
| Spatial CCI benchmark, Genome Biology 2026 | https://link.springer.com/article/10.1186/s13059-026-04063-5 | benchmarked CCI tool list and metrics |
| CellNEST, Nature Methods 2025 | https://www.nature.com/articles/s41592-025-02721-3 | modern spatial CCI/deep tool |
| COMMOT, Nature Communications 2022 | https://www.nature.com/articles/s41467-022-32111-8 | major spatial communication method |

## Dataset Types Needed

| Dataset type | Required evidence | Notes |
|---|---|---|
| cell-level spatial transcriptomics with cell type labels | labels, expression, coordinates | Xenium/CosMx/MERFISH style |
| domain-level ST after SDD/deconvolution | domain labels or cell-type proportions | proxy communication if no cell labels |
| perturbation or known ligand-receptor biology | known interactions | best validation evidence |
| synthetic/simulated CCI benchmark | known LR truth | best for precision/recall |

## Metrics / Evidence

| Metric | Type | Notes |
|---|---|---|
| LR pair precision/recall | GT/simulation | needs known interactions |
| pathway recovery | biological evidence | known signaling pathways in tissue |
| spatial neighborhood enrichment | non-GT evidence | interacting cell types should be spatially proximate |
| cross-tool consensus | non-GT evidence | supporting evidence only |
| literature-supported interactions | supporting evidence | use APIs/databases, not final proof |

## Agent Contract

Input features required:

- `has_expression_matrix=true`
- `has_spatial_coordinates=true`
- `has_cell_type_labels=true` or `has_domain_labels=true`
- ligand-receptor resource availability

Output contract:

```json
{
  "schema_version": "cell_communication_result.v1",
  "interactions": [
    {
      "sender": "string",
      "receiver": "string",
      "ligand": "string",
      "receptor": "string",
      "score": 0.0,
      "p_value": 0.0,
      "tool_id": "string",
      "evidence_type": "true_lr_inference|spatial_contact_proxy"
    }
  ]
}
```

Implementation priority:

```text
LIANA/CellPhoneDB/COMMOT/CellChat baseline first, then SpaTalk/SpaCCI/SCOTIA/NicheDE.
```
