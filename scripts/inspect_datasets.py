#!/usr/bin/env python
"""
Walk data/datasets/ and emit a comprehensive Markdown report describing every
dataset's structure, integrity, and ground-truth coverage. Output goes to
data/datasets/DATASETS.md.

Designed to be re-runnable: caching not required, completes in ~1 min for the
full 32 GB roster.
"""
from __future__ import annotations

import gzip
import io
import json
import os
import sys
import warnings
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import scanpy as sc

warnings.filterwarnings("ignore")
sc.settings.verbosity = 0

ROOT = Path("/mnt/f/Resource/SpatialExplorer_Standalone").resolve()
DATASETS_DIR = ROOT / "data" / "datasets"
OUT_MD = DATASETS_DIR / "DATASETS.md"


# ───────────────────── helpers ────────────────────────────────────────────

def fmt_size(n: int) -> str:
    for u in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {u}"
        n /= 1024
    return f"{n:.1f} PB"


def file_size(p: Path) -> int:
    try:
        return p.stat().st_size
    except OSError:
        return 0


def dir_size(p: Path) -> int:
    if not p.exists():
        return 0
    total = 0
    for d, _dirs, files in os.walk(p):
        for f in files:
            fp = Path(d) / f
            try:
                total += fp.stat().st_size
            except OSError:
                pass
    return total


def list_tree(p: Path, max_depth: int = 2, prefix: str = "") -> list[str]:
    """Compact directory listing with sizes."""
    lines: list[str] = []
    if not p.exists():
        return [f"{prefix}(missing: {p})"]
    entries = sorted(p.iterdir(), key=lambda x: (x.is_file(), x.name))
    for e in entries:
        if e.is_dir():
            size = dir_size(e)
            lines.append(f"{prefix}{e.name}/  ({fmt_size(size)})")
            if max_depth > 1:
                lines.extend(list_tree(e, max_depth - 1, prefix + "  "))
        else:
            lines.append(f"{prefix}{e.name}  ({fmt_size(file_size(e))})")
    return lines


def short_repr(v: Any, maxlen: int = 80) -> str:
    s = repr(v)
    return s if len(s) <= maxlen else s[: maxlen - 3] + "..."


def categorical_summary(s: pd.Series, top: int = 8) -> str:
    vc = s.value_counts(dropna=False)
    total = len(s)
    n_unique = s.nunique(dropna=True)
    parts = [f"{n_unique} unique labels, {total} rows, "
             f"{s.isna().sum()} NaN"]
    head = vc.head(top)
    items = ", ".join(f"`{str(k)}`={v}" for k, v in head.items())
    parts.append(items + (" ..." if len(vc) > top else ""))
    return "; ".join(parts)


def df_to_md(df: pd.DataFrame) -> str:
    """Render a DataFrame as GitHub markdown without depending on tabulate."""
    cols = df.columns.tolist()
    header = "| " + " | ".join(cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    rows = [
        "| " + " | ".join(str(v) if v is not None else "" for v in row) + " |"
        for row in df.itertuples(index=False, name=None)
    ]
    return "\n".join([header, sep, *rows])


def numeric_summary(s: pd.Series) -> str:
    s = s.dropna()
    if len(s) == 0:
        return "(all NaN)"
    return (f"min={s.min():.3g} max={s.max():.3g} "
            f"mean={s.mean():.3g} median={s.median():.3g}")


def truncate_cols(cols: list[str], head: int = 12, tail: int = 4) -> str:
    """Render a column list, collapsing the middle if it's long."""
    cols = list(cols)
    if len(cols) <= head + tail + 2:
        return str(cols)
    omitted = len(cols) - head - tail
    return (str(cols[:head])[:-1] + f", ... ({omitted} more) ..., "
            + str(cols[-tail:])[1:])


def adata_block(adata, gt_col: str | None = None) -> list[str]:
    lines = [
        f"- **Shape**: {adata.n_obs} × {adata.n_vars}",
        f"- **X dtype/sparsity**: {adata.X.dtype}, "
        f"sparse={hasattr(adata.X, 'toarray')}, "
        f"density={adata.X.nnz / (adata.n_obs * adata.n_vars):.2%}"
        if hasattr(adata.X, "nnz")
        else f"- **X dtype**: {adata.X.dtype}, dense",
    ]
    lines.append(f"- **obs columns** ({len(adata.obs.columns)}): "
                 f"{truncate_cols(adata.obs.columns)}")
    lines.append(f"- **var columns** ({len(adata.var.columns)}): "
                 f"{truncate_cols(adata.var.columns)}")
    if adata.obsm.keys():
        lines.append(f"- **obsm keys**: {list(adata.obsm.keys())}")
        for k in adata.obsm.keys():
            v = adata.obsm[k]
            if hasattr(v, "shape"):
                lines.append(f"  - `{k}`: shape={v.shape}, dtype={v.dtype}")
    if adata.uns:
        lines.append(f"- **uns keys**: {list(adata.uns.keys())}")
    if adata.layers:
        lines.append(f"- **layers**: {list(adata.layers.keys())}")

    # GT inspection
    if gt_col and gt_col in adata.obs.columns:
        lines.append(f"- **Ground truth (`{gt_col}`)**: "
                     f"{categorical_summary(adata.obs[gt_col])}")
    elif gt_col:
        lines.append(f"- **Ground truth (`{gt_col}`)**: ❌ column not found")

    # Var head
    var_head = adata.var.head(5).to_dict("index")
    lines.append("- **First 5 var entries**:")
    for name, row in var_head.items():
        lines.append(f"  - `{name}`: {short_repr(row, 100)}")
    return lines


# ───────────────────── Visium loaders ─────────────────────────────────────

def load_visium_h5(folder: Path, count_filename: str,
                   layer_map_tsv: Path | None = None,
                   layer_map_sample_id: int | None = None):
    h5_path = folder / count_filename
    try:
        adata = sc.read_visium(str(folder), count_file=count_filename)
    except Exception:
        # Some "filtered_feature_bc_matrix.h5" files are actually h5ad
        # (e.g. dlpfc_151673 single-slice mirror). Fall back to h5ad reader.
        adata = sc.read_h5ad(str(h5_path))
    adata.var_names_make_unique()

    if layer_map_tsv and layer_map_tsv.exists():
        df = pd.read_csv(str(layer_map_tsv), sep="\t", header=None,
                         names=["barcode", "sample_id", "layer"])
        if layer_map_sample_id is not None:
            df = df[df["sample_id"] == layer_map_sample_id]
        mapping = dict(zip(df["barcode"].astype(str), df["layer"].astype(str)))
        mapped = adata.obs_names.to_series().map(mapping)
        adata.obs["ground_truth_layer"] = pd.Categorical(mapped)
    return adata


def inspect_dlpfc_cohort() -> list[str]:
    out: list[str] = []
    base = DATASETS_DIR / "visium" / "dlpfc_cohort"
    map_tsv = base / "barcode_level_layer_map.tsv"
    if not map_tsv.exists():
        return [f"❌ Missing `{map_tsv}`"]

    df_map = pd.read_csv(str(map_tsv), sep="\t", header=None,
                        names=["barcode", "sample_id", "layer"])
    out.append("**Layer map TSV** (`barcode_level_layer_map.tsv`):")
    out.append(f"- Total rows: {len(df_map):,}")
    out.append(f"- Sample IDs: {sorted(df_map['sample_id'].unique().tolist())}")
    out.append(f"- Layer labels (overall): "
               f"{sorted(df_map['layer'].dropna().unique().tolist())}")
    out.append("")

    slice_dirs = sorted(d for d in base.iterdir() if d.is_dir())
    out.append(f"**Slices found ({len(slice_dirs)}):** "
               f"{[d.name for d in slice_dirs]}")
    out.append("")

    rows: list[dict] = []
    for sd in slice_dirs:
        sid = sd.name
        h5 = sd / f"{sid}_filtered_feature_bc_matrix.h5"
        spatial = sd / "spatial"
        try:
            ad = load_visium_h5(sd, h5.name, map_tsv, int(sid))
            n_mapped = ad.obs["ground_truth_layer"].notna().sum()
            n_lab = ad.obs["ground_truth_layer"].nunique(dropna=True)
            labs = sorted(ad.obs["ground_truth_layer"].dropna()
                          .unique().tolist())
            rows.append({
                "slice": sid,
                "spots": ad.n_obs,
                "genes": ad.n_vars,
                "gt_mapped": f"{n_mapped}/{ad.n_obs}",
                "gt_rate": f"{100*n_mapped/ad.n_obs:.1f}%",
                "labels": n_lab,
                "label_set": "/".join(labs) if labs else "(none)",
                "h5_size": fmt_size(file_size(h5)),
                "spatial": "✓" if spatial.exists() else "✗",
            })
        except Exception as e:  # pragma: no cover
            rows.append({"slice": sid, "error": str(e)[:80]})

    df = pd.DataFrame(rows)
    out.append("**Per-slice summary:**\n")
    out.append(df_to_md(df))
    out.append("")
    return out


def inspect_single_visium(name: str, folder: Path,
                          count_file: str | None = None,
                          layer_map_tsv: Path | None = None,
                          layer_map_sample_id: int | None = None,
                          gt_col: str | None = None) -> list[str]:
    out = [f"### {name}", f"Path: `{folder.relative_to(ROOT)}`  "
           f"(disk {fmt_size(dir_size(folder))})", ""]
    if count_file is None:
        h5s = list(folder.glob("*_filtered_feature_bc_matrix.h5"))
        if not h5s:
            h5s = list(folder.glob("filtered_feature_bc_matrix.h5"))
        if not h5s:
            return out + ["❌ No filtered_feature_bc_matrix.h5 found", ""]
        count_file = h5s[0].name
    try:
        adata = load_visium_h5(folder, count_file,
                               layer_map_tsv=layer_map_tsv,
                               layer_map_sample_id=layer_map_sample_id)
        if gt_col is None and "ground_truth_layer" in adata.obs.columns:
            gt_col = "ground_truth_layer"
        out.extend(adata_block(adata, gt_col=gt_col))
    except Exception as e:
        out.append(f"❌ load failed: {e}")
    out.append("")
    out.append("**Files:**")
    out.extend(f"  - {l}" for l in list_tree(folder, max_depth=2))
    out.append("")
    return out


# ───────────────────── Stereo-seq ─────────────────────────────────────────

def inspect_mosta(name: str, folder: Path) -> list[str]:
    out = [f"### {name}", f"Path: `{folder.relative_to(ROOT)}`  "
           f"(disk {fmt_size(dir_size(folder))})", ""]
    h5ads = list(folder.glob("*.h5ad"))
    if not h5ads:
        return out + ["❌ No h5ad found", ""]
    h5ad = h5ads[0]
    out.append(f"H5AD: `{h5ad.name}` ({fmt_size(file_size(h5ad))})")
    out.append("")
    try:
        ad = sc.read_h5ad(str(h5ad))
        out.extend(adata_block(ad, gt_col="annotation"))
    except Exception as e:
        out.append(f"❌ load failed: {e}")
    out.append("")
    return out


# ───────────────────── Xenium (Janesick) ─────────────────────────────────

def inspect_xenium_janesick(name: str, folder: Path,
                            gt_csv: Path | None = None) -> list[str]:
    out = [f"### {name}",
           f"Path: `{folder.relative_to(ROOT)}`  "
           f"(disk {fmt_size(dir_size(folder))})", ""]
    outs_dir = folder / "outs"
    if not outs_dir.exists():
        # Flat layout (older Xenium)
        outs_dir = folder
    cells_pq = outs_dir / "cells.parquet"
    trans_pq = outs_dir / "transcripts.parquet"
    gene_h5 = outs_dir / "cell_feature_matrix.h5"

    if cells_pq.exists():
        cells = pd.read_parquet(cells_pq)
        out.append(f"**cells.parquet**: {len(cells):,} cells × "
                   f"{len(cells.columns)} cols")
        out.append(f"- Columns: {cells.columns.tolist()}")
        if "x_centroid" in cells.columns and "y_centroid" in cells.columns:
            out.append(f"- x_centroid: {numeric_summary(cells['x_centroid'])}")
            out.append(f"- y_centroid: {numeric_summary(cells['y_centroid'])}")
        if "transcript_counts" in cells.columns:
            out.append(f"- transcript_counts: "
                       f"{numeric_summary(cells['transcript_counts'])}")
    else:
        out.append("❌ cells.parquet missing")

    if trans_pq.exists():
        # Don't load full file (~5 GB); peek schema
        import pyarrow.parquet as pq
        pf = pq.ParquetFile(str(trans_pq))
        out.append(f"\n**transcripts.parquet**: {pf.metadata.num_rows:,} rows × "
                   f"{pf.metadata.num_columns} cols")
        out.append(f"- Schema: {[f.name for f in pf.schema_arrow]}")
        # Cross-check with csv.gz (true full count). 10x sometimes ships a
        # truncated 1M-row preview parquet alongside the full csv.
        csv_gz = outs_dir / "transcripts.csv.gz"
        if pf.metadata.num_rows == 1_000_000:
            if csv_gz.exists():
                out.append(
                    f"- ⚠️ **parquet is the 10x 1M-row preview** (not the "
                    f"full table). For the full row-level transcripts, read "
                    f"`transcripts.csv.gz` ({fmt_size(file_size(csv_gz))}) "
                    f"with `pandas.read_csv(..., chunksize=...)`. "
                    f"`transcripts.zarr.zip` stores a CSR density grid, NOT "
                    f"a row-level table."
                )
            else:
                out.append(
                    "- ⚠️ **parquet is the 10x 1M-row preview** (full "
                    "row-level table not on disk). For transcript-level "
                    "analysis, re-download `transcripts.csv.gz` or "
                    "use cells.parquet (cell-level only)."
                )

    if gene_h5.exists():
        try:
            import h5py
            with h5py.File(str(gene_h5), "r") as f:
                mtx = f["matrix"]
                shp = mtx["shape"][:]
                features = mtx["features"]
                n_feat_types = pd.Series(
                    [b.decode() for b in features["feature_type"][:]]
                ).value_counts()
                out.append(f"\n**cell_feature_matrix.h5**: shape={tuple(shp)}")
                out.append(f"- Feature types: "
                           f"{n_feat_types.to_dict()}")
        except Exception as e:
            out.append(f"\n**cell_feature_matrix.h5**: read err {e}")

    # GT CSV
    if gt_csv and gt_csv.exists():
        df = pd.read_csv(gt_csv)
        out.append("")
        out.append(f"**Ground truth** (`{gt_csv.name}`): "
                   f"{len(df):,} rows, cols={df.columns.tolist()}")
        label_col = df.columns[-1]
        out.append(f"- Label distribution: "
                   f"{categorical_summary(df[label_col])}")
        # Join check
        if cells_pq.exists():
            bc = set(df["Barcode" if "Barcode" in df.columns
                        else df.columns[0]].astype(str))
            cell_bc = set(cells["cell_id"].astype(str))
            hits = len(bc & cell_bc)
            out.append(f"- Barcode join with cells.parquet: "
                       f"{hits:,}/{len(cells):,} "
                       f"({100*hits/len(cells):.1f}%)")
    elif gt_csv:
        out.append(f"\n❌ GT CSV missing: {gt_csv}")

    # Files
    out.append("\n**Files:**")
    out.extend(f"  - {l}" for l in list_tree(folder, max_depth=2))
    out.append("")
    return out


def inspect_xenium_flat(name: str, folder: Path) -> list[str]:
    """For breast_cancer_idc / ilc (no outs/ subdir, no GT CSV)."""
    return inspect_xenium_janesick(name, folder, gt_csv=None)


# ───────────────────── main composer ─────────────────────────────────────

def main() -> None:
    parts: list[str] = []
    parts.append("# SpatialExplorer — Dataset Catalogue\n")
    parts.append(f"_Auto-generated by `scripts/inspect_datasets.py`. "
                 f"Last regenerated: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M')}._\n")
    parts.append(f"Root: `{DATASETS_DIR.relative_to(ROOT)}`  "
                 f"(total {fmt_size(dir_size(DATASETS_DIR))})\n")
    parts.append("---\n")
    parts.append("## Quick reference — main-line datasets (Nature Methods)\n")
    parts.append(
        "| key (`run_agent.py::DATASETS`) | platform | shape | "
        "GT col (#labels) | path |"
    )
    parts.append("| --- | --- | --- | --- | --- |")
    parts.append(
        "| `dlpfc_151507` … `dlpfc_151676` (12 slices) | visium | "
        "~3.5–4.8k spots × 33538 genes | `ground_truth_layer` "
        "(7 labels: L1-L6/WM; Br5595 group has 5) | "
        "`data/datasets/visium/dlpfc_cohort/<sid>/` |"
    )
    parts.append(
        "| `xenium_janesick_breast_rep1` | xenium | 167,780 cells × 541 feat "
        "(313 gene) | `ground_truth_cell_type` (20 labels, 100% join) | "
        "`data/datasets/xenium/janesick_breast_rep1/` |"
    )
    parts.append(
        "| `xenium_janesick_breast_rep2` | xenium | 118,752 cells × 541 feat "
        "(313 gene) | `ground_truth_cell_type` (20 labels, 100% join) | "
        "`data/datasets/xenium/janesick_breast_rep2/` |"
    )
    parts.append(
        "| `xenium_janesick_visium_paired` | visium | 4,992 spots × 18,085 "
        "genes | `ground_truth_cell_type` (11 spot labels) | "
        "`data/datasets/xenium/janesick_visium_paired/` |"
    )
    parts.append(
        "| `mosta_e9.5` | stereo_seq | 5,913 bins × 25,568 genes | "
        "`annotation` (12 organs) | "
        "`data/benchmarks/sdmbench/data/old SDMBench dataset/SDMBench 13–21/E9.5_E1S1.MOSTA.h5ad` |"
    )
    parts.append(
        "| `mosta_e14.5` | stereo_seq | 102,519 bins × 28,463 genes | "
        "`annotation` (26 organs) | "
        "`data/datasets/stereo_seq/mosta_e14.5/E14.5_E1S1.MOSTA.h5ad` |"
    )
    parts.append(
        "| `mosta_e16.5` | stereo_seq | 121,767 bins × 28,204 genes | "
        "`annotation` (25 organs) | "
        "`data/datasets/stereo_seq/mosta_e16.5/E16.5_E1S1.MOSTA.h5ad` |"
    )
    parts.append("")
    parts.append("**Exploratory (no GT, kept for sanity / older notebooks):**")
    parts.append(
        "- `breast_cancer` (Visium V1 Block A Section 1) — 3,798 × 36,601")
    parts.append(
        "- `mouse_brain_coronal` (Visium V1 Adult) — 2,702 × 32,285")
    parts.append(
        "- `mouse_brain_squidpy.h5ad` (Visium convenience) — 2,688 × 18,078 "
        "(has `cluster` obs col, not authoritative)")
    parts.append(
        "- `breast_cancer_idc` / `breast_cancer_ilc` (Xenium FFPE) — no GT, "
        "full outs bundle for tool demos")
    parts.append(
        "- `dlpfc_151673` (single-slice Visium mirror, h5ad-format pre-QC) — "
        "duplicate of the cohort, kept for legacy notebooks")
    parts.append("")

    parts.append("## Top-level layout\n")
    for line in list_tree(DATASETS_DIR, max_depth=1):
        parts.append(f"- {line}")
    parts.append("")

    # ── Visium ──
    parts.append("---\n## 1. Visium\n")
    parts.append("### 1.1 DLPFC Cohort (12 slices, LIBD HumanPilot)\n")
    parts.extend(inspect_dlpfc_cohort())

    parts.append("### 1.2 DLPFC 151673 (single-slice mirror, legacy)\n")
    parts.extend(inspect_single_visium(
        "dlpfc_151673",
        DATASETS_DIR / "visium" / "dlpfc_151673",
        count_file="151673_filtered_feature_bc_matrix.h5",
        layer_map_tsv=DATASETS_DIR / "visium" / "dlpfc_151673"
                      / "barcode_level_layer_map.tsv",
        layer_map_sample_id=151673,
    ))

    parts.append("### 1.3 Other Visium (no GT — exploratory)\n")
    parts.extend(inspect_single_visium(
        "breast_cancer (V1 Block A Section 1)",
        DATASETS_DIR / "visium" / "breast_cancer",
        count_file="V1_Breast_Cancer_Block_A_Section_1_filtered_feature_bc_matrix.h5",
    ))
    parts.extend(inspect_single_visium(
        "mouse_brain_coronal (V1 Adult)",
        DATASETS_DIR / "visium" / "mouse_brain_coronal",
        count_file="V1_Adult_Mouse_Brain_filtered_feature_bc_matrix.h5",
    ))

    # mouse_brain_squidpy.h5ad (squidpy convenience)
    mbs = DATASETS_DIR / "visium" / "mouse_brain_squidpy.h5ad"
    if mbs.exists():
        parts.append("### 1.4 mouse_brain_squidpy.h5ad (squidpy convenience)\n")
        parts.append(f"Path: `{mbs.relative_to(ROOT)}` "
                     f"({fmt_size(file_size(mbs))})\n")
        try:
            ad = sc.read_h5ad(str(mbs))
            parts.extend(adata_block(ad))
        except Exception as e:
            parts.append(f"❌ load failed: {e}")
        parts.append("")

    # ── Stereo-seq ──
    parts.append("---\n## 2. Stereo-seq (MOSTA E1S1 cohort)\n")
    parts.extend(inspect_mosta("mosta_e9.5",
                               DATASETS_DIR / "stereo_seq" / "mosta_e9.5"))
    parts.extend(inspect_mosta("mosta_e14.5",
                               DATASETS_DIR / "stereo_seq" / "mosta_e14.5"))
    parts.extend(inspect_mosta("mosta_e16.5",
                               DATASETS_DIR / "stereo_seq" / "mosta_e16.5"))

    # ── Xenium ──
    parts.append("---\n## 3. Xenium\n")
    parts.append("### 3.1 Janesick FFPE Breast (main-line, with GT)\n")
    parts.extend(inspect_xenium_janesick(
        "xenium_janesick_breast_rep1",
        DATASETS_DIR / "xenium" / "janesick_breast_rep1",
        gt_csv=DATASETS_DIR / "xenium" / "janesick_breast_rep1"
               / "cell_type_annotations_supervised.csv",
    ))
    parts.extend(inspect_xenium_janesick(
        "xenium_janesick_breast_rep2",
        DATASETS_DIR / "xenium" / "janesick_breast_rep2",
        gt_csv=DATASETS_DIR / "xenium" / "janesick_breast_rep2"
               / "cell_type_annotations_supervised.csv",
    ))

    # Paired Visium
    parts.append("### 3.2 Paired Visium (Janesick Fig 3 cross-platform)\n")
    parts.extend(inspect_single_visium(
        "xenium_janesick_visium_paired",
        DATASETS_DIR / "xenium" / "janesick_visium_paired",
        count_file="filtered_feature_bc_matrix.h5",
        gt_col=None,
    ))
    # Spot annotation CSV
    spot_csv = (DATASETS_DIR / "xenium" / "janesick_visium_paired"
                / "spot_annotations.csv")
    if spot_csv.exists():
        df = pd.read_csv(spot_csv)
        parts.append(f"**spot_annotations.csv**: {len(df):,} rows, "
                     f"cols={df.columns.tolist()}")
        parts.append(f"- Annotation: "
                     f"{categorical_summary(df['Annotation'])}")
        parts.append("")

    # Other Xenium (no GT)
    parts.append("### 3.3 Other Xenium (no GT — exploratory)\n")
    parts.extend(inspect_xenium_flat(
        "breast_cancer_idc",
        DATASETS_DIR / "xenium" / "breast_cancer_idc",
    ))
    parts.extend(inspect_xenium_flat(
        "breast_cancer_ilc",
        DATASETS_DIR / "xenium" / "breast_cancer_ilc",
    ))

    # Shared
    shared = DATASETS_DIR / "xenium" / "_shared"
    if shared.exists():
        parts.append("### 3.4 Shared resources (`_shared/`)\n")
        parts.append(f"Path: `{shared.relative_to(ROOT)}`  "
                     f"(disk {fmt_size(dir_size(shared))})\n")
        for f in sorted(shared.iterdir()):
            parts.append(f"- `{f.name}` ({fmt_size(file_size(f))})")
            if f.suffix == ".csv":
                df = pd.read_csv(f)
                parts.append(f"  - {len(df):,} rows, cols={df.columns.tolist()}")
                if "Annotation" in df.columns:
                    parts.append(f"  - Annotation: "
                                 f"{categorical_summary(df['Annotation'])}")
                elif "Cluster" in df.columns:
                    parts.append(f"  - Cluster: "
                                 f"{categorical_summary(df['Cluster'])}")
        parts.append("")

    # ── Footer ──
    parts.append("---\n## How to use this catalogue\n")
    parts.append("- **Loader registry**: `run_agent.py::DATASETS` (around line 200-600)")
    parts.append("- **DLPFC GT injection**: TSV barcode→layer at "
                 "`visium/dlpfc_cohort/barcode_level_layer_map.tsv`")
    parts.append("- **Xenium GT injection**: per-dataset CSV "
                 "(`cell_type_annotations_supervised.csv`), joined on "
                 "`cells.parquet::cell_id` (100% match for Rep1/Rep2)")
    parts.append("- **Regenerate this file**: `python scripts/inspect_datasets.py`")

    OUT_MD.write_text("\n".join(parts), encoding="utf-8")
    print(f"Wrote {OUT_MD} ({fmt_size(OUT_MD.stat().st_size)})")


if __name__ == "__main__":
    main()
