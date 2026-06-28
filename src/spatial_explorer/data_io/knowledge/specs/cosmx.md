# CosMx Standard Input Format Specification

## 1. Platform Overview
- Platform: NanoString CosMx SMI (Spatial Molecular Imaging)
- Resolution: single-cell (~1μm precision)
- Type: single-cell (targeted panel)
- Genome coverage: targeted panel (~980 genes)
- Pixel size: 0.18 μm/pixel (NanoString specification)

## 2. Required Files

| File | Format | Required? | Description |
|------|------|:-----:|------|
| `*_exprMat_file.csv` | CSV | ✅ | Expression matrix (fov + cell_ID + genes) |
| `*_metadata_file.csv` | CSV | ✅ | Cell metadata + coordinates |
| `*_fov_positions_file.csv` | CSV | Optional | FOV global positions |
| `*_tx_file.csv` | CSV | Optional | Single-molecule transcripts (very large, usually not loaded) |
| `CellComposite/CellComposite_F*.jpg` | JPEG | Optional | per-FOV composite image |

Note: NanoString places these files in a `*-Flat_files_and_images/` subdirectory.

## 3. File Format Details

### 3.1 Directory Structure
```
<dataset>/
    <Name>-Flat_files_and_images/
        <Name>_exprMat_file.csv
        <Name>_metadata_file.csv
        <Name>_fov_positions_file.csv
        <Name>_tx_file.csv
        CellComposite/
            CellComposite_F001.jpg
            CellComposite_F002.jpg
            ... (32 FOVs)
```

### 3.2 exprMat_file.csv
- Format: standard CSV, comma-separated, quoted
- First row: `"fov","cell_ID","AATK","ABL1","ABL2",...` (980 genes)
- Data rows: `1,0,15,38,16,...` (fov=1, cell_ID=0, gene counts)
- Values: integer raw counts
- Row count: 100,323 (1 header + 100,292 cells + a 30-row discrepancy, likely header/footer)

**Note:** the `fov` + `cell_ID` combination is the unique key (cell_ID may repeat across different FOVs!)

### 3.3 metadata_file.csv
- Format: standard CSV, comma-separated, quoted
- Columns:
  - `"fov"`: int, FOV number (1-32)
  - `"cell_ID"`: int, cell number (unique within an FOV)
  - `"Area"`: int, cell area (pixels²)
  - `"AspectRatio"`: float
  - `"CenterX_local_px"`: float, local X coordinate within the FOV (pixels)
  - `"CenterY_local_px"`: float, local Y coordinate within the FOV (pixels)
  - `"CenterX_global_px"`: float, **global X coordinate (pixels)**
  - `"CenterY_global_px"`: float, **global Y coordinate (pixels)**
  - `"Width"`, `"Height"`: int
  - `"Mean.MembraneStain"`, `"Max.MembraneStain"`: float, membrane stain intensity
  - `"Mean.PanCK"`, `"Max.PanCK"`: float, Pan-CK protein
  - `"Mean.CD45"`, `"Max.CD45"`: float, CD45 protein
  - `"Mean.CD3"`, `"Max.CD3"`: float, CD3 protein
  - `"Mean.DAPI"`, `"Max.DAPI"`: float, DAPI nuclear stain
- Row count: 100,293 (1 header + 100,292 cells)

### 3.4 fov_positions_file.csv
- Format: standard CSV, comma-separated, quoted
- Columns: `"fov","x_global_px","y_global_px"`
- Row count: 33 (1 header + 32 FOVs)
- Purpose: convert local coordinates to global (but metadata already contains global coordinates)

Example:
```csv
"fov","x_global_px","y_global_px"
1,3188.89,155216.67
2,8661.11,155216.67
```

### 3.5 CellComposite Images
- Format: JPEG, per-FOV
- Naming: `CellComposite_F001.jpg` ~ `CellComposite_F032.jpg`
- Content: DAPI + antibody-channel composite (not true H&E, but usable for morphological analysis)
- Count: 32 FOVs

## 4. Known Variants

| Variant | Difference | Handling |
|------|------|---------|
| Lung5 Rep1 (this dataset) | Standard format | Standard pipeline |
| Lung5 Rep2 | Same format, technical replicate | Same as above |
| Other tissues | Gene panel may differ | Check the exprMat column count |
| No CellComposite | Some datasets have no images | has_he=False |

## 5. Coordinate System

- **Use `CenterX_global_px` / `CenterY_global_px`** (global pixel coordinates)
- Pixel-to-micron conversion: `coords_um = coords_px * 0.18`
- Coordinate range (Rep1): x=[3000, 25000] px → [540, 4500] μm
                           y=[150000, 165000] px → [27000, 29700] μm
- Note: Y coordinate values are large (>150,000 px) — this is normal (the absolute position of the FOV on the slide)

## 6. Post-Load adata Contract

- `adata.X`: shape=(100,292, 980), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(100,292, 2), float64, unit=μm
- `adata.obs`: fov, cell_ID, Area, AspectRatio, Mean.*/Max.* protein metrics
- `adata.uns['spatial_metadata']`: {platform: "cosmx", resolution_um: 1.0, has_he: true}

## 7. Expected Data Scale

| Metric | Rep1 actual | Rep2 actual | Typical CosMx |
|------|----------|----------|-----------|
| n_obs | 100,292 | ~100,000 | 50,000-500,000 |
| n_vars | 980 | 980 | 500-1,000 |
| sparsity | ~60-70% | ~60-70% | 50-75% |
| n_fovs | 32 | 32 | 20-100 |
| File size (exprMat) | 189 MB | ~190 MB | 100-500 MB |

## 8. Platform-Specific Notes

- **980-gene targeted panel → do NOT perform HVG selection!** Use all genes directly
- **fov + cell_ID is a composite key** → build a unique cell UID: `f"{fov}_{cell_ID}"`
- **Coordinates are pixels** → must multiply by 0.18 to convert to microns
- **Y coordinate values are large** (>150,000 px) → normal, do not filter
- **Protein-stain metrics** (PanCK, CD45, CD3) can be used for coarse cell-type classification
- **CellComposite is not true H&E** → it is a multi-channel fluorescence composite, but the VLM can still analyze it
- **exprMat and metadata row counts may differ slightly** (30 rows) → use fov+cell_ID for an inner join
- Moderate data size (100k cells) → 13GB RAM is sufficient, no subsampling needed
- The two replicates support cohort analysis (batch effect / reproducibility)
