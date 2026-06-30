"""Re-render run19 benchmark VLM figures at 4K (3840x2160) IN-PLACE, figure-only (from each run's saved
analysis_report.json — NO analysis re-run). quality=high (AZ group), strict 4K floor (reject any degrade,
never upscale). User backed up the originals + authorized replacing them (2026-06-30).

SKIPS the 3 datasets being re-run (seqfish_plus_deconv, celltype_merfish_retina, celltype_merfish_hypothalamic)
— those get their 4K figures AFTER their v2 re-run finishes (fresh reports). Resumable via .DONE markers.

Usage: PYTHONPATH=src python scripts/rerender_run19_4k.py [dataset_key ...]   (default: all eligible)
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

from dotenv import load_dotenv

REPO = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
load_dotenv(REPO / ".env.local", override=True)
# SE_BENCH_DIR overrides the output root (e.g. outputs/v2_recheck_3 for the re-run datasets); default run19.
BENCH = REPO / os.environ.get("SE_BENCH_DIR", "outputs/final_19_benchmark")
SIZE = "3840x2160"
SKIP = {"seqfish_plus_deconv", "celltype_merfish_retina", "celltype_merfish_hypothalamic"}  # re-running


def tissue_of(key: str) -> str:
    if key.startswith("dlpfc"):
        return "brain"          # human DLPFC (dorsolateral prefrontal cortex)
    return {"starmap_benchmarkst": "brain", "her2st_f1": "breast",
            "ipmn_hg1_cci": "pancreas", "mosta_e105_cci": "embryo",
            "seqfish_plus_deconv": "brain", "celltype_merfish_retina": "retina",
            "celltype_merfish_hypothalamic": "brain"}.get(key, "")


def ts() -> str:
    return time.strftime("%H:%M:%S")


def rerender(key: str) -> tuple[int, int]:
    from spatial_explorer.agent_runtime.core8_visualization import Cartographer
    from PIL import Image

    out_dir = BENCH / key
    report = json.loads((out_dir / "analysis_report.json").read_text(encoding="utf-8"))
    os.environ["SE_IMAGE_SIZE"] = SIZE
    os.environ["SE_IMAGE_FALLBACK_SIZE"] = SIZE
    os.environ["SE_IMAGE_QUALITY"] = "high"
    os.environ["SE_IMAGE_MIN_LONG_EDGE"] = "3776"     # strict: reject any sub-4K degrade (never upscale)
    pv = out_dir / "predicted_visualizations"
    if pv.exists():
        shutil.rmtree(pv)                              # delete old 1.5K (user backed up + authorized)
    print(f"[{ts()}] {key}: rendering 4K (tissue={tissue_of(key)}) ...", flush=True)
    Cartographer().visualize(report, str(out_dir), tissue=tissue_of(key))
    ok4k = 0
    total = 0
    for png in sorted(pv.glob("*.png")):
        w, h = Image.open(png).size
        total += 1
        if max(w, h) >= 3776 or png.name.startswith("00_"):  # 00 card is W=3840 PIL (its height is content-driven)
            ok4k += 1
        print(f"   {w}x{h}  {png.name}", flush=True)
    return ok4k, total


def main() -> None:
    keys = sys.argv[1:] or sorted(
        p.name for p in BENCH.iterdir()
        if p.is_dir() and (p / "analysis_report.json").exists() and p.name not in SKIP)
    print(f"[{ts()}] RUN19 4K RE-RENDER — {len(keys)} datasets (skipping {len(SKIP)} re-running)", flush=True)
    for k in keys:
        done = BENCH / k / ".rendered_4k.DONE"
        if done.exists():
            print(f"[{ts()}] SKIP {k} (DONE)", flush=True); continue
        try:
            ok, tot = rerender(k)
            done.write_text(f"4k {ok}/{tot} {ts()}\n")
            print(f"[{ts()}] FINISH {k}: {ok}/{tot} at 4K", flush=True)
        except Exception as e:  # noqa: BLE001
            print(f"[{ts()}] ERROR {k}: {type(e).__name__}: {str(e)[:150]}", flush=True)
    print(f"[{ts()}] RUN19 4K RE-RENDER ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
