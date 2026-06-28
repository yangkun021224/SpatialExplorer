# MERFISH Standard Input Format Specification

## 1. Platform Overview
- Platform: MERFISH (Multiplexed Error-Robust FISH)
- Resolution: single-cell (~1μm precision)
- Type: single-cell (targeted panel)
- Genome coverage: targeted panel (100-500 genes, 162 genes in this dataset)
- Data source: Moffitt et al. 2018 Science (hypothalamic preoptic region)

## 2. Required Files

| File | Format | Required? | Description |
|------|------|:-----:|------|
| `*_merfish_all_cells.csv` | CSV | ✅ | A single large CSV containing metadata + expression |

## 3. File Format Details

### 3.1 CSV Structure (Moffitt format)
- Format: standard CSV, comma-separated, UTF-8
- Row count: 1,027,849 (1 header + 1,027,848 cells)
- Column count: 170
- File size: 984 MB

### 3.2 Column Layout

**First 9 columns = metadata:**
| Column # | Column name | Type | Description |
|:----:|------|------|------|
| 1 | Cell_ID | string (UUID) | Unique cell identifier |
| 2 | Animal_ID | int | Animal number (1-12) |
| 3 | Animal_sex | string | "Female" / "Male" |
| 4 | Behavior | string | "Naive" / "Parenting" / ... |
| 5 | Bregma | float | Brain section position (mm) |
| 6 | Centroid_X | float | X coordinate (**microns**) |
| 7 | Centroid_Y | float | Y coordinate (**microns**) |
| 8 | Cell_class | string | Cell type (Ground Truth!) |
| 9 | Neuron_cluster_ID | string | Neuron subtype (fine-grained classification) |

**Columns 10-170 = gene expression:**
- 162 gene columns (Ace2, Adora2a, ..., Vgf)
- 5 Blank control columns (Blank_1 ~ Blank_5)
- Values: float (normalized expression, not raw counts)
- Range: 0 ~ ~60

### 3.3 Cell_class Unique Values (Ground Truth)
```
Ambiguous, Astrocyte, Endothelial 1/2/3, Ependymal,
Excitatory, Inhibitory, Microglia, OD Immature 1/2,
OD Mature 1/2/3/4, Pericytes
```
16 classes in total

### 3.4 Example Row
```csv
Cell_ID,Animal_ID,Animal_sex,Behavior,Bregma,Centroid_X,Centroid_Y,Cell_class,Neuron_cluster_ID,Ace2,...
6749ccb4-...,1,Female,Naive,0.26,-3211.56,2608.54,Astrocyte,,0,1.638,...
```

## 4. Known Variants

| Variant | Difference | Handling |
|------|------|---------|
| Moffitt format (this dataset) | Single CSV, metadata + expression mixed | Split by column number |
| Vizgen MERSCOPE format | Multiple files: cell_by_gene.csv + cell_metadata.csv | Read separately, then merge |
| Allen Institute MERFISH | Pre-built h5ad | Use read_h5ad directly |

## 5. Coordinate System

- Centroid_X, Centroid_Y are **already in microns** (no conversion needed)
- Coordinate range: x=[-4500, 4000], y=[-1500, 8500] (includes negative values!)
- bbox: ~8,486 × 9,972 μm
- Note: coordinates may include negative values (offsets relative to a reference point)

## 6. Post-Load adata Contract

- `adata.X`: shape=(n_cells, 161), sparse CSR, float32 (after removing the Blank columns)
- `adata.obsm['spatial']`: shape=(n_cells, 2), float64, unit=μm
- `adata.obs`: Cell_ID, Animal_ID, Animal_sex, Behavior, Bregma, Cell_class, Neuron_cluster_ID
- `adata.uns['spatial_metadata']`: {platform: "merfish", resolution_um: 1.0, has_he: false}
- Ground truth: `adata.obs['Cell_class']` (16 classes)

## 7. Expected Data Scale

| Metric | This dataset (actual) | Typical MERFISH range |
|------|-------------|-----------------|
| n_obs | 1,027,848 | 50,000-2,000,000 |
| n_vars | 161 (after removing Blank) | 100-500 |
| sparsity | 63.2% | 40-70% (much lower than Visium!) |
| bbox (μm) | 8,486 × 9,972 | 5,000-15,000 |
| median_umi | NaN (normalized data) | N/A |
| File size | 984 MB | 200MB-2GB |

## 8. Platform-Specific Notes

- **162-gene targeted panel → do NOT perform HVG selection!** Use all genes directly
- **Expression values are normalized (not raw counts)** → do not apply normalize_total / log1p again
- **1M cells → subsampling is required** (default 200k), otherwise Moran's I computation runs out of memory
- **Blank_1~5 are control probes** → remove them from the expression matrix; they do not participate in analysis
- **Cell_class is ground truth** → usable for ARI evaluation
- **Multiple animals / conditions** → Animal_ID + Behavior support batch/condition analysis
- **Bregma is the section position** → different Bregma values represent different brain-region section planes
- **Coordinates include negative values** → normal (relative coordinates), do not filter
- **median_umi = NaN** → because the data is already normalized, not raw counts
- No H&E image → VLM not available
