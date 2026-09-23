#!/usr/bin/env python3
"""DLPFC-12 under a FULLY BLIND K. Protocol: docs/tier2/prereg/blind_k_dlpfc12.md

Identical to the TRACE-ST reproduction in every respect but one: K comes from
the gap statistic reading no labels, instead of from the truth class count.
Pool {graphst, stagate}, 5 restarts, min-PAS within tool then across the pool.

One subprocess per cell, same as the matrix. Writes to its own output root so
the truth-K matrix is never touched.

    python scripts/blind_k_driver.py
"""
from __future__ import annotations

import json
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs/blind_k_dlpfc12"
KHAT = ROOT / "outputs/tool_dataset_matrix/KHAT_DLPFC12.json"
PYTHON = sys.executable
POOL = ("graphst", "stagate")          # TRACE-ST's Visium platform prior
CELL_TIMEOUT_SEC = 3600

SLICES = [f"dlpfc151{s}_visium" for s in
          ["507", "508", "509", "510", "669", "670", "671", "672",
           "673", "674", "675", "676"]]


def main() -> int:
    if not KHAT.is_file():
        print(f"K-hat not ready yet: {KHAT} missing. Run the estimator first.")
        return 2
    khat = {r["dataset"]: r["k_hat"] for r in json.loads(KHAT.read_text())}
    missing = [d for d in SLICES if not khat.get(d)]
    if missing:
        print(f"no K-hat for: {missing}  -- refusing to guess.")
        return 2

    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "PROTOCOL.json").write_text(json.dumps({
        "prereg": "docs/tier2/prereg/blind_k_dlpfc12.md",
        "pool": list(POOL),
        "k_source": "gap statistic (trace_st.granularity), reads no labels",
        "k_hat": {d: khat[d] for d in SLICES},
        "started_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }, indent=2, ensure_ascii=False), encoding="utf-8")

    todo = [(d, t) for d in SLICES for t in POOL]
    print(f"blind-K run: {len(todo)} cells, pool={POOL}")
    t_all = time.time()
    for i, (d, t) in enumerate(todo, 1):
        cell = OUT / d / t / "rep0"
        if (cell / "cell.json").is_file():
            st = json.loads((cell / "cell.json").read_text()).get("status")
            if st == "ok":
                print(f"[{i}/{len(todo)}] {d} {t} -- already ok, skip")
                continue
        cell.mkdir(parents=True, exist_ok=True)
        cmd = [PYTHON, str(ROOT / "scripts/matrix_cell.py"),
               "--dataset", d, "--tool", t, "--rep", "0",
               "--out", str(cell), "--n-clusters", str(khat[d])]
        print(f"[{i}/{len(todo)}] {d} {t} K={khat[d]} ...", flush=True)
        t0 = time.time()
        try:
            p = subprocess.run(cmd, cwd=str(ROOT), timeout=CELL_TIMEOUT_SEC,
                               capture_output=True, text=True)
            (cell / "stdout.log").write_text(p.stdout[-200000:], encoding="utf-8")
            (cell / "stderr.log").write_text(p.stderr[-200000:], encoding="utf-8")
            st = (json.loads((cell / "cell.json").read_text()).get("status")
                  if (cell / "cell.json").is_file() else f"rc={p.returncode}")
        except subprocess.TimeoutExpired:
            st = "timeout"
        print(f"      -> {st}  {time.time()-t0:.0f}s  "
              f"(elapsed {(time.time()-t_all)/60:.0f} min)", flush=True)

    print(f"\ndone in {(time.time()-t_all)/60:.0f} min")
    return 0


if __name__ == "__main__":
    sys.exit(main())
