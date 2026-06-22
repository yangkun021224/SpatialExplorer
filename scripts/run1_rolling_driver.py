#!/usr/bin/env python3
"""Run-1 rolling 2-parallel scheduler.

Keeps exactly MAX_PAR run_agent.py core8 runs in flight at all times: the moment one
finishes, the next compatible queued dataset launches (no idle-waiting for a whole pair).

NOT intervention — it only launches `run_agent.py --dataset X --core8-pipeline` per dataset
(automating what would otherwise be manual nohup launches). Each Agent run is fully
independent/blind; this script never touches an Agent's analysis or output.

Safety (avoid the #R1-1 host-reboot collision):
  - class 'tf' (her2st loads TensorFlow) NEVER runs concurrently with any 'torch' GPU run
    (torch+TF on one GPU crashed the driver/host) -> tf runs solo.
  - at most ONE 'heavy_torch' (cell_type STAMapper) at a time -> pairs with a light run.
  - two 'light_torch' (DLPFC/STARmap SDD) may run together (validated safe).

Checkpoint: a run that exits rc==0 gets an `<out>/<key>.DONE` marker; on restart (e.g. after
a host reboot kills this driver), completed datasets are skipped and only the rest re-run.
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
PY = "/home/indulge/envs/spatial-explorer/bin/python3"
OUT = ROOT / "outputs/full_run_1"
MAX_PAR = 1  # SERIAL — 2-parallel GraphST collided on one GPU (CUDA illegal-access, #R1-3); serial avoids it

HYPO_REF = "data/datasets/Cell_Type_Annotation/data/MERFISH_hypothalamic/scRNA/hypothalamic_sc.h5ad"
RETINA_REF = "data/datasets/Cell_Type_Annotation/data/MERFISH_retina/scRNA/mouse_LD_P60.h5ad"

DLPFC = [f"dlpfc{n}_visium" for n in
         (151507, 151508, 151509, 151510, 151669, 151670, 151671, 151672,
          151673, 151674, 151675, 151676)]

# (key, dataset_args, class)  — class in {light_torch, heavy_torch, tf}
QUEUE: list[tuple[str, list[str], str]] = []
# interleave the 2 heavy cell_type runs among the light DLPFC slices so each heavy pairs
# with a light one; her2st (tf) goes last so it runs solo.
for i, ds in enumerate(DLPFC):
    QUEUE.append((ds.replace("_visium", ""), ["--dataset", ds, "--core8-pipeline", "--benchmark"], "light_torch"))
    if i == 5:
        QUEUE.append(("celltype_hypo",
                      ["--dataset", "celltype_merfish_hypothalamic", "--core8-pipeline", "--benchmark",
                       "--reference-h5ad", HYPO_REF, "--reference-label-column", "celltype"], "heavy_torch"))
    if i == 10:
        QUEUE.append(("celltype_retina",
                      ["--dataset", "celltype_merfish_retina", "--core8-pipeline", "--benchmark",
                       "--reference-h5ad", RETINA_REF, "--reference-label-column", "celltype"], "heavy_torch"))
QUEUE.append(("starmap", ["--dataset", "starmap_benchmarkst", "--core8-pipeline", "--benchmark"], "light_torch"))
QUEUE.append(("her2st", ["--dataset", "her2st_f1", "--core8-pipeline", "--benchmark"], "tf"))


def ts() -> str:
    return time.strftime("%H:%M:%S")


def done_marker(key: str) -> Path:
    return OUT / f"{key}.DONE"


def compatible(cls: str, running_classes: list[str]) -> bool:
    if cls == "tf":
        return not any(c.endswith("torch") for c in running_classes)
    # torch run cannot start while a tf run is active
    if any(c == "tf" for c in running_classes):
        return False
    if cls == "heavy_torch" and any(c == "heavy_torch" for c in running_classes):
        return False
    return True


def launch(key: str, args: list[str]):
    OUT.mkdir(parents=True, exist_ok=True)
    log = open(OUT / f"{key}.log", "w")
    env = {**os.environ, "PYTHONPATH": "src"}
    p = subprocess.Popen([PY, "run_agent.py", *args, "--output-dir", str(OUT / key)],
                         stdout=log, stderr=subprocess.STDOUT, cwd=str(ROOT), env=env)
    print(f"[{ts()}] LAUNCH {key} pid={p.pid}", flush=True)
    return p


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    queue = list(QUEUE)  # mutable working copy
    running: dict[str, tuple[subprocess.Popen, str]] = {}
    print(f"[{ts()}] DRIVER START — {len(queue)} datasets, MAX_PAR={MAX_PAR}", flush=True)
    while queue or running:
        # fill free slots with the first compatible (or already-DONE) queued dataset
        while len(running) < MAX_PAR and queue:
            pick = None  # index to launch
            for j, (key, _, cls) in enumerate(queue):
                if done_marker(key).exists():
                    queue.pop(j)
                    print(f"[{ts()}] SKIP {key} (DONE marker)", flush=True)
                    pick = "rescan"
                    break
                if compatible(cls, [c for _, c in running.values()]):
                    pick = j
                    break
            if pick == "rescan":
                continue              # a DONE item was dropped; re-scan the queue
            if pick is None:
                break                 # nothing compatible can start right now -> wait
            key, args, _cls = queue.pop(pick)
            running[key] = (launch(key, args), _cls)
        time.sleep(15)
        for key in list(running):
            rc = running[key][0].poll()
            if rc is not None:
                if rc == 0:
                    done_marker(key).write_text(f"rc=0 {ts()}\n")
                print(f"[{ts()}] FINISH {key} rc={rc}", flush=True)
                del running[key]
    print(f"[{ts()}] DRIVER ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
