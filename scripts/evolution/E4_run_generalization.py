"""E4 generalization — run the agent's BLIND SDD on held-out diverse platforms (MERFISH brain sections, NOT in
run19) and ask: does the agent's blind tool selection generalize beyond DLPFC/Visium? GT scores only.

Serial (GPU), .DONE markers, per-dataset logs. Output to outputs/evolution_campaign/E4_generalization/.
Usage: PYTHONPATH=src python scripts/evolution/E4_run_generalization.py
"""
from __future__ import annotations

import os
import subprocess
import time
from pathlib import Path

ROOT = Path("/mnt/f/Resource/SpatialExplorer_Standalone")
PY = "/home/indulge/envs/spatial-explorer/bin/python3"
OUT = ROOT / "outputs/evolution_campaign/E4_generalization"

# held-out diverse MERFISH brain sections (registered, GT=original_domain) — platform beyond the agent's DLPFC.
QUEUE = ["istbench_merfish_s7", "istbench_merfish_s8", "istbench_merfish_s9"]


def ts() -> str:
    return time.strftime("%H:%M:%S")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    print(f"[{ts()}] E4 GENERALIZATION — {len(QUEUE)} held-out MERFISH datasets (blind SDD)", flush=True)
    for key in QUEUE:
        done = OUT / f"{key}.DONE"
        if done.exists():
            print(f"[{ts()}] SKIP {key}", flush=True); continue
        log = open(OUT / f"{key}.log", "w")
        env = {**os.environ, "PYTHONPATH": "src"}
        args = ["--dataset", key, "--core8-pipeline", "--benchmark", "--output-dir", str(OUT / key)]
        print(f"[{ts()}] LAUNCH {key}", flush=True)
        rc = subprocess.Popen([PY, "run_agent.py", *args], stdout=log, stderr=subprocess.STDOUT,
                              cwd=str(ROOT), env=env).wait()
        if rc == 0:
            done.write_text(f"rc=0 {ts()}\n")
        print(f"[{ts()}] FINISH {key} rc={rc}", flush=True)
    print(f"[{ts()}] E4 ALL_DONE", flush=True)


if __name__ == "__main__":
    main()
