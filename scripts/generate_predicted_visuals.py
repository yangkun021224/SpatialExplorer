#!/usr/bin/env python3
"""Draw the AI-illustrated prediction panels for finished core8 runs in one later pass.

The full baseline of 2026-09-28 ran with --no-predict-visual because the image gateway was unreliable (3 of 8 panels
returned 503 on 151673). The panels are drawn from what a run saved (analysis_report.json, csv/, figures/) and nothing
reads them back, so drawing them afterwards with the same Cartographer gives the same inputs as drawing them at the
end of the run. One run at a time; within a run the panels are drawn in parallel, one per image key
(SE_IMAGE_PARALLEL from .env.local, else the number of SE_IMAGE_API_<n>_KEY entries). Panels an earlier pass already
drew are kept (SE_PREDICT_SKIP_EXISTING=1), so a second pass only retries the failed ones, and the notebook section is
replaced rather than duplicated.

Usage:
  python scripts/generate_predicted_visuals.py outputs/final_19_benchmark_20260928 [more roots or run dirs] [--dry-run]
A run dir is any directory holding analysis_report.json; its name is the dataset key (for the tissue type).
"""
from __future__ import annotations

import argparse
import contextlib
import io
import json
import os
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STOP_MARKER = "IMAGE_REQUESTS_STOPPED.txt"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "src"))


def run_dirs(paths: list[str]) -> list[Path]:
    found: list[Path] = []
    for p in map(Path, paths):
        if (p / "analysis_report.json").is_file():
            found.append(p)
        elif p.is_dir():
            found += sorted(d for d in p.iterdir() if (d / "analysis_report.json").is_file())
    return found


def needs_panels(run_dir: Path) -> bool:
    """False only when an earlier pass left a manifest with every planned panel drawn."""
    m = run_dir / "predicted_visualizations" / "manifest.json"
    if not m.is_file():
        return True
    try:
        manifest = json.loads(m.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return True
    return bool(manifest.get("n_failed_panels") or manifest.get("failed_panels")) or not manifest.get("panels")


def tissue_for(run_dir: Path) -> str:
    with contextlib.redirect_stdout(io.StringIO()):
        import run_agent
    ds = run_agent.DATASETS.get(run_dir.name) or {}
    try:
        return run_agent._resolve_tissue_type(ds) or ""
    except Exception:
        return ""


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--dry-run", action="store_true", help="list the runs that would be drawn; send no request")
    a = ap.parse_args(argv)
    os.environ.setdefault("SE_PREDICT_SKIP_EXISTING", "1")
    stopped = [Path(p) / STOP_MARKER for p in a.paths if (Path(p) / STOP_MARKER).is_file()]
    if stopped:   # an earlier pass stopped the image requests; only the user lifts that (delete the file)
        print(f"STOPPED earlier, nothing sent: {stopped[0]}: {stopped[0].read_text(encoding='utf-8').strip()}")
        return 2
    todo = [d for d in run_dirs(a.paths) if needs_panels(d)]
    print(f"{len(todo)} run(s) need prediction panels", flush=True)
    if a.dry_run:
        for d in todo:
            print(f"  {d}")
        return 0
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env.local", override=False)   # keys and image settings, as run_agent.py loads them
    if not os.environ.get("SE_IMAGE_PARALLEL"):
        n_keys = sum(1 for k in os.environ if re.fullmatch(r"SE_IMAGE_API_\d+_KEY", k) and os.environ[k].strip())
        os.environ["SE_IMAGE_PARALLEL"] = str(max(1, n_keys))
    print(f"panels drawn {os.environ['SE_IMAGE_PARALLEL']} at a time", flush=True)
    from spatial_explorer.agent_runtime.core8_visualization import Cartographer
    from spatial_explorer.bridges import image_bridge
    for d in todo:
        t0 = time.time()
        report = json.loads((d / "analysis_report.json").read_text(encoding="utf-8"))
        res = Cartographer().visualize(report, d, tissue=tissue_for(d))
        note = (f"prediction panels drawn in a later pass on {time.strftime('%Y-%m-%d %H:%M')} "
                f"(scripts/generate_predicted_visuals.py): status={res.get('status')} "
                f"panels={res.get('n_panels', 0)} failed={res.get('n_failed_panels', 0)}\n")
        with open(d / "predicted_visualizations_PASS.log", "a", encoding="utf-8") as fh:
            fh.write(note)
        print(f"{d.name}: {note.strip()} ({time.time() - t0:.0f}s)", flush=True)
        if image_bridge.halted():   # SE_IMAGE_STRICT: a failed request stops the pass; retrying is the user's call
            print(f"STOPPED after {d.name}: {image_bridge.halted()}", flush=True)
            for p in a.paths:                       # later passes are separate processes; they read this
                (Path(p) / STOP_MARKER).write_text(f"{time.strftime('%Y-%m-%d %H:%M:%S')} after {d.name}: "
                                                   f"{image_bridge.halted()}\n", encoding="utf-8")
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
