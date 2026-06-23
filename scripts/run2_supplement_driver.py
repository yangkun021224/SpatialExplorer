#!/usr/bin/env python3
"""Run-2 SUPPLEMENT driver — the 4 remaining unique benchmark datasets.

Run-2 already validated 4 (dlpfc151673, seqfish+, ipmn, mosta). This completes the
representative coverage to all 8 unique benchmark datasets (12 DLPFC slices -> 1) so every
core8 function is exercised on the round-1-fixed code, both species:

  starmap_benchmarkst            -> mouse SDD/SVG (BenchmarkST) + mouse pathway(OPT-20 state) + mouse GRN(OPT-10 state)
  her2st_f1                      -> human breast-tumor SVG (tissue diversity)
  celltype_merfish_retina        -> cell_type (STAMapper) + OPT-5 CCI GT-leak (found here in Run-1) + R2-E celltype VLM
  celltype_merfish_hypothalamic  -> cell_type (STAMapper canonical) + R2-E celltype VLM

--benchmark lifts STAMapper caps (run_agent.py:2492 MAX_SPATIAL/REF_CELLS=100k, EPOCHS=60)
so cell_type runs FULL-scale (real accuracy), not bounded-smoke. cell_type needs its scRNA
reference. Same checkpoint design (.DONE skip-on-restart, per-key log, serial MAX_PAR=1).
Cheapest first; the two heavy STAMapper cell_type runs go last (hypothalamus ref = 656MB).
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
PY = "/home/indulge/envs/spatial-explorer/bin/python3"
OUT = ROOT / "outputs/full_run_2"
HYPO_REF = "data/datasets/Cell_Type_Annotation/data/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad"
RETINA_REF = "data/datasets/Cell_Type_Annotation/data/MERFISH_retina/scRNA/mouse_LD_P60.h5ad"

QUEUE: list[tuple[str, list[str]]] = [
    ("starmap_benchmarkst",
     ["--dataset", "starmap_benchmarkst", "--core8-pipeline", "--benchmark"]),
    ("her2st_f1",
     ["--dataset", "her2st_f1", "--core8-pipeline", "--benchmark"]),
    ("celltype_merfish_retina",
     ["--dataset", "celltype_merfish_retina", "--core8-pipeline", "--benchmark",
      "--reference-h5ad", RETINA_REF, "--reference-label-column", "celltype"]),
    ("celltype_merfish_hypothalamic",
     ["--dataset", "celltype_merfish_hypothalamic", "--core8-pipeline", "--benchmark",
      "--reference-h5ad", HYPO_REF, "--reference-label-column", "celltype"]),
]


def ts() -> str:
    return time.strftime("%H:%M:%S")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"[{ts()}] RUN-2 SUPPLEMENT DRIVER START — {len(QUEUE)} datasets, serial", flush=True)
    for key, args in QUEUE:
        done = OUT / f"{key}.DONE"
        if done.exists():
            print(f"[{ts()}] SKIP {key} (DONE marker)", flush=True)
            continue
        log = open(OUT / f"{key}.log", "w")
        env = {**os.environ, "PYTHONPATH": "src"}
        p = subprocess.Popen([PY, "run_agent.py", *args, "--output-dir", str(OUT / key)],
                             stdout=log, stderr=subprocess.STDOUT, cwd=str(ROOT), env=env)
        print(f"[{ts()}] LAUNCH {key} pid={p.pid}", flush=True)
        rc = p.wait()
        if rc == 0:
            done.write_text(f"rc=0 {ts()}\n")
        print(f"[{ts()}] FINISH {key} rc={rc}", flush=True)
    print(f"[{ts()}] RUN-2 SUPPLEMENT ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
