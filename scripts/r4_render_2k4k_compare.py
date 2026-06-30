"""Render the SAME dataset's VLM panels at 2K and 4K (both quality=high) for a side-by-side comparison.

Figure-only (Cartographer.visualize on the saved analysis_report.json — no re-running the analysis). The
ONLY difference between the two output folders is the requested size; both use quality=high (AZ group). No
upscaling — each is a true API-native render at its resolution. gpt-image is non-deterministic, so the two
are the same PANEL SPEC (same prompt) at different resolutions, not pixel-identical content.

Usage: PYTHONPATH=src python scripts/r4_render_2k4k_compare.py [dataset_key] [2k_size] [4k_size]
"""
from __future__ import annotations

import json
import os
import shutil
import sys
from pathlib import Path

from dotenv import load_dotenv

REPO = Path(__file__).resolve().parent.parent
load_dotenv(REPO / ".env.local", override=True)

# (registry key, tissue label, source run dir with the saved report)
RUNS = {
    "mouse_brain_coronal": ("brain", "outputs/r4_deployment/mouse_brain_coronal"),
    "human_lymph_node": ("lymph_node", "outputs/r4_deployment/human_lymph_node"),
    "breast_cancer": ("breast", "outputs/r4_deployment/human_breast_cancer"),
    "human_heart": ("heart", "outputs/r4_deployment/human_heart"),
}


def render_at(key: str, tissue: str, report: dict, size: str, fallback: str, out_dir: Path) -> list[tuple[str, int, int]]:
    from spatial_explorer.agent_runtime.core8_visualization import Cartographer
    from PIL import Image

    os.environ["SE_IMAGE_SIZE"] = size
    os.environ["SE_IMAGE_FALLBACK_SIZE"] = fallback          # keep fallback same-res so it never drops tiers
    os.environ["SE_IMAGE_QUALITY"] = "high"                  # AZ group: required for high-res/4K
    # floor just below the requested long edge so a degrade is rejected but the true render passes
    le = int(size.split("x")[0])
    os.environ["SE_IMAGE_MIN_LONG_EDGE"] = str(min(2048, le) - 8)
    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"[{key}] rendering {size} (quality=high) -> {out_dir} ...", flush=True)
    Cartographer().visualize(report, str(out_dir), tissue=tissue)
    pv = out_dir / "predicted_visualizations"
    dims = []
    for png in sorted(pv.glob("*.png")):
        w, h = Image.open(png).size
        dims.append((png.name, w, h))
        print(f"   {w}x{h}  {png.name}", flush=True)
    return dims


def main() -> None:
    key = sys.argv[1] if len(sys.argv) > 1 else "mouse_brain_coronal"
    size_2k = sys.argv[2] if len(sys.argv) > 2 else "2048x2048"
    size_4k = sys.argv[3] if len(sys.argv) > 3 else "3840x2160"
    tissue, rel = RUNS[key]
    report = json.loads((REPO / rel / "analysis_report.json").read_text(encoding="utf-8"))
    base = REPO / "outputs/r4_deployment/_compare_2k4k"
    d2 = render_at(key, tissue, report, size_2k, size_2k, base / f"{key}_2K_{size_2k}")
    d4 = render_at(key, tissue, report, size_4k, size_4k, base / f"{key}_4K_{size_4k}")
    print("\n=== SUMMARY ===")
    print(f"2K folder: {base / f'{key}_2K_{size_2k}' / 'predicted_visualizations'}  ({len(d2)} panels)")
    print(f"4K folder: {base / f'{key}_4K_{size_4k}' / 'predicted_visualizations'}  ({len(d4)} panels)")


if __name__ == "__main__":
    main()
