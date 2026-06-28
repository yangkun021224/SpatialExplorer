# Visium Standard Input Format Specification

## 1. Platform Overview
- Platform: 10x Genomics Visium
- Resolution: ~55μm spot diameter, ~100μm center-to-center
- Type: spot-level (each spot contains 5-10 cells)
- Genome coverage: whole transcriptome (~18,000-33,000 genes)

## 2. Required Files

| File | Format | Required? | Description |
|------|------|:-----:|------|
| `*_filtered_feature_bc_matrix.h5` | HDF5 (10x format) | ✅ | Expression matrix |
| `spatial/scalefactors_json.json` | JSON | ✅ | Coordinate scale factors |
| `spatial/tissue_positions_list.csv` | CSV (no header) | ✅ | Spot coordinates |
| `spatial/tissue_hires_image.png` | PNG | Optional | H&E high-resolution image |
| `spatial/tissue_lowres_image.png` | PNG | Optional | H&E low-resolution image |

## 3. File Format Details

### 3.1 Expression Matrix (filtered_feature_bc_matrix.h5)
- Format: 10x HDF5 (readable with `scanpy.read_10x_h5()` or `scanpy.read_h5ad()`)
- Note: the DLPFC .h5 file is actually in h5ad format (contains AnnData groups); try `read_h5ad` first
- Matrix orientation: cells × genes (standard AnnData orientation)
- Values: integer raw counts

### 3.2 scalefactors_json.json
```json
{
    "spot_diameter_fullres": 96.4,      // spot diameter (fullres pixels)
    "tissue_hires_scalef": 0.15,        // hires image scale factor
    "fiducial_diameter_fullres": 144.6, // fiducial diameter
    "tissue_lowres_scalef": 0.045       // lowres image scale factor
}
```
- Coordinate conversion: `microns_per_pixel = 55.0 / spot_diameter_fullres`

### 3.3 tissue_positions_list.csv
- Format: CSV, **no header row**
- Columns: `barcode, in_tissue, array_row, array_col, pxl_row_in_fullres, pxl_col_in_fullres`
- Delimiter: comma
- Coordinate unit: fullres pixels
- Row count: 4992 (all spots of a standard Visium slide, including those outside the tissue)

Example:
```
ACGCCTGACACGCGCT-1,0,0,0,2427,2811
TACCGATCCAACACTT-1,0,1,1,2547,2879
```

## 4. Known Variants

| Variant | Difference | Handling |
|------|------|---------|
| DLPFC .h5 is actually h5ad | `read_10x_h5` fails | Try `read_h5ad` first, then `read_visium` if it fails |
| squidpy cache (mouse_brain) | Pre-built .h5ad, includes `uns['spatial']` | Use `read_h5ad` directly; coordinates already in obsm |
| No spatial/ directory | Some h5ad files already embed coordinates | Check whether `adata.obsm['spatial']` already exists |

## 5. Coordinate Conversion

```python
# Convert fullres pixels to microns:
spot_diameter_fullres = scalefactors["spot_diameter_fullres"]
microns_per_pixel = 55.0 / spot_diameter_fullres  # 55μm is the Visium spot diameter
coords_um = coords_pixel * microns_per_pixel
```

## 6. Post-Load adata Contract

- `adata.X`: shape=(n_spots, n_genes), sparse CSR, float32, raw counts
- `adata.obsm['spatial']`: shape=(n_spots, 2), float64, unit=μm
- `adata.obs`: includes in_tissue (bool), array_row, array_col
- `adata.uns['spatial_metadata']`: {platform: "visium", resolution_um: 55.0, has_he: true/false, coord_unit: "um"}

## 7. Expected Data Scale

| Metric | Typical range | DLPFC actual | breast_cancer actual | mouse_brain actual |
|------|---------|-----------|------------------|-----------------|
| n_obs | 500-5000 | 2,893 | 3,798 | 2,688 |
| n_vars | 15,000-33,000 | 18,792 | 32,738 | 19,465 |
| sparsity | 85-95% | ~90% | ~92% | ~88% |
| bbox (μm) | 3,000-7,000 | ~5,000 | ~6,000 | ~5,500 |

## 8. Platform-Specific Notes

- Visium is spot-level data; each spot contains multiple cells → suitable for domain detection, not for single-cell analysis
- The `cluster` / `leiden` columns are pre-stored annotations, not agent outputs
- H&E images are extracted via `VisiumAccessor` (from `uns['spatial']` or the on-disk PNG)
- Standard analysis pipeline: preprocessing → spatial domain detection → DE → pathway enrichment
