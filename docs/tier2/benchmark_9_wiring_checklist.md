# Benchmark-9 wiring checklist — turn "data-ready" into "real metric computed"

> Of the 9 datasets (`benchmark_9_datasets.md`), **2 are already computed**, **7 are data-ready but
> need the product's loader/scorer wired** to run end-to-end. This is the construction order to make
> the product compute all 9 real metrics. Each item: what exists, what to wire, which file to touch.

## ✅ Done (computed — proof the pipeline + comparison work)
- **[1] SDD · DLPFC 151673** — product v5 computes ARI=0.633 / NMI=0.732. Nothing to wire.
- **[7] deconv · seqFISH+** — SpatialDWLS JSD=0.064/RMSE=0.112 computed offline against GT.
  *Remaining:* route this through `run_agent` so the product (not a side script) emits it.
  Inputs already wired in `execution_inputs.py:317-325` (st/sc h5ad). Touch: deconvolution adapter + report.

## 🔧 To wire (7)

| # | dataset | exists (verified) | wire this | file(s) to touch |
|--:|---|---|---|---|
| 2 | **SDD STARmap** | `STARmap_BY3_1k.h5ad` + `Annotation_STARmap…txt` (GT) | register STARmap as an SDD dataset; load GT labels from the `.txt`; run SDD → ARI vs GT | `agent_runtime/sdd_multislice_inputs.py` (add STARmap root next to `ISTBENCH_DLPFC_ROOT`); SDD registry |
| 3 | **SVG DLPFC (HumanPilot)** | layer GT `barcode_level_layer_map.tsv` (data already loads — it's DLPFC) | add **downstream scorer**: SVG top-N genes → clustering (Leiden/BayesSpace) → ARI vs layer GT | new `svg_downstream_ari` scorer in SVG adapter; reuse DLPFC layer GT loader |
| 4 | **SVG her2st (HER2)** | `her2st-master.zip → ST-cnts + ST-pat/lbl/*_labeled_coordinates.tsv` | unzip→build AnnData (counts+coords+pathologist labels); run SVG → downstream ARI | new her2st loader under `agent_runtime/`; same downstream scorer as #3 |
| 5 | **cell_type hypothalamic** | spatial `.h5ad` (labels) + ref `hypothalamic_sc.h5ad` | register dataset+reference; run cell-type annotation → Accuracy vs labels | cell_type adapter + dataset registry (pair spatial+scRNA) |
| 6 | **cell_type retina** | spatial `DV1.h5ad` + ref `mouse_LD_P60.h5ad` | same as #5 for retina pair | same as #5 |
| 8 | **CCI IPMN** | `IPMN_*_exprsn_df.csv` (cell-type cols) + `table_s*_pathway_truth.v1.json` | wire **pathway-F1 scorer** vs the s-table truth; IPMN path = `cci_adapters.DEFAULT_CCI_CSV` | `core5/cci_adapters.py`; new pathway-F1 scorer keyed to `table_s*` |
| 9 | **CCI MOSTA** | `E10.5_E2S1.MOSTA_exprsn_df.csv` (explicit `cell_type` col) | run CCI on MOSTA (path already in `execution_inputs.py:232`) → F1 vs target `MOSTA_Fig4C` | reuse CCI scorer; map target row |

## Suggested order
1. **#3 SVG-DLPFC downstream scorer** (data already loads — fastest win, unlocks the SVG metric pattern).
2. **#8/#9 CCI IPMN + MOSTA** (paths/cell-types already present; only the F1/pathway-F1 scorer is missing).
3. **#5/#6 cell_type** (pairs are clean; mostly registry + adapter run).
4. **#2 SDD STARmap** (GT is a `.txt`; cross-platform — high value for the "generalizes" story).
5. **#4 SVG her2st** (needs the her2st loader from zip — most new code).

## Guardrails (unchanged project rules)
- Real data only; never fabricate or mock a metric. If an input is missing, **block honestly** (like deconv MERFISH), don't synthesize.
- Fix CODE then re-run; never hand-patch an output to make a number appear.
- Each wired dataset must emit its real metric **into the report/notebook** with the GT path as evidence.
