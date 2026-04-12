"""
run_tissue_aware_agent.py — Tissue-Aware Spatial Agent entry point

Usage:
    cd F:/Resource/SpatialExplorer_Standalone
    PYTHONUTF8=1 PYTHONPATH="src;vendored" python run_tissue_aware_agent.py \
        --dataset dlpfc \
        --model claude-sonnet-4-6

Available datasets: dlpfc, breast_cancer, mouse_brain_anterior
"""
import argparse
import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent
load_dotenv(PROJECT_ROOT / ".env.local", override=True)
if os.getenv("ANTHROPIC_AUTH_TOKEN") and not os.getenv("ANTHROPIC_API_KEY"):
    os.environ["ANTHROPIC_API_KEY"] = os.environ["ANTHROPIC_AUTH_TOKEN"]

DATASETS = {
    "dlpfc": {
        "h5ad_path": "data/datasets/dlpfc_151673/151673_filtered_feature_bc_matrix.h5",
        "he_image": "data/datasets/dlpfc_151673/spatial/tissue_hires_image.png",
        "tissue_context": (
            "Human dorsolateral prefrontal cortex (DLPFC), "
            "containing cortical layers 1-6 and white matter"
        ),
        "paper_summary": "data/spatial/dlpfc/dlpfc_background.txt",
    },
    "breast_cancer": {
        "h5ad_path": "data/datasets/breast_cancer/V1_Breast_Cancer_Block_A_Section_1_filtered_feature_bc_matrix.h5",
        "he_image": "data/datasets/breast_cancer/spatial/tissue_hires_image.png",
        "tissue_context": "Human invasive ductal carcinoma (IDC) breast cancer tissue, ER+/PR-/HER2 2+",
        "paper_summary": None,
    },
    "mouse_brain_anterior": {
        "h5ad_path": "data/datasets/mouse_brain_anterior/V1_Mouse_Brain_Sagittal_Anterior_filtered_feature_bc_matrix.h5",
        "he_image": "data/datasets/mouse_brain_anterior/spatial/tissue_hires_image.png",
        "tissue_context": "Mouse brain sagittal section (anterior), including cortex, striatum, and olfactory bulb",
        "paper_summary": None,
    },
}


def main():
    parser = argparse.ArgumentParser(description="Run Tissue-Aware Spatial Agent")
    parser.add_argument("--dataset", choices=list(DATASETS.keys()), default="dlpfc")
    parser.add_argument("--model", default="claude-sonnet-4-6")
    parser.add_argument("--max-iterations", type=int, default=4)
    parser.add_argument("--no-tissue-awareness", action="store_true")
    parser.add_argument("--flat-planning", action="store_true")
    parser.add_argument("--output-dir", default=None)
    args = parser.parse_args()

    ds = DATASETS[args.dataset]

    # Paper summary
    paper_path = ds["paper_summary"]
    if paper_path is None or not (PROJECT_ROOT / paper_path).exists():
        paper_path = PROJECT_ROOT / "experiments" / f"{args.dataset}_auto_context.txt"
        paper_path.parent.mkdir(parents=True, exist_ok=True)
        paper_path.write_text(
            f"This is a Visium spatial transcriptomics dataset of {ds['tissue_context']}. "
            f"The dataset contains gene expression measurements at spatial resolution, "
            f"with paired H&E histology imaging.",
            encoding="utf-8",
        )
        paper_path = str(paper_path)
    else:
        paper_path = str(PROJECT_ROOT / paper_path)

    # DLPFC .txt → .csv compat
    if args.dataset == "dlpfc":
        spatial_dir = PROJECT_ROOT / "data/datasets/dlpfc_151673/spatial"
        csv_path = spatial_dir / "tissue_positions_list.csv"
        txt_path = spatial_dir / "tissue_positions_list.txt"
        if not csv_path.exists() and txt_path.exists():
            shutil.copy2(txt_path, csv_path)
            print(f"Copied {txt_path.name} -> {csv_path.name}")

    output_dir = args.output_dir or str(
        PROJECT_ROOT / "outputs" / f"{args.dataset}_tissue_aware"
    )

    sys.path.insert(0, str(PROJECT_ROOT / "src"))
    sys.path.insert(0, str(PROJECT_ROOT / "vendored"))
    from cellvoyager.agent import AnalysisAgentV2

    print("=" * 60)
    print("Tissue-Aware Spatial Agent")
    print(f"Dataset: {args.dataset}")
    print(f"Model: {args.model}")
    print(f"Tissue awareness: {not args.no_tissue_awareness}")
    print(f"Multi-scale planning: {not args.flat_planning}")
    print(f"Output: {output_dir}")
    print("=" * 60)

    agent = AnalysisAgentV2(
        h5ad_path=str(PROJECT_ROOT / ds["h5ad_path"]),
        paper_summary_path=paper_path,
        model_name=args.model,
        analysis_name=args.dataset,
        num_analyses=4,
        max_iterations=args.max_iterations,
        prompt_dir=str(PROJECT_ROOT / "src" / "spatial_explorer" / "prompts"),
        output_dir=output_dir,
        use_self_critique=True,
        use_VLM=True,
        use_documentation=True,
        max_fix_attempts=3,
        use_deepresearch_background=False,
        execution_mode="legacy",
        he_image_path=str(PROJECT_ROOT / ds["he_image"]),
        tissue_context=ds["tissue_context"],
        use_tissue_awareness=not args.no_tissue_awareness,
        use_multiscale_planning=not args.flat_planning,
    )

    print("\nStarting agent...")
    agent.run()
    print(f"\nDone! Outputs in: {output_dir}")


if __name__ == "__main__":
    main()
