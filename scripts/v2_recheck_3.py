"""v2 re-check — re-run ONLY the 3 datasets whose analysis code changed since the run19 freeze:
cell_type (retina, hypothalamic) + deconv (seqFISH+). The other 7 benchmark functions' code is UNCHANGED
(verified by git diff freeze-run19..HEAD = only cell_type_adapters.py + deconvolution_adapters.py), so their
run19 numbers stand. Same configs as run19_driver.py (--benchmark lifts caps; v2 consensus N=5 is the default).
Outputs to a NEW dir so run19 stays intact for comparison. Serial (GPU-heavy), .DONE markers, per-dataset logs.

Usage: PYTHONPATH=src python scripts/v2_recheck_3.py
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
PY = "/home/indulge/envs/spatial-explorer/bin/python3"
OUT = ROOT / "outputs/v2_recheck_3"

HYPO_REF = "data/datasets/Cell_Type_Annotation/data/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad"
RETINA_REF = "data/datasets/Cell_Type_Annotation/data/MERFISH_retina/scRNA/mouse_LD_P60.h5ad"
SEQFISH_REF = "data/datasets/Deconvolution/补充数据集/seqFISH+/datasets/data4tangram/sc.h5ad"

QUEUE: list[tuple[str, list[str]]] = [
    ("seqfish_plus_deconv",
     ["--dataset", "seqfish_plus_deconv", "--core8-pipeline", "--benchmark",
      "--reference-h5ad", SEQFISH_REF, "--reference-label-column", "celltype"]),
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
    print(f"[{ts()}] V2 RE-CHECK START — {len(QUEUE)} datasets (cell_type x2 + deconv x1), serial", flush=True)
    for key, args in QUEUE:
        done = OUT / f"{key}.DONE"
        if done.exists():
            print(f"[{ts()}] SKIP {key} (DONE)", flush=True); continue
        log = open(OUT / f"{key}.log", "w")
        env = {**os.environ, "PYTHONPATH": "src"}
        print(f"[{ts()}] LAUNCH {key}", flush=True)
        p = subprocess.Popen([PY, "run_agent.py", *args, "--output-dir", str(OUT / key)],
                             stdout=log, stderr=subprocess.STDOUT, cwd=str(ROOT), env=env)
        rc = p.wait()
        if rc == 0:
            done.write_text(f"rc=0 {ts()}\n")
        print(f"[{ts()}] FINISH {key} rc={rc}", flush=True)
    print(f"[{ts()}] V2 RE-CHECK ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
