# Tool Capability Manual Review

更新时间：2026-06-02

## 目的

本文档记录 `tool_capability_matrix.csv` 中 `needs_manual_review=true` 工具的审核结果和后续处理原则。

首版矩阵生成后，manual review 有 35 行。复查后做了两项科学化修正：

1. `availability_status_not_verified_linux` 只作为 failure risk 记录，不再自动触发 `needs_manual_review=true`。用户已明确这些工具环境问题可解决，当前主要风险是工具选择和输入合同，而不是环境可用性。
2. 增加更具体的输入合同字段：
   - `requires_velocity_layers`
   - `requires_prior_network`
   - `requires_genomic_positions`
   - `requires_histology_tiles`

修正后：

- manual review: `35 -> 29`
- 矩阵质量门仍全 PASS：139 行、139 唯一 tool id、0 个空 output contract。

## Removed From Manual Review

这些工具不再因为环境/availability 状态本身进入 manual review，但仍保留 failure risk 和 notes：

| tool_id | category | reason |
|---|---|---|
| `cellchat` | cell_communication | capability clear; environment/R route risk is not a selection-science blocker |
| `giotto` | core_framework | infrastructure/tool-suite status; environment risk only |
| `cytospace` | deconvolution | reference requirement is explicit and encoded |
| `rctd` | deconvolution | reference requirement is explicit and encoded |
| `spacedeconv` | deconvolution | environment/status risk only |
| `spagcn` | spatial_domain_detection | H&E image requirement now explicit; environment/status risk only |

Important: removing manual review does not mean these tools should always run. It means hard filters and output contracts are sufficient to decide ordinary eligibility.

## Remaining Manual Review Set

29 tools remain marked `needs_manual_review=true` because they need task-specific scientific checks before runtime integration.

### CNV Analysis

Tools:

- `copykat`
- `infercnvpy`
- `numbat`
- `scevan`

Why manual:

- Requires cancer/tumor context or explicit CNV task.
- Often needs genomic positions, reference/normal cells, allele/phasing assumptions, or R bridge assumptions.
- Should not trigger from generic spatial clustering or annotation tasks.

Hard-filter additions:

- `requires_cancer_context=true`
- `infercnvpy`: `requires_genomic_positions=true`, `requires_cell_type_labels=true`
- `numbat`: `requires_genomic_positions=true`

Future selection rule:

```text
Allow only when task explicitly asks CNV/tumor subclone/genomic alteration OR dataset metadata indicates tumor CNV objective.
```

### Deep Learning / Specialized Spatial Models

Tools:

- `cellcharter`
- `cellnest`
- `ficture`
- `scvi_tools`

Why manual:

- GPU/deep-learning sensitive.
- Output varies by model objective; not every output is a final biological result.
- May require specialized data resolution or model-specific preprocessing.

Future selection rule:

```text
Use only when deterministic/statistical tools are insufficient, or when the task explicitly requests model-based embedding, factorization, or deep representation learning.
```

### Gene Network

Tools:

- `celloracle`
- `deeplinc`
- `dictys`
- `pyscenic`

Why manual:

- Requires regulatory/network assumptions.
- Often needs prior TF resources, motif databases, perturbation context, or careful interpretation.
- Should not run as default downstream after SDD.

Hard-filter additions:

- `requires_prior_network=true` for `celloracle`, `deeplinc`, `dictys`, `pyscenic`

Future selection rule:

```text
Allow only when the task asks for GRN/regulon/TF activity/perturbation, or Report Agent needs supporting regulatory evidence and inputs are sufficient.
```

### Regulatory Analysis

Tools:

- `decoupler`
- `scenicplus`

Why manual:

- Requires prior networks or multi-omic/regulon assumptions.
- `decoupler` can be a lighter pathway/regulatory activity tool, but still needs clear resource provenance.
- `SCENIC+` requires stronger multi-omic assumptions.

Hard-filter additions:

- `requires_prior_network=true`

Future selection rule:

```text
Use only when upstream gene signatures or expression matrix plus regulator/pathway resources are available. Mark results as regulatory activity estimates, not direct causal proof.
```

### Trajectory Analysis

Tools:

- `cellrank`
- `monocle3`
- `scfates`
- `scvelo`
- `slingshot`

Why manual:

- Requires temporal, lineage, velocity, or pseudotime assumptions.
- Spatial location alone does not imply trajectory.
- `scvelo` specifically requires spliced/unspliced layers.

Hard-filter additions:

- `scvelo`: `requires_velocity_layers=true`

Future selection rule:

```text
Allow only when task explicitly asks trajectory/pseudotime/fate/velocity OR dataset metadata supports temporal/lineage interpretation.
```

### WSI / Histology Foundation Models

Tools:

- `bento`
- `fm_conch_v1_5`
- `fm_h_optimus_0`
- `fm_hibou_l`
- `fm_lazyslide`
- `fm_loki`
- `fm_plip`
- `fm_titan`
- `fm_uni2h`
- `fm_virchow2`

Why manual:

- Requires H&E/image availability, tile extraction, image-coordinate alignment, and model-specific feature interpretation.
- Foundation-model embeddings are supporting morphology evidence unless a downstream contract converts them into a validated result.
- Prediction Rendering Agent may use image outputs, but cannot let them invent scientific conclusions.

Hard-filter additions:

- `requires_image=true`
- `requires_he_image=true`
- `requires_histology_tiles=true`

Future selection rule:

```text
Use only when image is available and coordinate/image alignment is known or explicitly not required. Treat output as morphology/image evidence unless validated downstream.
```

## Tools With Newly Clarified Input Contracts

| tool_id | clarified field |
|---|---|
| `spagcn` | `requires_image=true`, `requires_he_image=true` |
| `scvelo` | `requires_velocity_layers=true` |
| `infercnvpy` | `requires_genomic_positions=true`, `requires_cell_type_labels=true` |
| `numbat` | `requires_genomic_positions=true` |
| `decoupler` | `requires_prior_network=true` |
| `pyscenic` | `requires_prior_network=true` |
| `scenicplus` | `requires_prior_network=true` |
| `celloracle` | `requires_prior_network=true` |
| `deeplinc` | `requires_prior_network=true` |
| `dictys` | `requires_prior_network=true` |
| all WSI/FM tools | `requires_histology_tiles=true` |

## Next Actions

1. Keep this matrix as documentation/review layer only.
2. Add matching fields to future `data_profile.json`:
   - `has_velocity_layers`
   - `has_prior_network`
   - `has_genomic_positions`
   - `has_histology_tiles`
   - `has_cancer_context`
3. Implement hard filters only after representative datasets still pass current workflows.
4. Prioritize runtime integration for lower-risk functions first:
   - spatial_domain_detection
   - svg_detection
   - pathway_enrichment
   - cell_communication proxy
5. Delay CNV, trajectory, WSI/FM, and full GRN/regulatory runtime selection until their input contracts are validated.
