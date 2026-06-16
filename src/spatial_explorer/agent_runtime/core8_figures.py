"""Post-run figure enrichment for the Core8 product (Phase 9.2).

Two jobs, both best-effort (never raise):
  1. Generate REAL data plots from the cached AnnData — spatial maps colored by
     the AGENT-PRODUCED result columns (domain labels, cell-type labels, QC
     scores). These are genuine, data-grounded figures (matplotlib, not AI).
  2. Embed all run figures (figures/*.png + the new overviews) into the
     main notebook as base64 markdown cells, so the notebook visually shows
     the flow (the DIRECT templates save to disk via savefig, which otherwise
     leaves the executed notebook image-less).

Honesty: only AGENT-PRODUCED columns are plotted (never the ground-truth /
native annotation columns), so a "spatial map" figure reflects what the agent
actually computed, not the answer key.
"""

from __future__ import annotations

import base64
import json
from pathlib import Path

# Ground-truth / native-metadata columns we must NOT present as agent results.
_GT_NATIVE = {
    "original_domain", "bin_annotation", "layer_annotation", "seurat_clusters",
    "ground_truth", "ground_truth_layer", "ground_truth_cell_type", "region",
    "slices", "barcode", "x", "y",
}


def _agent_produced_label_cols(obs_columns: list[str]) -> list[str]:
    """Agent-produced, plottable categorical result columns (never GT)."""
    out: list[str] = []
    for c in obs_columns:
        cl = c.lower()
        if cl in _GT_NATIVE:
            continue
        if cl.endswith("_domains") or (cl.startswith("celltype") and cl.endswith("labels")):
            out.append(c)
    return out


def generate_spatial_overview(adata_path: str | Path, out_dir: str | Path,
                              *, max_maps: int = 3) -> list[str]:
    """Plot real spatial maps colored by agent-produced columns. Never raises."""
    paths: list[str] = []
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import numpy as np
        import scanpy as sc

        adata = sc.read_h5ad(str(adata_path))
        if "spatial" not in adata.obsm:
            return []
        xy = np.asarray(adata.obsm["spatial"], dtype=float)[:, :2]
        cols = _agent_produced_label_cols(list(adata.obs.columns))[:max_maps]
        fig_dir = Path(out_dir) / "figures"
        fig_dir.mkdir(parents=True, exist_ok=True)
        for col in cols:
            labels = adata.obs[col].astype("category")
            codes = labels.cat.codes.to_numpy()
            cats = list(labels.cat.categories)
            fig, ax = plt.subplots(figsize=(7.5, 6.5))
            cmap = plt.get_cmap("tab20", max(len(cats), 1))
            ax.scatter(xy[:, 0], xy[:, 1], c=codes, cmap=cmap, s=7, linewidths=0)
            ax.set_aspect("equal")
            ax.invert_yaxis()
            ax.set_xticks([])
            ax.set_yticks([])
            ax.set_title(f"Spatial map colored by {col}\n(agent-produced; {len(cats)} groups)")
            handles = [
                plt.Line2D([0], [0], marker="o", linestyle="", markersize=6,
                           markerfacecolor=cmap(i), markeredgewidth=0,
                           label=str(cats[i])[:24])
                for i in range(len(cats))
            ]
            if handles:
                ax.legend(handles=handles, loc="center left",
                          bbox_to_anchor=(1.01, 0.5), fontsize=7, frameon=False)
            p = fig_dir / f"spatial_overview_{col}.png"
            fig.savefig(p, dpi=130, bbox_inches="tight")
            plt.close(fig)
            paths.append(str(p))
    except Exception:
        return paths
    return paths


def generate_result_barplots(out_dir: str | Path, *, top_n: int = 15) -> list[str]:
    """Bar charts from result CSVs (SVG top genes, pathway top terms). Never raises."""
    paths: list[str] = []
    try:
        import glob

        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        import pandas as pd

        out_dir = Path(out_dir)
        fig_dir = out_dir / "figures"
        fig_dir.mkdir(parents=True, exist_ok=True)

        def _bar(labels, values, title, xlabel, fname):
            fig, ax = plt.subplots(figsize=(7.5, max(3, 0.32 * len(labels) + 1)))
            ax.barh(range(len(labels)), values, color="#4C72B0")
            ax.set_yticks(range(len(labels)))
            ax.set_yticklabels([str(l)[:32] for l in labels], fontsize=8)
            ax.invert_yaxis()
            ax.set_xlabel(xlabel)
            ax.set_title(title)
            p = fig_dir / fname
            fig.savefig(p, dpi=130, bbox_inches="tight")
            plt.close(fig)
            paths.append(str(p))

        # SVG top genes by score
        svg_csv = out_dir / "csv" / "spatial_variable_genes.csv"
        if svg_csv.exists():
            df = pd.read_csv(svg_csv)
            gcol = "gene" if "gene" in df.columns else ("feature_name" if "feature_name" in df.columns else None)
            if gcol and "score" in df.columns:
                d = df.sort_values("score", ascending=False).head(top_n)
                _bar(d[gcol].tolist(), d["score"].tolist(),
                     f"Top {len(d)} spatially variable genes (by score)",
                     "SVG score", "svg_top_genes.png")

        # pathway top terms (prerank NES, else ORA combined score)
        prerank = glob.glob(str(out_dir / "csv" / "**" / "pathway_prerank_result*.csv"), recursive=True)
        ora = glob.glob(str(out_dir / "csv" / "**" / "pathway_ora_result*.csv"), recursive=True)
        if prerank:
            df = pd.read_csv(prerank[0])
            if "Term" in df.columns and "NES" in df.columns:
                d = df.reindex(df["NES"].abs().sort_values(ascending=False).index).head(min(12, top_n))
                _bar(d["Term"].tolist(), d["NES"].tolist(),
                     f"Top {len(d)} enriched pathways (prerank NES)", "NES", "pathway_top_terms.png")
        elif ora:
            df = pd.read_csv(ora[0])
            scol = "Combined Score" if "Combined Score" in df.columns else None
            if "Term" in df.columns and scol:
                d = df.sort_values(scol, ascending=False).head(min(12, top_n))
                _bar(d["Term"].tolist(), d[scol].tolist(),
                     f"Top {len(d)} enriched pathways (ORA)", scol, "pathway_top_terms.png")
    except Exception:
        return paths
    return paths


def _md_cell(text: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": text}


def embed_figures_into_notebook(nb_path: str | Path, figure_paths: list[str],
                                *, section_title: str = "Result figures",
                                max_bytes: int = 5_000_000) -> int:
    """Append base64 image cells for the given figures to an .ipynb. Never raises."""
    nb_path = Path(nb_path)
    if not nb_path.exists():
        return 0
    embedded = 0
    try:
        nb = json.loads(nb_path.read_text(encoding="utf-8"))
        cells = nb.setdefault("cells", [])
        new_cells = [_md_cell(f"## {section_title}\n\n(real data figures produced by the pipeline)")]
        seen = set()
        for fp in figure_paths:
            p = Path(fp)
            key = p.name
            if key in seen or not p.exists() or p.stat().st_size > max_bytes:
                continue
            seen.add(key)
            b64 = base64.b64encode(p.read_bytes()).decode("ascii")
            new_cells.append(_md_cell(
                f"**{p.name}**\n\n![{p.name}](data:image/png;base64,{b64})"
            ))
            embedded += 1
        if embedded:
            cells.extend(new_cells)
            nb_path.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    except Exception:
        return embedded
    return embedded


def enrich_outputs_with_figures(out_dir: str | Path) -> dict:
    """Generate overview maps + embed all run figures into main_notebook. Never raises."""
    out_dir = Path(out_dir)
    result = {"overviews": [], "embedded": 0}
    try:
        adata_cache = out_dir / "data" / "adata_cache.h5ad"
        if adata_cache.exists():
            result["overviews"] = generate_spatial_overview(adata_cache, out_dir)
        result["barplots"] = generate_result_barplots(out_dir)
        all_figs = sorted(str(p) for p in (out_dir / "figures").glob("*.png")) if (out_dir / "figures").exists() else []
        main_nb = out_dir / "main_notebook.ipynb"
        if all_figs and main_nb.exists():
            result["embedded"] = embed_figures_into_notebook(main_nb, all_figs)
    except Exception:
        pass
    return result
