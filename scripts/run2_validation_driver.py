#!/usr/bin/env python3
"""Run-2 VALIDATION driver — proves the round-1 fixes on a representative subset.

Runs 4 datasets serially (MAX_PAR=1), each through the full core8 pipeline with --benchmark,
on the fix/run1-round1 branch. Same checkpoint design as run1_supplement_driver.py
(<key>.DONE markers, skip-on-restart, per-key log). Each dataset is chosen to exercise a
specific round-1 fix's metric plus the no-regression baseline:

  dlpfc151673_visium  -> SDD/SVG NO-REGRESSION + pathway OXPHOS named (OPT-8) + QC doublet
                         count (OPT-9/#1b) + VLM suppress/global (OPT-2/6/15) + systemic
                         result-file read (#1a)
  seqfish_plus_deconv -> deconv JSD recovery (OPT-18 Gini markers) + PAS no-collapse (OPT-17)
  ipmn_hg1_cci        -> human CCI F1 recovery from 0 (OPT-19 gene-select+cap, OPT-5 GT-guard)
  mosta_e105_cci      -> mouse CCI F1 recovery from 0 (OPT-14 species->CellChat coupling)

Scoring is OFFLINE — these runs PRODUCE predictions; score afterwards with
core5.deconvolution_metrics (deconv JSD) and scripts/score_cci_pathway_f1.py (CCI F1),
then compare against the Run-1 RED baselines in docs/tier2/full_benchmark_run.md.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
PY = "/home/indulge/envs/spatial-explorer/bin/python3"
OUT = ROOT / "outputs/full_run_2"
SEQFISH_REF = "data/functions/deconv/raw/supplementary/seqFISH+/datasets/data4tangram/sc.h5ad"

# (key, dataset_args) — serial, cheapest first; the two CCI mouse/human runs validate OPT-14/19.
QUEUE: list[tuple[str, list[str]]] = [
    ("dlpfc151673_visium",
     ["--dataset", "dlpfc151673_visium", "--core8-pipeline", "--benchmark"]),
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
    print(f"[{ts()}] RUN-2 VALIDATION DRIVER START — {len(QUEUE)} datasets, serial", flush=True)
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
    print(f"[{ts()}] RUN-2 ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
