#!/usr/bin/env python3
"""Run-3 VALIDATION driver — proves the round-2 fixes end-to-end (round-2-fixed code).

3 representative datasets covering every round-2 fix (serial, --benchmark, checkpointed):
  dlpfc151673_visium  -> R2-B (VLM pathway uses ORA/OXPHOS, not prerank) + R2-C (VLM pathway no
                         fabricated FDR numbers) + R2-A (CCI-human interpreter gets result file)
  seqfish_plus_deconv -> R2-E (composition VLM no fabricated whole-brain/cell-types; was the
                         severe case) + deconv
  mosta_e105_cci      -> R2-A (CCI-mouse interpreter + VLM CCI panel restored) + OPT-20-A (mouse
                         pathway species caveat surfaced) + R2-C (mouse pathway VLM no fake numbers)

Validate after by deep-reading: CCI interpreter prose (no "insufficient output"), VLM pathway
panel (ORA/OXPHOS + no numeric axis), VLM composition (no fake anatomy), report species caveat.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
PY = "/home/indulge/envs/spatial-explorer/bin/python3"
OUT = ROOT / "outputs/full_run_3"
SEQFISH_REF = "data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4tangram/sc.h5ad"

QUEUE: list[tuple[str, list[str]]] = [
    ("dlpfc151673_visium",
     ["--dataset", "dlpfc151673_visium", "--core8-pipeline", "--benchmark"]),
    ("seqfish_plus_deconv",
     ["--dataset", "seqfish_plus_deconv", "--core8-pipeline", "--benchmark",
      "--reference-h5ad", SEQFISH_REF, "--reference-label-column", "celltype"]),
    ("mosta_e105_cci",
     ["--dataset", "mosta_e105_cci", "--core8-pipeline", "--benchmark"]),
]


def ts() -> str:
    return time.strftime("%H:%M:%S")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"[{ts()}] RUN-3 VALIDATION DRIVER START — {len(QUEUE)} datasets, serial", flush=True)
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
    print(f"[{ts()}] RUN-3 ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
