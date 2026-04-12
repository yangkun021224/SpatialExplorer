"""
evaluation/compare_experiments.py

Quantitative comparison across 3 experiment configurations.

Dimensions:
1. Completed analysis steps (executed code cells)
2. Generated images
3. Spatial analysis methods (squidpy function calls)
4. Hypothesis spatial specificity (spatial keywords)
5. Genes mentioned
"""
import json
import re
import os
from pathlib import Path
from collections import Counter

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def analyze_notebook(nb_path: str) -> dict:
    """Analyze a single notebook."""
    with open(nb_path, "r", encoding="utf-8") as f:
        nb = json.load(f)

    cells = nb.get("cells", [])
    code_cells = [c for c in cells if c.get("cell_type") == "code"]
    md_cells = [c for c in cells if c.get("cell_type") == "markdown"]

    all_code = "\n".join("".join(c.get("source", [])) for c in code_cells)
    all_markdown = "\n".join("".join(c.get("source", [])) for c in md_cells)

    executed_cells = sum(1 for c in code_cells if c.get("outputs"))

    # Count images
    n_images = 0
    for c in code_cells:
        for o in c.get("outputs", []):
            if o.get("output_type") in ("display_data", "execute_result"):
                if "image/png" in o.get("data", {}):
                    n_images += 1

    # squidpy calls
    sq_functions = re.findall(r"sq\.(\w+\.\w+)", all_code)
    sc_spatial = len(re.findall(r"sc\.pl\.spatial", all_code))

    # Genes (uppercase 2-10 letters)
    gene_pattern = re.findall(r'\b([A-Z][A-Z0-9]{1,9})\b', all_code + all_markdown)
    non_genes = {
        "THE", "AND", "FOR", "WITH", "FROM", "NOT", "ARE", "THIS",
        "THAT", "WILL", "CAN", "BUT", "ALL", "WAS", "HAS", "HAD",
        "RNA", "DNA", "PCA", "UMAP", "HVG", "DEG", "FDR", "QC",
        "GENE", "CELL", "TYPE", "PLOT", "TRUE", "FALSE", "NONE",
        "NAN", "INF", "CSV", "JSON", "PNG", "PDF", "WM", "GM",
        "SEM", "ANOVA", "STEP", "FIGURE", "PANEL", "ANALYSIS",
        "SCORE", "RATIO", "LAYER", "DEPTH", "BIN", "MEAN",
        "PRINT", "IMPORT", "RETURN", "CLASS", "SELF", "DEF",
    }
    genes = {g for g in gene_pattern if len(g) >= 2 and not g.startswith("_")} - non_genes

    # Spatial specificity keywords
    spatial_keywords = [
        "spatial", "moran", "autocorr", "neighbor", "nhood",
        "co_occurrence", "ligrec", "spatial_scatter",
        "spatial_neighbors", "array_row", "array_col",
        "tissue coordinates", "cortical depth", "layer",
        "gradient", "laminar",
    ]
    spatial_score = sum(
        1 for kw in spatial_keywords
        if kw.lower() in (all_code + all_markdown).lower()
    )

    # Extract hypothesis
    hyp_match = re.search(r'\*\*[Hh]ypothesis\*\*[:\s]*(.+?)(?:\n|$)', all_markdown)
    hypothesis = hyp_match.group(1).strip() if hyp_match else ""

    return {
        "path": nb_path,
        "n_code_cells": len(code_cells),
        "n_executed_cells": executed_cells,
        "n_markdown_cells": len(md_cells),
        "n_images": n_images,
        "sq_functions": sq_functions,
        "n_sq_calls": len(sq_functions),
        "n_sc_spatial": sc_spatial,
        "n_genes_mentioned": len(genes),
        "genes": sorted(genes),
        "spatial_score": spatial_score,
        "code_length": len(all_code),
        "markdown_length": len(all_markdown),
        "hypothesis": hypothesis[:200],
    }


def analyze_experiment(exp_dir: str) -> dict:
    """Analyze an entire experiment directory."""
    exp_path = Path(exp_dir)
    notebooks = sorted(exp_path.glob("*.ipynb"))

    result = {
        "name": exp_path.name,
        "n_notebooks": len(notebooks),
        "notebooks": [],
        "totals": {
            "code_cells": 0,
            "executed_cells": 0,
            "images": 0,
            "sq_calls": 0,
            "sc_spatial": 0,
            "genes": set(),
            "spatial_score": 0,
            "code_length": 0,
        },
    }

    for nb_path in notebooks:
        nb_result = analyze_notebook(str(nb_path))
        result["notebooks"].append(nb_result)
        result["totals"]["code_cells"] += nb_result["n_code_cells"]
        result["totals"]["executed_cells"] += nb_result["n_executed_cells"]
        result["totals"]["images"] += nb_result["n_images"]
        result["totals"]["sq_calls"] += nb_result["n_sq_calls"]
        result["totals"]["sc_spatial"] += nb_result["n_sc_spatial"]
        result["totals"]["genes"].update(nb_result["genes"])
        result["totals"]["spatial_score"] += nb_result["spatial_score"]
        result["totals"]["code_length"] += nb_result["code_length"]

    result["totals"]["n_unique_genes"] = len(result["totals"]["genes"])
    result["totals"]["genes"] = sorted(result["totals"]["genes"])

    return result


def main():
    experiments = {
        "A_full": str(PROJECT_ROOT / "outputs" / "experiment_A_full"),
        "A2_fixed": str(PROJECT_ROOT / "outputs" / "experiment_A2_dlpfc_fixed"),
        "B_no_he": str(PROJECT_ROOT / "outputs" / "experiment_B_no_he"),
        "C_baseline": str(PROJECT_ROOT / "outputs" / "experiment_C_baseline"),
        "D_breast_full": str(PROJECT_ROOT / "outputs" / "experiment_D_breast_full"),
        "E_breast_no_he": str(PROJECT_ROOT / "outputs" / "experiment_E_breast_no_he"),
        "F_breast_baseline": str(PROJECT_ROOT / "outputs" / "experiment_F_breast_baseline"),
    }

    results = {}
    for name, path in experiments.items():
        if Path(path).exists():
            results[name] = analyze_experiment(path)
            print(f"\n{'=' * 60}")
            print(f"Experiment: {name}")
            print(f"{'=' * 60}")
            r = results[name]
            print(f"  Notebooks: {r['n_notebooks']}")
            print(f"  Total code cells: {r['totals']['code_cells']}")
            print(f"  Executed cells: {r['totals']['executed_cells']}")
            print(f"  Images generated: {r['totals']['images']}")
            print(f"  squidpy calls: {r['totals']['sq_calls']}")
            print(f"  sc.pl.spatial calls: {r['totals']['sc_spatial']}")
            print(f"  Unique genes: {r['totals']['n_unique_genes']}")
            print(f"  Spatial score: {r['totals']['spatial_score']}")
            print(f"  Code length: {r['totals']['code_length']:,} chars")

            for nb in r["notebooks"]:
                nb_name = Path(nb["path"]).name
                print(f"\n  {nb_name}:")
                print(f"    Code cells: {nb['n_code_cells']} ({nb['n_executed_cells']} executed)")
                print(f"    Images: {nb['n_images']}")
                print(f"    squidpy: {nb['n_sq_calls']}, sc.pl.spatial: {nb['n_sc_spatial']}")
                print(f"    Genes: {nb['n_genes_mentioned']}")
                print(f"    Spatial score: {nb['spatial_score']}")
                if nb["sq_functions"]:
                    fn_counts = Counter(nb["sq_functions"])
                    print(f"    squidpy functions: {dict(fn_counts)}")
        else:
            print(f"[SKIP] {name}: {path} not found")

    # Comparison table
    print(f"\n\n{'=' * 70}")
    print("COMPARISON TABLE")
    print(f"{'=' * 70}")
    print(f"{'Metric':<30}", end="")
    for name in results:
        print(f"{name:>15}", end="")
    print()
    print("-" * 75)

    metrics = [
        ("Notebooks", lambda r: r["n_notebooks"]),
        ("Code cells (total)", lambda r: r["totals"]["code_cells"]),
        ("Code cells (executed)", lambda r: r["totals"]["executed_cells"]),
        ("Images generated", lambda r: r["totals"]["images"]),
        ("squidpy calls", lambda r: r["totals"]["sq_calls"]),
        ("sc.pl.spatial calls", lambda r: r["totals"]["sc_spatial"]),
        ("Unique genes mentioned", lambda r: r["totals"]["n_unique_genes"]),
        ("Spatial score", lambda r: r["totals"]["spatial_score"]),
        ("Code length (chars)", lambda r: r["totals"]["code_length"]),
    ]

    for metric_name, metric_fn in metrics:
        print(f"{metric_name:<30}", end="")
        for name in results:
            val = metric_fn(results[name])
            print(f"{val:>15}", end="")
        print()

    # Save results
    save_path = PROJECT_ROOT / "experiments" / "phase5_comparison.json"
    save_path.parent.mkdir(parents=True, exist_ok=True)

    serializable = {}
    for name, r in results.items():
        sr = dict(r)
        sr["totals"] = dict(r["totals"])
        if isinstance(sr["totals"]["genes"], set):
            sr["totals"]["genes"] = sorted(sr["totals"]["genes"])
        serializable[name] = sr

    with open(save_path, "w", encoding="utf-8") as f:
        json.dump(serializable, f, indent=2, ensure_ascii=False, default=str)
    print(f"\nFull results saved to: {save_path}")


if __name__ == "__main__":
    main()
