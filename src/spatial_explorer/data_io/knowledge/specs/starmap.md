# STARmap Standard Input Format Specification

## 1. Platform Overview
- Platform: STARmap (Spatially-resolved Transcript Amplicon Readout mapping, in situ sequencing)
- Resolution: single-cell (the loader records an effective 1 µm)
- Type: single-cell (targeted panel)
- Genome coverage: targeted panel (≈1,000 genes or fewer; one section used in this project has a 166-gene panel)
- Data source: the benchmark packages this project uses (e.g. BenchmarkST mPFC, SVG STARmap sections)

## 2. Required Files

| File | Format | Required? | Description |
|------|------|:-----:|------|
| `*.h5ad` | AnnData | ✅ | One file per section, or a directory whose first `*.h5ad` is read |

## 3. File Format Details
- `X`: expression (raw counts in some packages, pre-processed floats in others — the loader
  records which in `spatial_metadata['normalization_state']` and never rescales it)
- Coordinates: `obsm['spatial']`; when absent, the loader builds it from `obs['X']`/`obs['Y']`
  (or `obs['x']`/`obs['y']`)
- Ground truth (optional): the first of `obs['original_clusters']`, `obs['label']`,
  `obs['ground_truth']`, `obs['gt']`

## 4. Known Variants
- File names the loader recognises: contain `starmap`, `mpfc`, `by3` or `mvc`.

## 5. Coordinate System
- Kept in the package's native units (`coord_unit = "native"`), cast to float64. No flipping or scaling.

## 6. Post-Load adata Contract
- `obsm['spatial']`: float64, shape (n_cells, 2)
- `uns['spatial_metadata']`: `platform = "starmap"`, `resolution_um = 1.0`, `has_he = False`,
  `coord_unit = "native"`, `platform_version = "starmap_h5ad"`, plus `source_h5ad`,
  `ground_truth_col` and `normalization_state`
- `var_names` made unique

## 7. Expected Data Scale
- 1,000–10,000 cells per section; ≈1,000 genes or fewer

## 8. Platform-Specific Notes
- With a panel this small, HVG selection keeps every gene; tools that select a fixed number of
  top genes do nothing in that step.
- There is no H&E image.
