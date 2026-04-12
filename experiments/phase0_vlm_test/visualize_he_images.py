"""Visualize H&E images from all test datasets.

Usage:
    cd F:/Resource/SpatialExplorer_Standalone
    PYTHONUTF8=1 python experiments/phase0_vlm_test/visualize_he_images.py
"""
from __future__ import annotations

from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.image as mpimg

PROJECT_ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = Path(__file__).resolve().parent / "results"

DATASETS = [
    ("DLPFC (Human Brain Cortex)",
     "data/datasets/dlpfc_151673/spatial/tissue_hires_image.png"),
    ("Breast Cancer",
     "data/datasets/breast_cancer/spatial/tissue_hires_image.png"),
    ("Mouse Brain Anterior",
     "data/datasets/mouse_brain_anterior/spatial/tissue_hires_image.png"),
]


def main():
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)

    fig, axes = plt.subplots(1, 3, figsize=(18, 6))
    fig.suptitle("Phase 0: H&E Tissue Images for VLM Testing", fontsize=14, y=1.02)

    for ax, (title, rel_path) in zip(axes, DATASETS):
        img_path = PROJECT_ROOT / rel_path
        if img_path.exists():
            img = mpimg.imread(str(img_path))
            ax.imshow(img)
            h, w = img.shape[:2]
            ax.set_title(f"{title}\n({w}x{h})", fontsize=11)
        else:
            ax.text(0.5, 0.5, f"Not found:\n{rel_path}",
                    ha="center", va="center", transform=ax.transAxes)
            ax.set_title(title, fontsize=11)
        ax.axis("off")

    plt.tight_layout()
    out_path = RESULTS_DIR / "he_images_overview.png"
    fig.savefig(str(out_path), dpi=150, bbox_inches="tight")
    plt.close(fig)
    print(f"Saved: {out_path}")


if __name__ == "__main__":
    main()
