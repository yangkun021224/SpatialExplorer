#!/usr/bin/env python3
"""Run-4 driver — full benchmark refresh across all 8 unique datasets with ALL accumulated fixes.

Purpose: re-run the complete core8 pipeline on every unique benchmark dataset on the
fix/run1-round1 branch (rounds 1-4 + R2-D + CCI pathway-F1 wiring) to (a) confirm every fix
holds end-to-end, and (b) surface any new common issues for the next analyze->fix->loop cycle.

Same proven design as run1_rolling/run2_supplement: SERIAL (MAX_PAR=1 — 2-parallel GraphST
collided on one GPU), <key>.DONE checkpoint markers (skip-on-restart after a host reboot),
per-key log. Ordered light->heavy so the cheap datasets validate early.

Per-dataset config (references required for reference-based functions; --benchmark lifts the
STAMapper caps to 100k cells / 60 epochs, which avoids the many-class mode-collapse):
  SDD/SVG/CCI : --core8-pipeline --benchmark            (GT in adata; no reference)
  deconv      : + --reference-h5ad <seqFISH scRNA>
  cell_type   : + --reference-h5ad <MERFISH scRNA>
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
PY = "/home/indulge/envs/spatial-explorer/bin/python3"
OUT = ROOT / "outputs/full_run_4"

HYPO_REF = "data/datasets/Cell_Type_Annotation/data/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad"
RETINA_REF = "data/datasets/Cell_Type_Annotation/data/MERFISH_retina/scRNA/mouse_LD_P60.h5ad"
SEQFISH_REF = "data/datasets/Deconvolution/补充数据集/seqFISH+/datasets/data4tangram/sc.h5ad"

# (key, dataset_args) — serial, light -> heavy; the two big-reference cell_type runs last.
QUEUE: list[tuple[str, list[str]]] = [
    ("dlpfc151673_visium",
     ["--dataset", "dlpfc151673_visium", "--core8-pipeline", "--benchmark"]),
    ("starmap_benchmarkst",
     ["--dataset", "starmap_benchmarkst", "--core8-pipeline", "--benchmark"]),
    ("her2st_f1",
     ["--dataset", "her2st_f1", "--core8-pipeline", "--benchmark"]),
    ("ipmn_hg1_cci",
     ["--dataset", "ipmn_hg1_cci", "--core8-pipeline", "--benchmark"]),
    ("seqfish_plus_deconv",
     ["--dataset", "seqfish_plus_deconv", "--core8-pipeline", "--benchmark",
      "--reference-h5ad", SEQFISH_REF, "--reference-label-column", "celltype"]),
    ("mosta_e105_cci",
     ["--dataset", "mosta_e105_cci", "--core8-pipeline", "--benchmark"]),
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
    print(f"[{ts()}] RUN-4 DRIVER START — {len(QUEUE)} datasets, serial MAX_PAR=1", flush=True)
    for key, args in QUEUE:
        done = OUT / f"{key}.DONE"
        if done.exists():
            print(f"[{ts()}] SKIP {key} (DONE marker)", flush=True)
            continue
        log = open(OUT / f"{key}.log", "w")
        env = {**os.environ, "PYTHONPATH": "src"}
        p = subprocess.Popen(
            [PY, "run_agent.py", *args, "--output-dir", str(OUT / key)],
            stdout=log, stderr=subprocess.STDOUT, cwd=str(ROOT), env=env,
        )
        print(f"[{ts()}] LAUNCH {key} pid={p.pid}", flush=True)
        rc = p.wait()
        if rc == 0:
            done.write_text(f"rc=0 {ts()}\n")
        print(f"[{ts()}] FINISH {key} rc={rc}", flush=True)
    print(f"[{ts()}] RUN-4 ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
