# Stereo-seq Standard Input Format Specification

## 1. Platform Overview
- Platform: Stereo-seq (BGI, DNA Nanoball)
- Resolution: 0.5μm (subcellular, but usually binned to cell-level)
- Type: bin-level / cell-level (depends on preprocessing)
- Genome coverage: whole transcriptome (~25,000-30,000 genes)
- Data source: MOSTA (Mouse Organogenesis Spatiotemporal Atlas, Chen et al. 2022 Cell)

## 2. Required Files

| File | Format | Required? | Description |
|------|------|:-----:|------|
| `*.MOSTA.h5ad` or `*.h5ad` | HDF5 (AnnData) | ✅ | Pre-built AnnData (may be very large) |

Note: Stereo-seq raw data is in `.gef` / `.gem` format (requires StereoPy), but public datasets usually provide a pre-built h5ad.

## 3. File Format Details

### 3.1 h5ad Internal Structure (verified)
- Format: standard AnnData HDF5
- `X`: sparse CSR matrix, shape (155,741 cells × 28,579 genes)
- `obs` columns (~500 columns in total):
  - `annotation`: category, 23 classes (Ground Truth! organ/tissue type)
  - `n_genes_by_counts`, `total_counts`, `log1p_*`: QC metrics
  - `Regulon - *`: ~450 SCENIC regulon activity scores (float64)
  - `Module_1` ~ `Module_32`: gene module scores (float64)
  - `pct_counts_in_top_*`: QC metrics
- `obsm['spatial']`: shape (155,741, 2), float64
- `uns`: only `annotation_colors`

### 3.2 Coordinate System (verified)
- `obsm['spatial']` is present ✅
- X range: [-529, -183] (span of 346 units)
- Y range: [105, 673] (span of 568 units)
- **Unit: NOT the raw 0.5μm DNB coordinates!** Already binned/scaled
- Inference: E16.5 embryo ~15mm, 568 units → ~26 μm/unit
- **Handling strategy: use the raw coordinate values directly, no additional scaling**
  (the coordinates are already in some normalized spatial unit; downstream spatial_neighbors adapts automatically)

### 3.3 annotation (Ground Truth)
23 organ/tissue categories:
```
Adrenal gland, Blood vessel, Bone, Brain, Cartilage,
Cartilage primordium, Cavity, Choroid plexus, Connective tissue,
Epidermis, GI tract, Heart, Jaw and tooth, Kidney, Liver,
Lung, Meninges, Mucosal epithelium, Muscle, Olfactory epithelium, ...
```

## 4. Known Variants

| Variant | Difference | Handling |
|------|------|---------|
| MOSTA h5ad (this dataset) | Pre-built, includes annotation | Use read_h5ad directly |
| StereoPy .gef format | BGI raw format | Requires the StereoPy library (optional dependency) |
| Bin-level h5ad | Already aggregated by bin | Use directly |
| Cell-level h5ad | Cell segmentation applied | Use directly |

## 5. Coordinate System

- Coordinates are already in `obsm['spatial']` ✅
- Range: X=[-529, -183], Y=[105, 673]
- Unit: scaled spatial units (~26 μm/unit, not the raw 0.5μm DNB)
- **No additional scaling needed** — use directly
- Includes negative values (X axis) — normal, do not filter

## 6. Post-Load adata Contract

- `adata.X`: shape=(n_cells, n_genes), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(n_cells, 2), float64, unit=μm
- `adata.obs`: annotation (if present), other metadata
- `adata.uns['spatial_metadata']`: {platform: "stereo_seq", resolution_um: 0.5, has_he: false}

## 7. Expected Data Scale

| Metric | This dataset (E16.5 E1S3) actual |
|------|---------------------------|
| n_obs | 155,741 |
| n_vars | 28,579 |
| sparsity | >95% (sparse CSR) |
| File size | 5.3 GB (because obs has ~500 float64 columns) |
| Memory requirement (backed) | ~2 GB |
| Memory requirement (full) | ~8 GB |
| annotation class count | 23 (organ/tissue) |
| coord range | 346 × 568 units |

## 8. Platform-Specific Notes

- **155k cells do NOT need subsampling!** (the earlier assumption of millions was wrong)
- The 5.3GB file size is because obs has ~500 Regulon/Module score columns, not because of a large cell count
- After loading with `backed='r'`, just call `.to_memory()` (155k cells fit in memory)
- **Coordinates need no scaling** — they are already processed spatial units, use directly
- **Coordinates include negative values** (X axis [-529, -183]) — normal, do not filter
- The `annotation` column is ground truth (23 organ/tissue classes)
- Whole transcriptome (28,579 genes) → HVG selection is possible
- No H&E image → VLM not available
- The Regulon/Module columns in obs are precomputed SCENIC results and can be ignored during analysis
- `uns` contains only `annotation_colors`, no spatial_metadata → the loader must inject it
- Species: mouse (gene names are Title case: Ace2, Foxp2, etc.)
