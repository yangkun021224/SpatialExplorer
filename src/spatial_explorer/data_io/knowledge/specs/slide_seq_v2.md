# Slide-seq v2 Standard Input Format Specification

## 1. Platform Overview
- Platform: Slide-seq v2 (Stickels et al. 2021 Nature Biotechnology)
- Resolution: ~10μm bead diameter
- Type: bead-level (each bead contains 1-5 cells)
- Genome coverage: whole transcriptome (~20,000-23,000 genes)
- Characteristics: high sparsity (98%+), no H&E image

## 2. Required Files

| File | Format | Required? | Description |
|------|------|:-----:|------|
| `*.digital_expression.txt.gz` | gzipped TSV | ✅ | Expression matrix (genes × beads, transposed!) |
| `*_bead_locations.csv` or `*_coords.csv` | CSV (inconsistent format!) | ✅ | Bead coordinates |
| `*RCTD*.csv` | CSV | Optional | RCTD cell-type annotation |

## 3. File Format Details

### 3.1 Expression Matrix (digital_expression.txt.gz)
- Format: gzipped tab-separated values
- **Orientation: genes × beads (must be transposed to beads × genes!)**
- First row (header): `GENE\tbarcode1\tbarcode2\t...`
- Subsequent rows: `gene_name\tcount1\tcount2\t...`
- Values: integer raw counts (many zeros)
- Delimiter: TAB (\t)

| Puck | Genes | Beads | File size | Sparsity |
|------|--------|--------|---------|--------|
| hippocampus | 23,264 | 53,208 | 36MB gz | 1.81% |
| olfactory_bulb | 21,220 | 21,724 | 14MB gz | not measured |
| somatosensory | 22,542 | 42,550 | 27MB gz | not measured |

### 3.2 Coordinate Files (⚠️ the three pucks have different formats!)

#### Variant A: hippocampus (Puck_200115_08_bead_locations.csv)
```
Format: mixed delimiters!
  Header row: TAB-separated → "barcodes\txcoord\tycoord"  (hex: 09 = TAB)
  Data rows:  COMMA-separated → "AACGTCATAATCGT,888.95,3219.5"
Column order: barcode, xcoord, ycoord (barcode in column 1, no index)
Row count: 53,209 (1 header + 53,208 data)
```

**Parsing approach:**
```python
# Must skip the tab-separated header and read the data as comma-separated
df = pd.read_csv(file, skiprows=1, header=None, names=['barcode', 'xcoord', 'ycoord'])
```

#### Variant B: olfactory_bulb / somatosensory (standard CSV)
```
Format: pure COMMA-separated (standard CSV)
  Header: ",xcoord,ycoord,barcode"
  Data:   "0,10.298,3031.2,TTTTTTTTTTTTTT"
Column order: index, xcoord, ycoord, barcode (barcode in column 4, with index)
Row count: 21,725 / 42,551
```

**Parsing approach:**
```python
df = pd.read_csv(file, index_col=0)
# df.columns = ['xcoord', 'ycoord', 'barcode']
```

### 3.3 RCTD Annotation (ssHippo_RCTD.csv, hippocampus only)
- Format: standard CSV, comma-separated
- Columns: `(unnamed_index), spot_class, celltype_1, celltype_2`
- Row count: 41,798 (not all 53,208 beads — 78.6% coverage)
- spot_class: doublet_certain / singlet / reject
- celltype_1: 20 types (Ec, A, CA1, CA3, DG, Interneuron, ...)
- celltype_2: 23 types

## 4. Barcode Alignment Verification

For all three pucks, the barcodes in the expression header and the coordinate files are in **exactly the same order**:
- hippocampus: expression header barcodes == bead_locations column 1 (53,208 barcodes)
- olfactory_bulb: expression header barcodes == bead_locations.barcode column (21,724 barcodes)
- somatosensory: expression header barcodes == coords.barcode column (42,550 barcodes)

## 5. Coordinate System

- Coordinate range (hippocampus): x=[0, ~5500], y=[0, ~5500]
- Unit: arbitrary puck units
- The literature typically treats these directly as microns (approximation: puck diameter ~3mm, coordinate range ~5500 → 1 unit ≈ 0.545μm)
- **Practical handling: treat directly as microns** (the convention in Rodriques et al.)

## 6. Post-Load adata Contract

- `adata.X`: shape=(n_beads, n_genes), sparse CSR, float32
- `adata.obsm['spatial']`: shape=(n_beads, 2), float64, unit=μm (use the coordinate values directly)
- `adata.obs`: spot_class, celltype_1, celltype_2 (if RCTD is present)
- `adata.uns['spatial_metadata']`: {platform: "slide_seq", resolution_um: 10.0, has_he: false}

## 7. Expected Data Scale

| Metric | hippocampus | olfactory_bulb | somatosensory |
|------|------------|----------------|---------------|
| n_obs | 53,208 | 21,724 | 42,550 |
| n_vars | 23,264 | 21,220 | 22,542 |
| sparsity | 98.2% | ~98% | ~98% |
| bbox (μm) | ~5,500 × 5,500 | ~5,000 × 5,000 | ~5,000 × 5,000 |
| File size | 36MB gz | 14MB gz | 27MB gz |

## 8. Platform-Specific Notes

- **The expression matrix is transposed** (genes × beads) → must be transposed before building the AnnData
- **Coordinate file formats are inconsistent** → must detect the delimiter and column order
- **The mixed delimiters in hippocampus** are the biggest pitfall (header TAB, data COMMA)
- High sparsity (98%+) → must read as sparse, otherwise OOM
- Whole transcriptome (23k genes) → HVG selection is possible
- No H&E image → VLM not available
- RCTD annotation covers only 78.6% of beads → watch for NaN when using it as ground truth
- Moderate data size (53k beads) → 13GB RAM is sufficient (read as sparse)
- The `TTTTTTTTTTTTTT` barcode is a poly-T control → may need to be filtered
