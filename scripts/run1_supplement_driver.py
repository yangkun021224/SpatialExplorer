#!/usr/bin/env python3
"""Run-1 SUPPLEMENT driver — the 3 benchmark datasets omitted from the original 16.

Completes the 9-benchmark set: deconv-seqFISH+, CCI-IPMN(HG1), CCI-MOSTA(E10.5).
Same serial + checkpoint design as run1_rolling_driver.py (MAX_PAR=1, <key>.DONE markers,
skip-on-restart). seqFISH+ needs the scRNA reference for deconvolution.

Metric scoring is OFFLINE (deconv JSD / CCI pathway-F1) — these runs PRODUCE the prediction;
score afterwards with core5.deconvolution_metrics / scripts/score_cci_pathway_f1.py.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
PY = "/home/indulge/envs/spatial-explorer/bin/python3"
OUT = ROOT / "outputs/full_run_1"
SEQFISH_REF = "data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4tangram/sc.h5ad"

# (key, dataset_args) — serial, smallest/fastest first, MOSTA (8494 cells) last
QUEUE: list[tuple[str, list[str]]] = [
    ("seqfish_plus_deconv",
     ["--dataset", "seqfish_plus_deconv", "--core8-pipeline", "--benchmark",
      "--reference-h5ad", SEQFISH_REF, "--reference-label-column", "celltype"]),
    ("ipmn_hg1_cci",
     ["--dataset", "ipmn_hg1_cci", "--core8-pipeline", "--benchmark"]),
    ("mosta_e105_cci",
     ["--dataset", "mosta_e105_cci", "--core8-pipeline", "--benchmark"]),
]


def ts() -> str:
    return time.strftime("%H:%M:%S")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"[{ts()}] SUPPLEMENT DRIVER START — {len(QUEUE)} datasets, serial", flush=True)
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
    print(f"[{ts()}] SUPPLEMENT ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
