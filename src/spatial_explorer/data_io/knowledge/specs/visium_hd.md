# Visium HD Standard Input Format Specification

## 1. Platform Overview
- Platform: 10x Genomics Visium HD
- Resolution: multi-resolution (2μm / 8μm / 16μm bins)
- Type: bin-level (each bin contains 0-N cells, depending on bin size)
- Genome coverage: whole transcriptome (~19,000 genes)
- Characteristics: 3-27x higher resolution than standard Visium

## 2. Required Files

| File | Format | Required? | Description |
|------|------|:-----:|------|
| `binned_outputs/square_XXXum/filtered_feature_bc_matrix.h5` | HDF5 (10x) | ✅ | Expression matrix |
| `binned_outputs/square_XXXum/spatial/tissue_positions.parquet` | Parquet | ✅ | Bin coordinates |
| `binned_outputs/square_XXXum/spatial/scalefactors_json.json` | JSON | ✅ | Scale factors |
| `spatial/tissue_hires_image.png` | PNG | Optional | H&E image (shared) |
| `spatial/tissue_lowres_image.png` | PNG | Optional | H&E low-resolution |
| `Visium_HD_*_feature_slice.h5` | HDF5 | Optional | Full-resolution slice (very large) |

## 3. File Format Details

### 3.1 Directory Structure
```
<dataset>/
    binned_outputs/
        square_002um/           # 2μm bins (highest resolution, ~4M bins, 696MB)
            filtered_feature_bc_matrix.h5
            spatial/
                tissue_positions.parquet
                scalefactors_json.json
        square_008um/           # 8μm bins (~250k bins, 463MB)
            ...
        square_016um/           # 16μm bins (~60k bins, 317MB) ← recommended default
            ...
    spatial/                    # shared H&E images
        tissue_hires_image.png
        tissue_lowres_image.png
        cytassist_image.tiff
        aligned_tissue_image.jpg
```

### 3.2 scalefactors_json.json (16μm bin example)
```json
{
    "spot_diameter_fullres": 58.455,    // bin diameter (fullres pixels)
    "bin_size_um": 16.0,               // bin size (microns)
    "microns_per_pixel": 0.2737,       // pixel-to-micron conversion factor
    "tissue_lowres_scalef": 0.01824,
    "fiducial_diameter_fullres": 1205.6,
    "tissue_hires_scalef": 0.18244,
    "regist_target_img_scalef": 0.18244
}
```

### 3.3 tissue_positions.parquet
- Format: Apache Parquet (requires pyarrow)
- Columns: `barcode, in_tissue, array_row, array_col, pxl_row_in_fullres, pxl_col_in_fullres`
- Coordinate unit: fullres pixels
- Conversion: `coords_um = coords_pixel * microns_per_pixel`

### 3.4 filtered_feature_bc_matrix.h5
- Format: standard 10x HDF5 (use `scanpy.read_10x_h5()`)
- Matrix orientation: bins × genes
- Values: integer raw counts

## 4. Known Variants

| Variant | Difference | Handling |
|------|------|---------|
| FF (Fresh Frozen) | 3.1GB total size | Standard pipeline |
| FFPE | 1.5GB total size | Standard pipeline (same format) |
| Missing 2μm bin | Some datasets have only 8μm/16μm | Check directory existence |

## 5. Coordinate Conversion

```python
# Convert fullres pixels from tissue_positions.parquet to microns:
microns_per_pixel = scalefactors["microns_per_pixel"]  # 0.2737
coords_um = np.column_stack([
    positions["pxl_col_in_fullres"] * microns_per_pixel,
    positions["pxl_row_in_fullres"] * microns_per_pixel,
])
```

## 6. Post-Load adata Contract

- `adata.X`: shape=(n_bins, n_genes), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(n_bins, 2), float64, unit=μm
- `adata.obs`: in_tissue (bool)
- `adata.uns['spatial_metadata']`: {platform: "visium_hd", resolution_um: 16.0, has_he: true}

## 7. Expected Data Scale

| Bin size | n_bins (FF) | n_bins (FFPE) | Memory requirement | Recommended? |
|---------|------------|--------------|---------|:-----:|
| 2μm | ~4,000,000 | ~1,500,000 | >32GB | ❌ OOM |
| 8μm | ~250,000 | ~100,000 | ~10GB | ⚠️ Marginal |
| **16μm** | **~60,000** | **~30,000** | **~2GB** | **✅ Recommended** |

## 8. Platform-Specific Notes

- **Use the 16μm bin by default** (the safe choice for a 13GB RAM machine)
- Whole transcriptome (~19k genes) → HVG selection is possible
- The `in_tissue` column is important → filter for bins with `in_tissue=True` before analysis
- H&E images are in the shared `spatial/` directory (not inside binned_outputs)
- tissue_positions.parquet requires the pyarrow dependency
- Use `pxl_col_in_fullres` (X) and `pxl_row_in_fullres` (Y) for coordinates — note col=X, row=Y
- 10-100x larger than standard Visium → Moran's I computation may be slow
- The 2μm bin tissue_positions.parquet is 161MB → loading alone requires substantial memory
