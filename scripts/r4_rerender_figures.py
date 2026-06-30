"""R4 — re-render the VLM figures NATIVE 2K with gpt-image-2 (no upscaler).

Deletes the old predicted_visualizations and re-renders from each run's saved analysis_report.json via
Cartographer().visualize — figure-only (no re-running the analysis). gpt-image-2 native 2K (SE_IMAGE_SIZE);
the Lanczos upscaler was removed, so figures are the model's TRUE native resolution. GT never used.

Usage: PYTHONPATH=src /home/indulge/envs/spatial-explorer/bin/python3 scripts/r4_rerender_figures.py [tissue_key]
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parent.parent
load_dotenv(REPO / ".env.local", override=True)

RUNS = {
    "mouse_brain_coronal": ("brain", "outputs/r4_deployment/mouse_brain_coronal"),
    "human_lymph_node": ("lymph_node", "outputs/r4_deployment/human_lymph_node"),
    "breast_cancer": ("breast", "outputs/r4_deployment/human_breast_cancer"),
}


def rerender(key: str) -> None:
    from spatial_explorer.agent_runtime.core8_visualization import Cartographer
    from PIL import Image

    tissue, rel = RUNS[key]
    out_dir = REPO / rel
    report = json.loads((out_dir / "analysis_report.json").read_text(encoding="utf-8"))
    pv = out_dir / "predicted_visualizations"
    if pv.exists():
        shutil.rmtree(pv)  # delete old (possibly upscaled) figures
    print(f"[{key}] re-rendering native 2K (tissue={tissue}) ...")
    viz = Cartographer().visualize(report, str(out_dir), tissue=tissue)
    print(f"[{key}] status={viz.get('status')} n_panels={viz.get('n_panels')}")
    for png in sorted(pv.glob("*.png")):
        im = Image.open(png)
        print(f"  {im.size[0]}x{im.size[1]}  {png.name}")


def main() -> None:
    keys = [sys.argv[1]] if len(sys.argv) > 1 else list(RUNS)
    for k in keys:
        rerender(k)


if __name__ == "__main__":
    main()
