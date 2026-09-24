"""O3b driver v2: several copies can share one tool list (per-cell lock files), same protocol as o3b_driver.py
(v1 matrix protocol: 5 restarts, given K) and the same compute-budget rule (prereg sdd_v2_consensus 22:4x):
a tool whose first-slice cell exceeds 30 min is not pooled (marker outputs/matrix/.o3b_budget_<tool>).
Only the copy that runs a tool's first slice does the budget check; the others wait for it before
running that tool's other slices. Usage: o3b_driver2.py tool1,tool2,... progress.log"""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts")); sys.path.insert(0, str(ROOT / "src")); sys.path.insert(0, str(ROOT))
import verify_tool_matrix as vtm

TOOLS = sys.argv[1].split(",")
SLICES = ["151507", "151508", "151509", "151510", "151669", "151670", "151671", "151672",
          "151673", "151674", "151675", "151676"]
LOG = Path(sys.argv[2])
BUDGET_S = 1800
M = ROOT / "outputs/matrix"


def note(msg):
    with open(LOG, "a") as fh:
        fh.write(f"{time.strftime('%H:%M:%S')} {msg}\n")


def cell(tool, sl):
    return M / f"dlpfc{sl}_visium" / tool / "rep0"


def done(out):
    return (out / "labels.npz").exists() and (out / "cell.json").exists()


def try_lock(out):
    out.mkdir(parents=True, exist_ok=True)
    lock = out / ".o3b.lock"
    for _ in range(2):
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
            os.write(fd, str(os.getpid()).encode()); os.close(fd)
            return lock
        except FileExistsError:
            try:
                pid = int(lock.read_text().strip() or 0)
            except (OSError, ValueError):
                pid = 0
            if pid and os.path.exists(f"/proc/{pid}"):
                return None
            lock.unlink(missing_ok=True)   # stale (its driver is gone)
    return None


attempted = set()
while True:
    ran = False
    for tool in TOOLS:
        marker = M / f".o3b_budget_{tool}"
        if marker.exists():
            continue
        for sl in SLICES:
            first = sl == SLICES[0]
            if not first and not done(cell(tool, SLICES[0])):
                break                      # budget check for this tool not settled yet
            out = cell(tool, sl)
            if done(out) or (tool, sl) in attempted:
                continue
            lock = try_lock(out)
            if lock is None:
                continue
            try:
                if done(out) or marker.exists():
                    continue
                attempted.add((tool, sl))
                t0 = time.time()
                r = vtm.run_sdd_tool(tool, BUDGET_S if first else 7200, "benchmark", f"dlpfc{sl}_visium", out)
                el = time.time() - t0
                c = json.loads((out / "cell.json").read_text()) if (out / "cell.json").exists() else {}
                note(f"{tool} {sl} {r.get('status')} {round(el)}s delivered_ari={((c.get('delivered') or {}).get('ari'))} "
                     f"ok_restarts={c.get('n_restarts_ok')} err={(r.get('reason') or '')[:120]}")
                ran = True
                if first and (r.get("status") == "TIMEOUT" or el > BUDGET_S):
                    marker.write_text(f"first slice {round(el)}s > {BUDGET_S}s\n")
                    note(f"{tool} BUDGET: first slice exceeded {BUDGET_S}s -> not pooled")
                    break
            finally:
                lock.unlink(missing_ok=True)
    if not ran:
        # nothing startable: either all done, or the rest is locked by / waiting on another copy
        pending = [(t, s) for t in TOOLS if not (M / f".o3b_budget_{t}").exists()
                   for s in SLICES if not done(cell(t, s)) and (t, s) not in attempted]
        if not pending:
            break
        time.sleep(60)
note(f"driver {os.getpid()} ({','.join(TOOLS)}) finished")
