#!/usr/bin/env python3
"""Run-19 OFFICIAL benchmark driver — the full 19-dataset frozen-code run for the paper.

19 = the 12 DLPFC slices (full SDD benchmark mean) + 7 function-specific datasets (SDD/SVG/deconv/
CCI x2 / cell_type x2). Run ONLY after the code is frozen (benchmark-freeze commit) and the user
has given the go-ahead — this is the official, results-locked run.

Same proven design as run4_driver: SERIAL (MAX_PAR=1; 2-parallel GraphST collided on one GPU),
<key>.DONE checkpoint markers (skip-on-restart after a host reboot / disconnect), per-key log.
Launch detached: `PYTHONPATH=src setsid nohup python3 scripts/run19_driver.py > outputs/final_19_benchmark/driver.log 2>&1 &`

Per-dataset config (--benchmark lifts STAMapper + (now, post-fix) SpatialDWLS caps; references
required for the reference-based functions):
  DLPFC x12 / starmap / her2st / ipmn / mosta : --core8-pipeline --benchmark   (GT in adata)
  seqfish (deconv)                            : + seqFISH scRNA reference
  retina / hypothalamic (cell_type)           : + MERFISH scRNA reference
"""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# The interpreter that runs this driver also runs each dataset (the main env on the baseline machine);
# SPATIAL_EXPLORER_HOST_PYTHON overrides it.
PY = os.environ.get("SPATIAL_EXPLORER_HOST_PYTHON") or sys.executable
# The output root is overridable so a later frozen run does not overwrite run19's
# reference directory, whose name is cited across docs/ as the run19 artifacts.
# The .DONE markers live under it, so a fresh root also starts a fresh queue.
OUT = Path(os.environ.get("RUN19_OUT") or (ROOT / "outputs/final_19_benchmark"))
# Extra run_agent flags for every dataset, e.g. RUN19_EXTRA_ARGS="--no-predict-visual" to leave the AI-illustrated
# panels to a later pass: they are drawn from the saved analysis_report.json after the analysis and report are
# written, and nothing reads them back. Unset = the official configuration.
EXTRA_ARGS = os.environ.get("RUN19_EXTRA_ARGS", "").split()
# Datasets to leave out of this pass (comma or space separated), e.g. one that needs more memory than the machine's
# guard allows; they get no .DONE marker, so a later pass without the variable runs them.
SKIP = set(os.environ.get("RUN19_SKIP", "").replace(",", " ").split())

HYPO_REF = "data/functions/celltype/raw/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad"
RETINA_REF = "data/functions/celltype/raw/MERFISH_retina/scRNA/mouse_LD_P60.h5ad"
SEQFISH_REF = "data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4tangram/sc.h5ad"

_DLPFC = [f"dlpfc1515{n:02d}_visium" for n in (7, 8, 9, 10)] + \
         [f"dlpfc1516{n:02d}_visium" for n in (69, 70, 71, 72, 73, 74, 75, 76)]

# (key, dataset_args) — DLPFC slices first (light SDD), then the 7 function-specific, heavy last.
QUEUE: list[tuple[str, list[str]]] = [
    (k, ["--dataset", k, "--core8-pipeline", "--benchmark"]) for k in _DLPFC
] + [
    ("starmap_benchmarkst", ["--dataset", "starmap_benchmarkst", "--core8-pipeline", "--benchmark"]),
    ("her2st_f1", ["--dataset", "her2st_f1", "--core8-pipeline", "--benchmark"]),
    ("ipmn_hg1_cci", ["--dataset", "ipmn_hg1_cci", "--core8-pipeline", "--benchmark"]),
    ("seqfish_plus_deconv",
     ["--dataset", "seqfish_plus_deconv", "--core8-pipeline", "--benchmark",
      "--reference-h5ad", SEQFISH_REF, "--reference-label-column", "celltype"]),
    ("mosta_e105_cci", ["--dataset", "mosta_e105_cci", "--core8-pipeline", "--benchmark"]),
    ("celltype_merfish_retina",
     ["--dataset", "celltype_merfish_retina", "--core8-pipeline", "--benchmark",
      "--reference-h5ad", RETINA_REF, "--reference-label-column", "celltype"]),
    ("celltype_merfish_hypothalamic",
     ["--dataset", "celltype_merfish_hypothalamic", "--core8-pipeline", "--benchmark",
      "--reference-h5ad", HYPO_REF, "--reference-label-column", "celltype"]),
]


def ts() -> str:
    return time.strftime("%H:%M:%S")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"[{ts()}] RUN-19 OFFICIAL DRIVER START — {len(QUEUE)} datasets, serial MAX_PAR=1"
          + (f", extra args {EXTRA_ARGS}" if EXTRA_ARGS else ""), flush=True)
    for key, args in QUEUE:
        done = OUT / f"{key}.DONE"
        if done.exists():
            print(f"[{ts()}] SKIP {key} (DONE marker)", flush=True)
            continue
        if key in SKIP:
            print(f"[{ts()}] SKIP {key} (RUN19_SKIP; no DONE marker, left for a later pass)", flush=True)
            continue
        log = open(OUT / f"{key}.log", "w")
        env = {**os.environ, "PYTHONPATH": "src"}
        p = subprocess.Popen(
            [PY, "run_agent.py", *args, *EXTRA_ARGS, "--output-dir", str(OUT / key)],
            stdout=log, stderr=subprocess.STDOUT, cwd=str(ROOT), env=env,
        )
        print(f"[{ts()}] LAUNCH {key} pid={p.pid}", flush=True)
        rc = p.wait()
        if rc == 0:
            done.write_text(f"rc=0 {ts()}\n")
        print(f"[{ts()}] FINISH {key} rc={rc}", flush=True)
    print(f"[{ts()}] RUN-19 ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
