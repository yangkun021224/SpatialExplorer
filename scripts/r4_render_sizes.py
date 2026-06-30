"""Render a dataset's VLM panels at one or more sizes into the comparison path (quality=high, no upscaling).

Each size goes to outputs/r4_deployment/_compare_2k4k/<key>_<tier>_<size>/predicted_visualizations, where
tier = 2K (longest edge <= 2048) or 4K (> 2048), matching the official billing buckets. Figure-only
(Cartographer.visualize on the saved report). The title rule under the card heading was removed (user, 2026-06-30).

Usage: PYTHONPATH=src python scripts/r4_render_sizes.py <key> <size1> [<size2> ...]
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parent.parent
# SE_PROBE_ENV picks the env/key file (e.g. .env.adobe for the Adobe group); default .env.local (AZ group).
load_dotenv(REPO / os.environ.get("SE_PROBE_ENV", ".env.local"), override=True)

RUNS = {
    "mouse_brain_coronal": ("brain", "outputs/r4_deployment/mouse_brain_coronal"),
    "human_lymph_node": ("lymph_node", "outputs/r4_deployment/human_lymph_node"),
    "breast_cancer": ("breast", "outputs/r4_deployment/human_breast_cancer"),
    "human_heart": ("heart", "outputs/r4_deployment/human_heart"),
}


def render(key: str, tissue: str, report: dict, size: str) -> None:
    from spatial_explorer.agent_runtime.core8_visualization import Cartographer
    from PIL import Image

    long_edge = max(int(x) for x in size.split("x"))
    tier = "2K" if long_edge <= 2048 else "4K"
    os.environ["SE_IMAGE_SIZE"] = size
    os.environ["SE_IMAGE_FALLBACK_SIZE"] = size              # same-res fallback: never drop tiers
    # quality comes from the loaded env file: .env.local (AZ) sets quality=high; .env.adobe leaves it unset
    # (Adobe group auto-applies high-clarity and discourages an explicit quality). Do NOT force it here.
    os.environ["SE_IMAGE_MIN_LONG_EDGE"] = str(min(2048, long_edge) - 8)  # reject a degrade, accept the true render
    tag = os.environ.get("SE_RENDER_TAG", "")               # e.g. 'adobe' -> separate folder from the AZ renders
    suffix = f"_{tag}" if tag else ""
    out_dir = REPO / "outputs/r4_deployment/_compare_2k4k" / f"{key}_{tier}_{size}{suffix}"
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    q = os.environ.get("SE_IMAGE_QUALITY") or "(none/auto)"
    print(f"[{key}] rendering {size} ({tier}, quality={q}) -> {out_dir}/predicted_visualizations", flush=True)
    Cartographer().visualize(report, str(out_dir), tissue=tissue)
    for png in sorted((out_dir / "predicted_visualizations").glob("*.png")):
        w, h = Image.open(png).size
        print(f"   {w}x{h}  {png.name}", flush=True)


def main() -> None:
    key = sys.argv[1]
    sizes = sys.argv[2:] or ["2048x1152"]
    tissue, rel = RUNS[key]
    report = json.loads((REPO / rel / "analysis_report.json").read_text(encoding="utf-8"))
    for s in sizes:
        render(key, tissue, report, s)
    print("\nDONE — folders under outputs/r4_deployment/_compare_2k4k/")


if __name__ == "__main__":
    main()
