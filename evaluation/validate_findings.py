"""
evaluation/validate_findings.py

Validate genes discovered by each experiment using Moran's I
spatial autocorrelation on the DLPFC dataset.
"""
import json
import re
import sys
import os
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))
sys.path.insert(0, str(PROJECT_ROOT / "vendored"))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env.local", override=True)


def extract_genes_from_notebooks(exp_dir: str) -> list:
    """Extract gene names from notebook code and markdown."""
    genes = set()
    for nb_path in sorted(Path(exp_dir).glob("*.ipynb")):
        with open(nb_path, "r", encoding="utf-8") as f:
            nb = json.load(f)
        for cell in nb.get("cells", []):
            text = "".join(cell.get("source", []))
            found = re.findall(r'\b([A-Z][A-Z0-9]{1,9})\b', text)
            genes.update(found)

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
    return sorted(genes - non_genes)


def main():
    import scanpy as sc
    from spatial_explorer.tissue_aware import SpatialValidator

    # Load DLPFC
    data_dir = PROJECT_ROOT / "data/datasets/dlpfc_151673"
    print("Loading DLPFC data...")
    adata = sc.read_visium(str(data_dir), count_file="151673_filtered_feature_bc_matrix.h5")
    adata.var_names_make_unique()
    sc.pp.normalize_total(adata, target_sum=1e4)
    sc.pp.log1p(adata)
    print(f"Loaded: {adata.shape[0]} spots x {adata.shape[1]} genes")

    validator = SpatialValidator()

    experiments = {
        "A_full": str(PROJECT_ROOT / "outputs" / "experiment_A_full"),
        "B_no_he": str(PROJECT_ROOT / "outputs" / "experiment_B_no_he"),
        "C_baseline": str(PROJECT_ROOT / "outputs" / "experiment_C_baseline"),
    }

    all_results = {}

    for exp_name, exp_dir in experiments.items():
        if not Path(exp_dir).exists():
            continue

        print(f"\n{'=' * 60}")
        print(f"Validating: {exp_name}")
        print(f"{'=' * 60}")

        genes = extract_genes_from_notebooks(exp_dir)
        valid_genes = [g for g in genes if g in adata.var_names]
        print(f"  Extracted {len(genes)} gene candidates, {len(valid_genes)} in dataset")

        results = []
        for gene in valid_genes[:30]:  # validate up to 30
            v = validator.validate_spatial_gene(adata, gene)
            results.append(v)
            status = "SV" if v["is_spatially_variable"] else "NS"
            mi = v["morans_I"] if v["morans_I"] is not None else 0
            print(f"    [{status}] {gene:>8}: I={mi:.3f}")

        n_sv = sum(1 for r in results if r["is_spatially_variable"])
        pct = n_sv / len(results) * 100 if results else 0
        print(f"\n  Spatially variable: {n_sv}/{len(results)} ({pct:.0f}%)")

        all_results[exp_name] = {
            "n_genes_extracted": len(genes),
            "n_genes_in_dataset": len(valid_genes),
            "n_validated": len(results),
            "n_spatially_variable": n_sv,
            "pct_spatially_variable": pct,
            "validations": results,
        }

    # Comparison
    print(f"\n\n{'=' * 60}")
    print("SPATIAL VALIDATION COMPARISON")
    print(f"{'=' * 60}")
    print(f"{'Metric':<35}", end="")
    for name in all_results:
        print(f"{name:>15}", end="")
    print()
    print("-" * 80)

    for metric, key in [
        ("Genes extracted", "n_genes_extracted"),
        ("Genes in dataset", "n_genes_in_dataset"),
        ("Genes validated", "n_validated"),
        ("Spatially variable", "n_spatially_variable"),
        ("% spatially variable", "pct_spatially_variable"),
    ]:
        print(f"{metric:<35}", end="")
        for name in all_results:
            val = all_results[name][key]
            if isinstance(val, float):
                print(f"{val:>14.0f}%", end="")
            else:
                print(f"{val:>15}", end="")
        print()

    # Save
    save_path = PROJECT_ROOT / "experiments" / "phase5_validation.json"
    save_path.parent.mkdir(parents=True, exist_ok=True)
    with open(save_path, "w", encoding="utf-8") as f:
        json.dump(all_results, f, indent=2, ensure_ascii=False)
    print(f"\nSaved: {save_path}")


if __name__ == "__main__":
    main()
