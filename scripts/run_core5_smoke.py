#!/usr/bin/env python3
"""Run Core5 real smoke tests."""

from __future__ import annotations

import argparse
import importlib.util
import os
import sys
from dataclasses import asdict
from datetime import datetime
from pathlib import Path

os.environ.setdefault("MPLBACKEND", "Agg")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

ROOT = Path(__file__).resolve().parents[1]
SMOKE_MODULE_PATH = ROOT / "src" / "spatial_explorer" / "core5" / "smoke.py"


def _load_smoke_module():
    """Load the smoke module without importing top-level agent dependencies."""
    spec = importlib.util.spec_from_file_location("spatial_explorer_core5_smoke", SMOKE_MODULE_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load smoke module from {SMOKE_MODULE_PATH}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


_smoke = _load_smoke_module()
SmokeStatus = _smoke.SmokeStatus
run_cell_communication = _smoke.run_cell_communication
run_deconvolution = _smoke.run_deconvolution
run_pathway = _smoke.run_pathway
run_qc = _smoke.run_qc
run_svg = _smoke.run_svg
write_status = _smoke.write_status


RUNNERS = {
    "qc": run_qc,
    "svg": run_svg,
    "deconvolution": run_deconvolution,
    "cell_communication": run_cell_communication,
}


def failed_status(function: str, error: Exception) -> SmokeStatus:
    return SmokeStatus(
        schema_version="core5_smoke_status.v1",
        function=function,
        tool="unknown",
        status="failed",
        output_files=[],
        metrics={},
        warnings=[],
        error=f"{type(error).__name__}: {error}",
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out-root", type=Path, default=None)
    parser.add_argument(
        "--functions",
        nargs="+",
        default=["qc", "svg", "pathway", "deconvolution", "cell_communication"],
        choices=["qc", "svg", "pathway", "deconvolution", "cell_communication"],
    )
    args = parser.parse_args()

    out_root = args.out_root or Path("outputs") / f"core5_smoke_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
    statuses: list[SmokeStatus] = []
    svg_csv: Path | None = None

    for function in args.functions:
        out_dir = out_root / function
        try:
            if function == "pathway":
                if svg_csv is None:
                    candidate = out_root / "svg" / "svg_result.v1.csv"
                    if not candidate.exists():
                        raise FileNotFoundError("Pathway smoke requires SVG result; run svg first or provide existing SVG output")
                    svg_csv = candidate
                status = run_pathway(out_dir, svg_csv)
            else:
                status = RUNNERS[function](out_dir)
                if function == "svg":
                    svg_csv = Path(status.output_files[0])
            print(f"{function}: {status.status} {status.metrics}")
        except Exception as exc:  # pragma: no cover - CLI status capture
            status = failed_status(function, exc)
            print(f"{function}: failed {status.error}")
        statuses.append(status)

    summary = write_status(out_root, statuses)
    print(f"Wrote {summary}")
    for status in statuses:
        print(asdict(status))


if __name__ == "__main__":
    main()
