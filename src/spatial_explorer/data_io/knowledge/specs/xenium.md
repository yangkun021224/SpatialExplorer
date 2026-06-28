# Xenium Standard Input Format Specification

## 1. Platform Overview
- Platform: 10x Genomics Xenium
- Resolution: single-cell (~1μm precision)
- Type: single-cell (targeted panel)
- Genome coverage: targeted panel (280-300 genes)
- Pixel size: 0.2125 μm/pixel (from experiment.xenium)

## 2. Required Files

| File | Format | Required? | Description |
|------|------|:-----:|------|
| `cell_feature_matrix.h5` | HDF5 (10x format) | ✅ | Expression matrix (cells × genes) |
| `cells.parquet` | Parquet | ✅ | Cell coordinates + morphology metrics |
| `experiment.xenium` | JSON | Optional | Experiment metadata (includes pixel_size) |
| `gene_panel.json` | JSON | Optional | Gene panel information |
| `transcripts.parquet` | Parquet | Optional | Single-molecule transcripts (1.3GB, usually not loaded) |
| `cell_boundaries.parquet` | Parquet | Optional | Cell boundary polygons |
| `nucleus_boundaries.parquet` | Parquet | Optional | Nucleus boundary polygons |
| `he_image.ome.tif` | OME-TIFF | Optional | H&E pyramid image (5.2GB) |
| `morphology_mip.ome.tif` | OME-TIFF | Optional | DAPI MIP image |

## 3. File Format Details

### 3.1 cell_feature_matrix.h5
- Format: standard 10x HDF5 (readable with `scanpy.read_10x_h5()`)
- Matrix orientation: cells × genes
- Values: integer raw counts (transcript counts per cell per gene)
- Gene count: 280 (predesigned panel) + possible custom add-on
- Cell count: 574,852 (IDC dataset)

### 3.2 cells.parquet
- Format: Apache Parquet (requires pyarrow)
- Column names (Xenium v1):
  - `cell_id`: string, unique cell identifier
  - `x_centroid`: float64, X coordinate (**unit: microns**)
  - `y_centroid`: float64, Y coordinate (**unit: microns**)
  - `transcript_counts`: int, total transcript count
  - `control_probe_counts`: int, control probe counts
  - `control_codeword_counts`: int, control codeword counts
  - `total_counts`: int, total counts
  - `cell_area`: float, cell area (μm²)
  - `nucleus_area`: float, nucleus area (μm²)

### 3.3 experiment.xenium
```json
{
    "num_cells": 574852,
    "transcripts_per_cell": 105.0,
    "pixel_size": 0.2125,
    "panel_num_targets_predesigned": 280,
    "panel_num_targets_custom": 0,
    "panel_organism": "Human",
    "panel_tissue_type": "Breast"
}
```

### 3.4 gene_panel.json
- Structure: `{"metadata": {...}, "payload": {"targets": [...]}}`
- Each target: `{"type": {"data": {"id": "ENSG...", "name": "GENE_SYMBOL"}}, ...}`
- Total targets: 300 (280 predesigned + 20 control/negative)

## 4. Known Variants

| Variant | Difference | Handling |
|------|------|---------|
| Xenium v1 vs v2 | v2 may have different column names | Check cell_id/Cell_ID variants |
| With/without H&E | Some runs have no he_image.ome.tif | has_he=False |
| Custom panel | panel_num_targets_custom > 0 | Gene count may be > 300 |

## 5. Coordinate System

- **The coordinates in cells.parquet are already in microns** (no conversion needed!)
- Coordinate range (IDC): x=[0, 9647], y=[0, 10806] μm
- pixel_size=0.2125 μm/pixel is used only for image coordinate conversion; it does not affect cells.parquet

## 6. Post-Load adata Contract

- `adata.X`: shape=(n_cells, 280), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(n_cells, 2), float64, unit=μm (directly from cells.parquet)
- `adata.obs`: transcript_counts, control_probe_counts, total_counts, cell_area, nucleus_area
- `adata.uns['spatial_metadata']`: {platform: "xenium", resolution_um: 1.0, has_he: true/false}

## 7. Expected Data Scale

| Metric | Typical range | IDC actual | ILC actual |
|------|---------|---------|---------|
| n_obs | 50,000-500,000 | 574,852 | ~400,000 |
| n_vars | 280-500 | 280 | 280 |
| sparsity | 50-85% | 83.4% | ~80% |
| bbox (μm) | 5,000-15,000 | 9,647 × 10,806 | ~similar |
| median_umi | 50-200 | 105 | ~100 |

## 8. Platform-Specific Notes

- **280-gene targeted panel → absolutely do NOT perform HVG selection!** Use all genes directly
- Do not apply PCA reduction to 50 components (with only 280 features, PCA yields at most ~50-100 components)
- Single-cell resolution → suitable for niche analysis and cell-type annotation, not for traditional spot-level domain detection
- The H&E image is a 5.2GB OME-TIFF → the accessor reads only the lowest pyramid layer
- The `control_codeword_counts` column may contain non-numeric values → check the dtype after loading
- Large data size (574k cells) → subsampling to 200k for analysis is recommended
- Moran's I computation on 574k cells takes ~2 minutes (spatial graph construction is the bottleneck)
